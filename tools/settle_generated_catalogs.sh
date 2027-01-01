#!/usr/bin/env bash
# Rebuild every generated catalog in dependency order, committing each layer.
#
# The knowledge base and the Markdown audit record the commit they were built
# from, so running the generators in any other order leaves them stale forever.
# Commit your own work first, then run this from the repository root.
set -euo pipefail
c(){ git add -A; git diff --cached --quiet || git commit -qm "$1"; }
r(){ "$@" >/dev/null; }
if [ -n "$(git status --porcelain)" ]; then
  echo "Commit or stash your changes first." >&2
  exit 1
fi
r python3 tools/audit_actions_health.py
r python3 tools/build_actions_prospectus.py
# Division files list repository evidence such as tests, so new files make them stale.
# The inventory is only an input here; CI rebuilds it, so it is not committed.
r python3 tools/build_superbot_repository_inventory.py
r python3 tools/build_division_superbot_manifests.py
rm -f config/generated/superbot-repository-inventory.json reports/SUPERBOT_REPOSITORY_INVENTORY.md
r python3 tools/build_65_division_topic_matrix.py
for pass in 1 2; do
r python3 tools/generate_repository_test_registry.py
r python3 tools/generate_command_center_data.py
r python3 tools/build_command_center_data_observability.py
r python3 tools/build_documentation_catalog.py
r npx tsx tools/generate_buddy_success_program.ts
r npx tsx tools/generate_dreamco_search_index.ts
r python3 tools/build_buddy_learning_os_connection_graph.py
r python3 tools/build_pages_connection_index.py
r python3 tools/audit_pages_features.py
r python3 tools/build_end_to_end_plan.py --recount
r python3 tools/build_file_prospectus.py
done
c "chore: rebuild generated catalogs"
r python3 scripts/build_markdown_knowledge_base.py
c "chore: settle the documentation knowledge base"
r python3 tools/refresh_markdown_requirements_audit.py
r python3 tools/generate_repository_test_registry.py
c "chore: settle the documentation audit and test registry"
python3 tools/generate_repository_test_registry.py --check
python3 tools/validate_markdown_requirements_audit.py
python3 scripts/validate_markdown_knowledge_base.py
python3 tools/generate_command_center_data.py --check
python3 tools/build_command_center_data_observability.py --check
python3 tools/build_documentation_catalog.py --check
