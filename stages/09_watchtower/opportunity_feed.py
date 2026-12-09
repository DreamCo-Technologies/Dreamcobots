"""Export a read-only, sanitized Opportunity Watchtower snapshot for Command Center."""
from __future__ import annotations
import argparse, json, os, tempfile
from datetime import datetime, timezone
from pathlib import Path
from .opportunity_engine import OpportunityLedger
from .civic_opportunity_navigator import build_registration_checklist, build_federal_benefit_checklist, build_state_benefit_checklist, build_community_support_checklist, build_workforce_support_checklist, build_wisconsin_vendor_checklist, business_launch_checklist, credit_improvement_steps, inventor_commercialization_roadmap, serialize_path

def build_feed(ledger: OpportunityLedger, limit: int = 100) -> dict:
    def rows(lane: str):
        output=[]
        for receipt in ledger.list_receipts(lane, limit):
            envelope=receipt["payload"]
            output.append({
                "receipt_id": receipt["receipt_id"],
                "created_at": receipt["created_at"],
                "sha256_hash": receipt["sha256_hash"],
                "opportunity": envelope.get("payload", {}),
            })
        return output
    source_catalog_path = Path(__file__).resolve().parents[2] / "config" / "watchtower" / "civic-opportunity-sources.json"
    source_catalog = json.loads(source_catalog_path.read_text(encoding="utf-8"))
    civic_guides = [
        serialize_path(build_federal_benefit_checklist()),
        serialize_path(build_registration_checklist("federal_contracting")),
        serialize_path(build_registration_checklist("federal_grants")),
        serialize_path(credit_improvement_steps()),
        serialize_path(build_state_benefit_checklist("WI", source_catalog)),
        serialize_path(build_community_support_checklist()),
        serialize_path(build_workforce_support_checklist()),
        serialize_path(build_wisconsin_vendor_checklist(source_catalog)),
        serialize_path(business_launch_checklist()),
        serialize_path(inventor_commercialization_roadmap()),
    ]
    return {
        "schema":"dreamco.opportunity_feed.v1",
        "generated_at":datetime.now(timezone.utc).isoformat(),
        "mode":"read_only_snapshot",
        "live_provider_connections_verified":False,
        "purchases_enabled":False,
        "wagering_enabled":False,
        "shopping":rows("shopping"),
        "sports_ev":rows("sports_ev"),
        "hustles":rows("hustles"),
        "free_resources":rows("free_resources"),
        "public_benefits":rows("public_benefits"),
        "community_support":rows("community_support"),
        "workforce":rows("workforce"),
        "government_contracts":rows("government_contracts"),
        "grants_and_funding":rows("grants_and_funding"),
        "credit":rows("credit"),
        "inventor_support":rows("inventor_support"),
        "civic_guides":civic_guides,
        "job_applications_enabled":False,
        "payments_enabled":False,
        "freebie_redemption_enabled":False,
    }

def write_feed(output_path: str | Path, payload: dict) -> None:
    destination=Path(output_path)
    destination.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix=f".{destination.name}.",dir=str(destination.parent))
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as handle:
            json.dump(payload,handle,indent=2,sort_keys=True,allow_nan=False)
            handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
        os.replace(temp,destination)
    except Exception:
        try:
            os.unlink(temp)
        except OSError:
            # Preserve the original write/replace exception if cleanup also fails.
            pass
        raise

def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",required=True,help="SQLite OpportunityLedger path")
    parser.add_argument("--output",required=True,help="Snapshot output JSON path")
    parser.add_argument("--limit",type=int,default=100)
    args=parser.parse_args(argv)
    if not 1<=args.limit<=1000: parser.error("--limit must be between 1 and 1000")
    ledger=OpportunityLedger(args.db)
    payload=build_feed(ledger,args.limit)
    write_feed(args.output,payload)
    print(json.dumps({"schema":payload["schema"],"shopping":len(payload["shopping"]),
                      "sports_ev":len(payload["sports_ev"]),"hustles":len(payload["hustles"]),
                      "free_resources":len(payload["free_resources"]),"civic_guides":len(payload["civic_guides"]),"output":args.output},sort_keys=True))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
