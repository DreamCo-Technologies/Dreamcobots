import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { tmpdir } from "node:os";

import { buildFleetCatalog, verifiedCapabilityTestIds, writeFleetCatalog } from "../tools/generate_bot_fleet_catalog";

test("capability pass claims require an exact sandbox receipt and no live side effect", () => {
  const root = mkdtempSync(join(tmpdir(), "buddy-capability-evidence-"));
  const directory = join(root, "website", "data", "bot-capability-tests");
  mkdirSync(directory, { recursive: true });
  writeFileSync(join(directory, "Example.json"), JSON.stringify({
    schema: "dreamco.bot_capability_test_division.v1",
    division: "Example",
    profiles: [{
      slug: "sample-bot",
      checks: {
        noLiveSideEffectVerified: true,
        sandboxExecutionVerified: true,
        sandboxEvidenceVerified: true,
      },
      capabilityTests: [
        { testId: "capability-test-passed", status: "sandbox_contract_passed", liveExternalActionTaken: false },
        { testId: "capability-test-live", status: "sandbox_contract_passed", liveExternalActionTaken: true },
        { testId: "capability-test-failed", status: "failed", liveExternalActionTaken: false },
      ],
    }],
  }), "utf8");
  try {
    assert.deepEqual(
      [...verifiedCapabilityTestIds("Example", "sample-bot", root)],
      ["capability-test-passed"],
    );
    assert.equal(verifiedCapabilityTestIds("Example", "missing-bot", root).size, 0);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test("maps every division profile to a verified Buddy route and sandbox blueprint", () => {
  const catalog = buildFleetCatalog();
  assert.equal(catalog.summary.profiles, 1051);
  assert.equal(catalog.summary.divisions, 45);
  assert.equal(catalog.summary.runtime_routed_profiles, 1051);
  assert.equal(catalog.summary.executable_runtime_instances_evidenced, 1051);
  assert.equal(catalog.summary.per_bot_sandbox_blueprints, 1051);
  assert.equal(catalog.summary.per_bot_business_blueprints, 1051);
  assert.equal(catalog.summary.per_bot_governed_lead_systems, 1051);
  assert.equal(catalog.summary.declared_capability_slots, 8408);
  assert.ok(catalog.bots.every((bot) => bot.readiness.buddy_chat_route === "verified"));
  assert.ok(catalog.bots.every((bot) => bot.readiness.executable_runtime_instance === "verified"));
  assert.ok(catalog.bots.every((bot) => bot.sandbox.sandbox_id === `sandbox-${bot.identity.slug}`));
  assert.ok(catalog.bots.every((bot) => bot.capabilities.length === 8));
  assert.equal(new Set(catalog.bots.flatMap((bot) => bot.capabilities.map((capability) => capability.test_id))).size, 8408);
  assert.ok(catalog.bots.every((bot) => bot.capabilities.every((capability) => (
    capability.test_status === "reported_by_fleet_e2e" &&
    capability.test_evidence === `website/data/bot-capability-tests/${bot.identity.division}.json#${bot.identity.slug}`
  ))));
  assert.ok(catalog.bots.every((bot) => bot.tools.some((tool) => (
    tool.id === "buddy_platform_registry" && tool.status === "runtime_routed"
  ))));
  assert.ok(catalog.bots.every((bot) => bot.tools.some((tool) => (
    tool.id === "buddy_bot_calculator" && tool.status === "local_interactive_ready"
  ))));
  assert.ok(catalog.bots.every((bot) => bot.tools.some((tool) => (
    tool.id === "buddy_distribution_service" && tool.status === "web_ready_native_review_required"
  ))));
  assert.ok(catalog.bots.every((bot) => bot.tools.some((tool) => (
    tool.id === "buddy_governed_lead_system" && tool.status === "sandbox_ready_external_adapters_required"
  ))));
});

test("gives every bot a detailed permission-gated business and lead blueprint", () => {
  const catalog = buildFleetCatalog();
  assert.ok(catalog.bots.every((bot) => bot.business_system.operating_workflow.length >= 10));
  assert.ok(catalog.bots.every((bot) => bot.business_system.lead_system.discovery.query_templates.length >= 4));
  assert.ok(catalog.bots.every((bot) => bot.business_system.lead_system.qualification.minimum_score_for_owner_review === 65));
  assert.ok(catalog.bots.every((bot) => bot.business_system.lead_system.outreach.recipient_channel_permission_required));
  assert.ok(catalog.bots.every((bot) => bot.business_system.lead_system.outreach.exact_owner_approval_per_message));
  assert.ok(catalog.bots.every((bot) => bot.business_system.lead_system.follow_up.approval_required_for_each_follow_up));
  assert.ok(catalog.bots.every((bot) => bot.business_system.lead_system.follow_up.stop_conditions.includes("opt out")));
  assert.ok(catalog.bots.every((bot) => bot.business_system.readiness.independent_production_business === false));

  const realEstate = catalog.bots.find((bot) => bot.identity.slug === "commercial-scanner");
  const freelance = catalog.bots.find((bot) => bot.identity.slug === "hustle-finder-bot");
  assert.ok(realEstate?.business_system.specialization.promised_outputs.includes("Off-market deal sourcing"));
  assert.ok(freelance?.business_system.specialization.promised_outputs.includes("Skill-to-hustle matching"));
});

test("gives every bot a deterministic unique logo identity", () => {
  const catalog = buildFleetCatalog();
  const logoIds = new Set(catalog.bots.map((bot) => bot.logo.logo_id));
  const callSigns = new Set(catalog.bots.map((bot) => bot.logo.call_sign));
  const slugs = new Set(catalog.bots.map((bot) => bot.identity.slug));
  assert.equal(logoIds.size, catalog.bots.length);
  assert.equal(callSigns.size, catalog.bots.length);
  assert.equal(slugs.size, catalog.bots.length);
  assert.ok(catalog.bots.every((bot) => bot.logo.emoji && bot.logo.monogram && bot.logo.call_sign));
});

test("never calls catalog API candidates connected or profiles production ready", () => {
  const catalog = buildFleetCatalog();
  assert.equal(catalog.summary.configured_external_apis_evidenced, 0);
  assert.equal(catalog.summary.production_ready_profiles, 0);
  assert.ok(catalog.bots.every((bot) => bot.readiness.production_ready === false));
  assert.ok(catalog.bots.every((bot) => bot.approvals.approval_required === true));
  assert.ok(catalog.bots.flatMap((bot) => bot.api_candidates).every((api) => (
    api.status === "configuration_required" && api.sandbox_required
  )));
});

test("Dream3D remains a 19-profile supplemental portfolio, not a domain division", () => {
  const catalog = buildFleetCatalog();
  assert.equal(catalog.divisions.length, 45);
  assert.equal(catalog.supplemental_divisions.length, 10);
  assert.equal(catalog.bots.length, 1051);
  assert.equal(catalog.supplemental_bots.length, 69);
  const dream3d = catalog.supplemental_bots.filter((bot) => bot.identity.division === "Dream3D");
  assert.equal(dream3d.length, 19);
  assert.ok(!catalog.supplemental_divisions.some((division) => division.name === "Dream3D"));
  assert.doesNotThrow(() => writeFleetCatalog({ check: true }));
});


test("Dream3D specialist portfolio has its own generated fleet shard", () => {
  const root = dirname(dirname(fileURLToPath(import.meta.url)));
  const shard = JSON.parse(readFileSync(join(root, "website", "data", "bot-fleet", "Dream3D.json"), "utf8"));
  const catalog = buildFleetCatalog();
  assert.equal(shard.schema, "dreamco.bot_fleet_portfolio.v1");
  assert.equal(shard.portfolio_type, "supplemental_specialist_portfolio");
  assert.equal(shard.division, "Dream3D");
  assert.equal(shard.source_portfolio, "App_bots/Dream3D.json");
  assert.equal(shard.bots.length, 19);
  assert.ok(shard.bots.every((bot) => bot.identity.division === "Dream3D"));
  assert.ok(!catalog.supplemental_divisions.some((division) => division.name === "Dream3D"));
});


test("generated Buddy routing index matches canonical and supplemental fleet sources", () => {
  const catalog = buildFleetCatalog();
  const root = dirname(dirname(fileURLToPath(import.meta.url)));
  const source = readFileSync(join(root, "website", "data", "buddy-routing-index.js"), "utf8");
  const marker = "window.BUDDY_ROUTING_INDEX=";
  assert.ok(source.startsWith(marker), "routing index must use the documented browser global");
  const payload = source.slice(marker.length).trim().replace(/;$/, "");
  const routing = JSON.parse(payload) as {
    summary: { profiles: number; canonical_profiles: number; supplemental_profiles: number; divisions: number };
    bots: Array<[string, ...unknown[]]>;
  };
  const canonicalSlugs = catalog.bots.map((bot) => bot.identity.slug);
  const supplementalSlugs = catalog.supplemental_bots.map((bot) => bot.identity.slug);
  const routingSlugs = routing.bots.map((bot) => bot[0]);
  assert.equal(routing.summary.canonical_profiles, canonicalSlugs.length);
  assert.equal(routing.summary.supplemental_profiles, supplementalSlugs.length);
  assert.equal(routing.summary.profiles, canonicalSlugs.length + supplementalSlugs.length);
  assert.equal(routing.summary.divisions, catalog.divisions.length + catalog.supplemental_divisions.length);
  assert.equal(routing.bots.length, routing.summary.profiles);
  assert.equal(new Set(routingSlugs).size, routingSlugs.length);
  assert.ok(canonicalSlugs.every((slug) => routingSlugs.includes(slug)));
  assert.ok(supplementalSlugs.every((slug) => routingSlugs.includes(slug)));
});
