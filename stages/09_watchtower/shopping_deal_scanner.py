"""Retail/grocery deal analysis using normalized unit prices and observed history.
No checkout, purchase, reservation, payment or account automation is supported."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import math
from typing import Any
from .opportunity_engine import OpportunityLedger, parse_utc

_FACTORS={
 "oz":("oz",1.0),"ounce":("oz",1.0),"ounces":("oz",1.0),"lb":("oz",16.0),"lbs":("oz",16.0),
 "pound":("oz",16.0),"g":("oz",0.03527396195),"gram":("oz",0.03527396195),
 "kg":("oz",35.27396195),"kilogram":("oz",35.27396195),
 "fl_oz":("fl_oz",1.0),"floz":("fl_oz",1.0),"fluid_ounce":("fl_oz",1.0),"fluid_ounces":("fl_oz",1.0),"ml":("fl_oz",0.0338140227),
 "l":("fl_oz",33.8140227),"liter":("fl_oz",33.8140227),"litre":("fl_oz",33.8140227),
 "count":("count",1.0),"ct":("count",1.0),"each":("count",1.0),
 "gb":("GB",1.0),"mb":("GB",0.001),"tb":("GB",1000.0),
}
@dataclass(frozen=True)
class ShoppingDeal:
    item_name:str; item_key:str; retailer:str; sale_price:float; currency:str
    package_quantity:float; package_unit:str; base_unit:str; unit_price:float
    rolling_average_unit_price:float|None; rolling_median_unit_price:float|None; discount_pct:float|None; history_observations:int; history_distinct_days:int
    verified_deal:bool; verification_status:str; source_id:str; source_url:str; observed_at:str
    requires_human_purchase:bool=True; purchase_automation_enabled:bool=False

class ShoppingDealScanner:
    def __init__(self,ledger:OpportunityLedger,*,min_discount_pct=15.0,minimum_history_observations=3,history_window_days=90):
        if not math.isfinite(min_discount_pct) or not 0 <= min_discount_pct <= 90: raise ValueError("min_discount_pct must be between 0 and 90.")
        if isinstance(minimum_history_observations,bool) or not isinstance(minimum_history_observations,int) or minimum_history_observations<3:
            raise ValueError("At least three prior history observations are required.")
        if isinstance(history_window_days,bool) or not isinstance(history_window_days,int) or not 1<=history_window_days<=365:
            raise ValueError("history_window_days must be between 1 and 365.")
        self.ledger=ledger; self.min_discount_pct=float(min_discount_pct)
        self.minimum_history_observations=minimum_history_observations; self.history_window_days=history_window_days
    @staticmethod
    def normalize_unit_price(price,quantity,unit):
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0 for v in (price,quantity)):
            raise ValueError("Price and package quantity must be finite positive numbers.")
        key=unit.strip().lower().replace(" ","_")
        if key not in _FACTORS: raise ValueError(f"Unsupported package unit: {unit}")
        base,factor=_FACTORS[key]
        return float(price)/(float(quantity)*factor),base
    def evaluate(self,*,item_name,item_key,retailer,sale_price,currency,package_quantity,package_unit,source_id,source_url,observed_at=None):
        if not all(isinstance(v,str) and v.strip() for v in (item_name,item_key,retailer,currency,source_id)):
            raise ValueError("Item, key, retailer, currency and source ID are required.")
        if source_url and not source_url.startswith("https://"): raise ValueError("Shopping source URLs must use HTTPS.")
        timestamp=parse_utc(observed_at or datetime.now(timezone.utc).isoformat()).isoformat()
        unit_price,base=self.normalize_unit_price(sale_price,package_quantity,package_unit)
        stats=self.ledger.rolling_price_stats(retailer=retailer,item_key=item_key,currency=currency.upper(),
            base_unit=base,as_of=timestamp,window_days=self.history_window_days)
        enough=stats["observations"]>=self.minimum_history_observations and stats["distinct_days"]>=self.minimum_history_observations
        average=stats["average_unit_price"] if enough else None
        median=stats["median_unit_price"] if enough else None
        discount=((median-unit_price)/median*100) if median else None
        verified=bool(discount is not None and discount>=self.min_discount_pct)
        status="verified_discount_against_90_day_history" if verified else ("below_discount_threshold" if discount is not None else "insufficient_verified_price_history")
        deal=ShoppingDeal(item_name,item_key,retailer,round(float(sale_price),2),currency.upper(),
            float(package_quantity),package_unit,base,round(unit_price,6),round(average,6) if average is not None else None,round(median,6) if median is not None else None,
            round(discount,2) if discount is not None else None,int(stats["observations"]),int(stats["distinct_days"]),verified,status,
            source_id,source_url,timestamp)
        # Compare first, then append this observation so it cannot contaminate its own baseline.
        self.ledger.record_price(retailer=retailer,item_key=item_key,currency=currency.upper(),base_unit=base,
            unit_price=unit_price,observed_at=timestamp,source_id=source_id)
        if verified: self.ledger.record_receipt("shopping",asdict(deal),timestamp)
        return deal
    @staticmethod
    def rank_cart_options(options: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Compare supplied cart totals or estimate totals from verified eligibility inputs."""
        ranked = []
        for option in options:
            if not isinstance(option, dict):
                raise ValueError("Each cart option must be an object.")
            assumptions: list[str] = []
            if "total_cost" in option:
                total = option["total_cost"]
                if isinstance(total, bool) or not isinstance(total, (int, float)) or not math.isfinite(total) or total < 0:
                    raise ValueError("Cart total_cost must be finite and non-negative.")
                estimated = float(total)
                basis = "provided_total_cost"
            else:
                subtotal = option.get("subtotal")
                if isinstance(subtotal, bool) or not isinstance(subtotal, (int, float)) or not math.isfinite(subtotal) or subtotal < 0:
                    raise ValueError("Cart options require total_cost or a finite non-negative subtotal.")
                coupon = option.get("coupon_discount", 0.0)
                loyalty = option.get("loyalty_discount", 0.0)
                delivery = option.get("delivery_fee", 0.0)
                pickup = option.get("pickup_fee", 0.0)
                threshold = option.get("free_delivery_threshold")
                values = (coupon, loyalty, delivery, pickup)
                if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 for v in values):
                    raise ValueError("Cart discounts and fees must be finite non-negative numbers.")
                if threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold) or threshold < 0):
                    raise ValueError("free_delivery_threshold must be finite and non-negative.")
                applied_coupon = float(coupon) if option.get("coupon_eligibility_verified") is True else 0.0
                applied_loyalty = float(loyalty) if option.get("loyalty_eligibility_verified") is True else 0.0
                if coupon and option.get("coupon_eligibility_verified") is not True:
                    assumptions.append("coupon eligibility unverified; discount excluded")
                if loyalty and option.get("loyalty_eligibility_verified") is not True:
                    assumptions.append("loyalty eligibility unverified; discount excluded")
                net_subtotal = max(0.0, float(subtotal) - applied_coupon - applied_loyalty)
                fulfillment = option.get("fulfillment", "pickup")
                if fulfillment == "delivery":
                    fee = 0.0 if threshold is not None and net_subtotal >= float(threshold) else float(delivery)
                    if threshold is None:
                        assumptions.append("free-delivery threshold unknown")
                elif fulfillment == "pickup":
                    fee = float(pickup)
                else:
                    raise ValueError("fulfillment must be 'delivery' or 'pickup'.")
                if option.get("taxes_included") is not True:
                    assumptions.append("taxes not confirmed included")
                if option.get("inventory_verified") is not True:
                    assumptions.append("inventory not verified")
                estimated = net_subtotal + fee
                basis = "estimated_subtotal_discounts_and_fulfillment"
            ranked.append({
                **option,
                "estimated_total_cost": round(estimated, 2),
                "comparison_basis": basis,
                "unverified_assumptions": assumptions,
                "purchase_automation_enabled": False,
            })
        return sorted(ranked, key=lambda row: row["estimated_total_cost"])
