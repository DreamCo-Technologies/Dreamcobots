"""Select one domain recipe from the canonical 55-domain recipe catalog."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, default=Path("config/generated/domain-55-model-recipes.json"))
    parser.add_argument("--domain-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    if catalog.get("schema") != "dreamco.domain_model_recipe_catalog.v2" or catalog.get("domain_model_count") != 55:
        raise SystemExit("domain recipe catalog is not the canonical v2 catalog")
    matches = [row for row in catalog.get("recipes", []) if row.get("domain_id") == args.domain_id]
    if len(matches) != 1:
        raise SystemExit("domain_id must identify exactly one canonical domain recipe")
    recipe = matches[0]
    if recipe.get("model_scope") != "domain" or recipe.get("division_id") != args.domain_id:
        raise SystemExit("selected recipe does not preserve the requested domain model identity")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(recipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
