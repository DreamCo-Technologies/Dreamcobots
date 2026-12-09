"""Mathematical sports-odds analysis only; no wager placement or sportsbook access."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import math
from .opportunity_engine import OpportunityLedger, parse_utc

DISCLAIMER = ("Informational mathematical analysis only. Probability estimates are uncertain; "
              "no outcome or profit is guaranteed. No wager is placed or authorized.")

@dataclass(frozen=True)
class EVOpportunity:
    event_id: str
    sport_or_market: str
    selection: str
    sportsbook: str
    offered_american_odds: int
    sharp_source_id: str
    sharp_source_observed_at: str
    sharp_market_key: str
    offered_market_key: str
    offered_odds_source_id: str
    offered_odds_observed_at: str
    devig_method: str
    commission_pct: float
    sharp_fair_probability: float
    offered_implied_probability: float
    expected_value_pct: float
    quarter_kelly_fraction: float
    analytical_stake_ceiling_usd: float
    daily_loss_headroom_usd: float
    requires_human_review: bool
    wagering_enabled: bool
    disclaimer: str = DISCLAIMER

@dataclass(frozen=True)
class ArbitrageOpportunity:
    market_key: str
    outcome_keys: list[str]
    sportsbooks: list[str]
    decimal_odds: list[float]
    stake_allocation_fractions: list[float]
    theoretical_edge_pct: float
    commission_pct: float
    source_ids: list[str]
    observed_at: list[str]
    requires_human_review: bool
    wagering_enabled: bool
    disclaimer: str = DISCLAIMER

class EVOddsScanner:
    def __init__(self, ledger: OpportunityLedger, *, bankroll_usd, daily_loss_limit_usd,
                 min_ev_threshold_pct=2.5, max_single_stake_pct=0.01, fractional_kelly=0.25,
                 max_source_age_seconds=300, cooldown_minutes=30):
        for name, value in (("bankroll_usd", bankroll_usd), ("daily_loss_limit_usd", daily_loss_limit_usd)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive.")
        if not math.isfinite(min_ev_threshold_pct) or not 0 <= min_ev_threshold_pct <= 100:
            raise ValueError("Invalid minimum EV threshold.")
        if not math.isfinite(max_single_stake_pct) or not 0 < max_single_stake_pct <= 0.02:
            raise ValueError("Single stake ceiling cannot exceed 2%.")
        if not math.isfinite(fractional_kelly) or not 0 < fractional_kelly <= 0.25:
            raise ValueError("Fractional Kelly cannot exceed quarter-Kelly.")
        if isinstance(max_source_age_seconds, bool) or not isinstance(max_source_age_seconds, int) or not 1 <= max_source_age_seconds <= 3600:
            raise ValueError("Invalid source freshness window.")
        if isinstance(cooldown_minutes, bool) or not isinstance(cooldown_minutes, int) or not 0 <= cooldown_minutes <= 1440:
            raise ValueError("Invalid cooldown.")
        self.ledger = ledger
        self.bankroll_usd = float(bankroll_usd)
        self.daily_loss_limit_usd = float(daily_loss_limit_usd)
        self.min_ev_threshold_pct = float(min_ev_threshold_pct)
        self.max_single_stake_pct = float(max_single_stake_pct)
        self.fractional_kelly = float(fractional_kelly)
        self.max_source_age_seconds = max_source_age_seconds
        self.cooldown_minutes = cooldown_minutes

    @staticmethod
    def american_to_decimal(odds: int) -> float:
        if isinstance(odds, bool) or not isinstance(odds, int) or odds == 0:
            raise ValueError("American odds must be a non-zero integer.")
        return 1.0 + (odds / 100.0 if odds > 0 else 100.0 / abs(odds))

    @staticmethod
    def remove_vig(decimal_odds: list[float]) -> list[float]:
        if not isinstance(decimal_odds, list) or len(decimal_odds) < 2:
            raise ValueError("At least two decimal prices are required.")
        if any(isinstance(o, bool) or not isinstance(o, (int, float)) or not math.isfinite(o) or o <= 1
               for o in decimal_odds):
            raise ValueError("All decimal odds must be finite and greater than 1.")
        raw = [1.0 / float(o) for o in decimal_odds]
        total = sum(raw)
        if not math.isfinite(total) or total <= 0:
            raise ValueError("Invalid market overround.")
        # Proportional normalization is one no-vig method, not a uniquely true probability.
        return [probability / total for probability in raw]

    def evaluate(self, *, event_id, sport_or_market, selection, sportsbook, offered_american_odds,
                 sharp_decimal_odds, sharp_outcome_keys, selection_index, sharp_source_id, sharp_observed_at,
                 sharp_market_key, offered_market_key, offered_outcome_key, offered_odds_source_id, offered_odds_observed_at,
                 jurisdiction_allowed, responsible_gaming_controls_active, current_daily_loss_usd,
                 last_wager_at=None, now=None, commission_pct=0.0):
        required = (event_id, sport_or_market, selection, sportsbook, sharp_source_id,
                    sharp_market_key, offered_market_key, offered_outcome_key, offered_odds_source_id)
        if not all(isinstance(value, str) and value.strip() for value in required):
            raise ValueError("Event, selection, market keys, sportsbook and both odds source identifiers are required.")
        if sharp_market_key != offered_market_key:
            raise PermissionError("Sharp and offered odds market keys do not match.")
        if offered_outcome_key != selection:
            raise PermissionError("Offered price outcome does not match the selected outcome.")
        if isinstance(commission_pct, bool) or not isinstance(commission_pct, (int, float)) or not math.isfinite(commission_pct) or not 0 <= commission_pct < 100:
            raise ValueError("commission_pct must be between 0 inclusive and 100 exclusive.")
        if jurisdiction_allowed is not True:
            raise PermissionError("Jurisdiction is not affirmatively verified.")
        if responsible_gaming_controls_active is not True:
            raise PermissionError("Responsible-gaming controls must be active.")
        if current_daily_loss_usd is None:
            raise PermissionError("Current daily loss is unknown; fail-closed scan.")
        if isinstance(current_daily_loss_usd, bool) or not isinstance(current_daily_loss_usd, (int, float)) or not math.isfinite(current_daily_loss_usd) or current_daily_loss_usd < 0:
            raise ValueError("Daily loss must be finite and non-negative.")
        if current_daily_loss_usd >= self.daily_loss_limit_usd:
            raise PermissionError("Daily loss limit reached.")
        now_dt = parse_utc(now or datetime.now(timezone.utc).isoformat())
        sharp_dt = parse_utc(sharp_observed_at)
        offered_dt = parse_utc(offered_odds_observed_at)
        for label, observed in (("Sharp-market", sharp_dt), ("Offered-book", offered_dt)):
            age = (now_dt - observed).total_seconds()
            if age < 0 or age > self.max_source_age_seconds:
                raise PermissionError(f"{label} odds are stale or future-dated.")
        if last_wager_at is None:
            raise PermissionError("Last-wager telemetry is unknown; cooldown cannot be verified.")
        if now_dt - parse_utc(last_wager_at) < timedelta(minutes=self.cooldown_minutes):
            raise PermissionError("Responsible-gaming cooldown is active.")
        probabilities = self.remove_vig(sharp_decimal_odds)
        if not isinstance(sharp_outcome_keys, list) or len(sharp_outcome_keys) != len(probabilities):
            raise ValueError("Sharp outcome keys must align one-to-one with the sharp odds.")
        if any(not isinstance(key, str) or not key.strip() for key in sharp_outcome_keys) or len(set(sharp_outcome_keys)) != len(sharp_outcome_keys):
            raise ValueError("Sharp outcome keys must be unique non-empty strings.")
        if isinstance(selection_index, bool) or not isinstance(selection_index, int) or not 0 <= selection_index < len(probabilities):
            raise ValueError("selection_index is outside the supplied outcome set.")
        if sharp_outcome_keys[selection_index] != selection:
            raise PermissionError("Selected outcome does not match the indexed sharp-market outcome.")
        decimal_odds = self.american_to_decimal(offered_american_odds)
        fair_probability = probabilities[selection_index]
        implied_probability = 1.0 / decimal_odds
        effective_decimal = 1.0 + (decimal_odds - 1.0) * (1.0 - float(commission_pct) / 100.0)
        ev_pct = (fair_probability * effective_decimal - 1.0) * 100.0
        if ev_pct < self.min_ev_threshold_pct:
            return None
        net_win = effective_decimal - 1.0
        full_kelly = max(0.0, (net_win * fair_probability - (1.0 - fair_probability)) / net_win)
        quarter_kelly = full_kelly * self.fractional_kelly
        capped_fraction = min(quarter_kelly, self.max_single_stake_pct)
        result = EVOpportunity(
            event_id=event_id, sport_or_market=sport_or_market, selection=selection,
            sportsbook=sportsbook, offered_american_odds=offered_american_odds,
            sharp_source_id=sharp_source_id, sharp_source_observed_at=sharp_dt.isoformat(),
            sharp_market_key=sharp_market_key, offered_market_key=offered_market_key,
            offered_odds_source_id=offered_odds_source_id, offered_odds_observed_at=offered_dt.isoformat(),
            devig_method="proportional", commission_pct=float(commission_pct),
            sharp_fair_probability=round(fair_probability, 6),
            offered_implied_probability=round(implied_probability, 6),
            expected_value_pct=round(ev_pct, 4), quarter_kelly_fraction=round(quarter_kelly, 8),
            analytical_stake_ceiling_usd=round(min(self.bankroll_usd * capped_fraction, self.daily_loss_limit_usd - float(current_daily_loss_usd)), 2),
            daily_loss_headroom_usd=round(self.daily_loss_limit_usd - float(current_daily_loss_usd), 2),
            requires_human_review=True, wagering_enabled=False,
        )
        self.ledger.record_receipt("sports_ev", asdict(result), now_dt.isoformat())
        return result

    def evaluate_arbitrage(self, *, market_key, outcome_market_keys, outcome_keys, sportsbooks,
                           decimal_odds, source_ids, observed_at, jurisdiction_allowed,
                           responsible_gaming_controls_active, current_daily_loss_usd,
                           last_wager_at=None, now=None, commission_pct=0.0):
        count = len(outcome_keys) if isinstance(outcome_keys, list) else 0
        if not isinstance(market_key, str) or not market_key.strip():
            raise ValueError("A canonical event/market key is required.")
        vectors = (outcome_market_keys, sportsbooks, decimal_odds, source_ids, observed_at)
        if count < 2 or any(not isinstance(vector, list) or len(vector) != count for vector in vectors):
            raise ValueError("Each outcome requires matching market key, book, price, source and timestamp.")
        if any(not isinstance(k, str) or not k.strip() for k in outcome_keys):
            raise ValueError("Outcome keys must be non-empty strings.")
        if len(set(outcome_keys)) != count:
            raise ValueError("Outcome keys must be unique.")
        if any(key != market_key for key in outcome_market_keys):
            raise PermissionError("Arbitrage legs do not refer to the same event and market.")
        if not all(isinstance(value, str) and value.strip() for value in sportsbooks + source_ids):
            raise ValueError("Every arbitrage leg needs a sportsbook and source ID.")
        if jurisdiction_allowed is not True:
            raise PermissionError("Jurisdiction is not affirmatively verified.")
        if responsible_gaming_controls_active is not True:
            raise PermissionError("Responsible-gaming controls must be active.")
        if current_daily_loss_usd is None:
            raise PermissionError("Current daily loss is unknown; fail-closed scan.")
        if isinstance(current_daily_loss_usd, bool) or not isinstance(current_daily_loss_usd, (int, float)) or not math.isfinite(current_daily_loss_usd) or current_daily_loss_usd < 0:
            raise ValueError("Daily loss must be finite and non-negative.")
        if current_daily_loss_usd >= self.daily_loss_limit_usd:
            raise PermissionError("Daily loss limit reached.")
        if isinstance(commission_pct, bool) or not isinstance(commission_pct, (int, float)) or not math.isfinite(commission_pct) or not 0 <= commission_pct < 100:
            raise ValueError("commission_pct must be between 0 inclusive and 100 exclusive.")
        now_dt = parse_utc(now or datetime.now(timezone.utc).isoformat())
        parsed_times = [parse_utc(value) for value in observed_at]
        for observed in parsed_times:
            age = (now_dt - observed).total_seconds()
            if age < 0 or age > self.max_source_age_seconds:
                raise PermissionError("One or more arbitrage prices are stale or future-dated.")
        if last_wager_at is None:
            raise PermissionError("Last-wager telemetry is unknown; cooldown cannot be verified.")
        if now_dt - parse_utc(last_wager_at) < timedelta(minutes=self.cooldown_minutes):
            raise PermissionError("Responsible-gaming cooldown is active.")
        if any(isinstance(price, bool) or not isinstance(price, (int, float)) or not math.isfinite(price) or price <= 1 for price in decimal_odds):
            raise ValueError("All arbitrage decimal odds must be finite and greater than 1.")
        effective = [1.0 + (float(price) - 1.0) * (1.0 - float(commission_pct) / 100.0) for price in decimal_odds]
        inverse_sum = sum(1.0 / price for price in effective)
        if inverse_sum >= 1.0:
            return None
        fractions = [(1.0 / price) / inverse_sum for price in effective]
        result = ArbitrageOpportunity(
            market_key=market_key, outcome_keys=list(outcome_keys), sportsbooks=list(sportsbooks),
            decimal_odds=[float(value) for value in decimal_odds],
            stake_allocation_fractions=[round(value, 8) for value in fractions],
            theoretical_edge_pct=round((1.0 / inverse_sum - 1.0) * 100.0, 4),
            commission_pct=float(commission_pct),
            source_ids=list(source_ids), observed_at=[value.isoformat() for value in parsed_times],
            requires_human_review=True, wagering_enabled=False,
        )
        self.ledger.record_receipt("sports_ev", {"opportunity_type": "arbitrage", **asdict(result)}, now_dt.isoformat())
        return result

    @staticmethod
    def reject_rng_game(game_type: str) -> None:
        normalized = game_type.strip().lower()
        blocked_categories = ("slot", "roulette", "crash", "lottery", "rng", "casino", "keno", "scratch card")
        if any(category in normalized for category in blocked_categories):
            raise PermissionError("Buddy does not predict RNG casino outcomes or market them as positive expected value.")
