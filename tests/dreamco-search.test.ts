import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { test } from "node:test";

import {
  buildDreamSearchWebUrl,
  expandSearchQuery,
  rankDreamSearchDocuments,
  type DreamSearchConfig,
  type DreamSearchDocument,
} from "../shared/dreamco-search.ts";

const searchConfig = JSON.parse(readFileSync("config/dreamco-search-engine.json", "utf8")) as DreamSearchConfig;
const index = JSON.parse(readFileSync("config/generated/dreamco_search_index.json", "utf8")) as {
  summary: Record<string, any>;
  documents: DreamSearchDocument[];
};
const markdownIndex = JSON.parse(readFileSync("config/generated/markdown_documentation_search.json", "utf8")) as {
  summary: { documents: number };
  documents: DreamSearchDocument[];
};
const fleet = JSON.parse(readFileSync("config/generated/bots.catalog.json", "utf8"));
const allBots = [...fleet.bots, ...fleet.supplemental_bots];
const expectedCapabilityTerms = allBots.reduce((total: number, bot: any) => total + bot.capability_count, 0);

function readPublishedGlobal(path: string, globalName: string): unknown {
  const source = readFileSync(path, "utf8").trim();
  execFileSync(process.execPath, ["--check", path], { stdio: "pipe" });
  const prefix = `window.${globalName}=`;
  assert.ok(source.startsWith(prefix), `published data must assign window.${globalName}`);
  return JSON.parse(source.slice(prefix.length).replace(/;\s*$/, ""));
}


function expandPublishedIndex(value: unknown): unknown {
  const compact = value as {
    schema_version?: number;
    documents?: Array<Record<string, any>>;
    [key: string]: any;
  };
  if (compact.schema_version !== 1) return value;
  assert.ok(Array.isArray(compact.documents));
  const metadata = { ...compact };
  delete metadata.schema_version;
  const documents = compact.documents!;
  return {
    ...metadata,
    documents: documents.map((item) => ({
      id: item.i,
      type: item.y,
      title: item.t,
      summary: item.s,
      url: item.u,
      keywords: item.k,
      category: item.c,
      division: item.d,
      status: item.x,
      evidence_level: item.l,
      evidence: item.e,
    })),
  };
}

test("DreamSearch indexes the complete routed fleet and reference catalogs", () => {
  assert.equal(index.summary.indexed_bot_profiles, allBots.length);
  assert.equal(index.summary.canonical_indexed_bot_profiles, fleet.bots.length);
  assert.equal(index.summary.supplemental_indexed_bot_profiles, fleet.supplemental_bots.length);
  assert.equal(index.summary.searchable_capability_terms, expectedCapabilityTerms);
  assert.equal(index.summary.canonical_searchable_capability_terms, fleet.summary.declared_capability_slots);
  assert.equal(index.summary.supplemental_searchable_capability_terms, fleet.summary.supplemental_declared_capability_slots);
  assert.equal(index.summary.indexed_divisions, fleet.divisions.length + fleet.supplemental_divisions.length);
  assert.equal(index.summary.canonical_indexed_divisions, fleet.divisions.length);
  assert.equal(index.summary.supplemental_indexed_divisions, fleet.supplemental_divisions.length);
  assert.equal(index.summary.production_ready_bot_profiles, 0);
  assert.equal(index.summary.indexed_models, 500);
  assert.ok(index.summary.indexed_organizations >= 280);
  assert.equal(index.summary.indexed_providers, 200);
  assert.equal(index.summary.web_results_claimed, 0);

  const indexedBots = new Set(index.documents.filter((item) => item.type === "bot").map((item) => item.id.slice(4)));
  assert.equal(indexedBots.size, allBots.length);
  for (const bot of allBots) {
    const record = index.documents.find((item) => item.id === `bot:${bot.identity.slug}`);
    assert.ok(record, `missing search record for ${bot.identity.slug}`);
    const capabilities = bot.capability_search.split(" | ");
    assert.equal(capabilities.length, bot.capability_count);
    for (const capability of capabilities) assert.ok(record.keywords.includes(capability), `${bot.identity.slug}: ${capability}`);
  }
});

test("DreamSearch indexes every tracked Markdown file as documentation, not implementation evidence", () => {
  const docs = markdownIndex.documents.filter((item) => item.type === "document");
  const catalog = JSON.parse(readFileSync("docs/KNOWLEDGE_CATALOG.json", "utf8"));
  assert.equal(docs.length, catalog.totals.markdown_files);
  assert.equal(markdownIndex.summary.documents, catalog.totals.markdown_files);
  assert.equal(new Set(docs.map((item) => item.evidence)).size, docs.length);
  for (const item of docs) {
    assert.equal(item.status, "documentation_source_not_implementation_evidence");
    assert.equal(item.evidence_level, "repository_documentation");
    assert.ok(readFileSync(item.evidence, "utf8").length > 0, item.evidence);
    assert.ok(item.url.startsWith("../"));
  }
  const handoff = docs.find((item) => item.evidence === "BUDDY_NEXT_CHAT_HANDOFF.md");
  assert.ok(handoff);
  const combinedDocuments = [...index.documents, ...docs];
  assert.ok(rankDreamSearchDocuments(combinedDocuments, "BUDDY_NEXT_CHAT_HANDOFF", searchConfig, { type: "document" })
    .some((result) => result.document.id === handoff.id));
  const pageSource = readFileSync("website/dream-search.js", "utf8");
  assert.match(pageSource, /function expandPublishedIndex/);
  assert.match(pageSource, /id: item\.i/);
  assert.match(pageSource, /documents:\s*\[\.\.\.baseData\.documents,\s*\.\.\.markdownData\.documents\]/);
});

test("supplemental division documents are usable search results with source evidence and planning boundaries", () => {
  const divisions = index.documents.filter((item) => item.type === "division");
  assert.equal(divisions.length, fleet.divisions.length + fleet.supplemental_divisions.length);
  assert.equal(new Set(divisions.map((item) => item.division)).size, divisions.length);
  for (const division of fleet.supplemental_divisions) {
    const record = divisions.find((item) => item.division === division.name);
    assert.ok(record, `missing division document: ${division.name}`);
    assert.equal(record.evidence, division.source);
    assert.equal(record.status, "production_evidence_required");
    assert.equal(record.url, `bots.html?q=${encodeURIComponent(division.name)}`);
    assert.ok(rankDreamSearchDocuments(index.documents, division.name, searchConfig, { type: "division" }).some((result) => result.document.id === record.id));
  }
  const dream3dPortfolioBots = fleet.supplemental_bots.filter((bot: any) => bot.evidence.catalog_source === "App_bots/Dream3D.json");
  assert.equal(dream3dPortfolioBots.length, 19);
  assert.ok(!fleet.supplemental_divisions.some((division: any) => division.name === "Dream3D"));
  for (const bot of fleet.supplemental_bots) {
    const record = index.documents.find((item) => item.id === `bot:${bot.identity.slug}`)!;
    assert.equal(record.status, "routed_shared_sandbox_planning");
    assert.equal(record.evidence_level, "repository_catalog");
    assert.equal(record.evidence, bot.evidence.catalog_source);
    assert.ok(rankDreamSearchDocuments(index.documents, bot.identity.slug, searchConfig, { type: "bot" }).some((result) => result.document.id === record.id));
  }
});

test("every indexed public page points at a real website file and the page count matches the summary", () => {
  const pages = (index as any).documents.filter((document: any) => document.type === "page");
  assert.equal(pages.length, (index as any).summary.counts_by_type.page);
  assert.equal(pages.length, (index as any).summary.indexed_public_pages);
  for (const page of pages) {
    assert.equal(page.evidence, `website/${page.url}`, page.id);
    assert.ok(readFileSync(page.evidence, "utf8").length > 0, page.id);
  }
});

test("published browser search data exactly matches the canonical search index", () => {
  assert.deepEqual(expandPublishedIndex(readPublishedGlobal("website/data/dreamco-search-index.js", "DREAMCO_SEARCH_DATA")), index);
});

test("DreamSearch expands DreamCo task language and ranks implemented evidence above roadmap ideas", () => {
  const expanded = expandSearchQuery("make a movie", searchConfig);
  assert.ok(expanded.includes("film"));
  assert.ok(expanded.includes("storyboard"));

  const results = rankDreamSearchDocuments(index.documents, "build a game", searchConfig, { limit: 25 });
  assert.ok(results.length > 0);
  assert.ok(results.some((result) => result.document.type === "bot"));
  assert.notEqual(results[0].document.evidence_level, "roadmap");
  assert.ok(results[0].matched_terms.some((term) => ["game", "gaming", "simulation"].includes(term)));
});

test("DreamSearch returns exact bot records deterministically with evidence", () => {
  const bot = index.documents.find((item) => item.type === "bot");
  assert.ok(bot);
  const first = rankDreamSearchDocuments(index.documents, bot!.title, searchConfig, { limit: 5 });
  const second = rankDreamSearchDocuments(index.documents, bot!.title, searchConfig, { limit: 5 });
  assert.equal(first[0].document.id, bot!.id);
  assert.deepEqual(first.map((item) => item.document.id), second.map((item) => item.document.id));
  assert.ok(first[0].document.evidence.startsWith("App_bots/"));
});

test("DreamSearch routes common DreamCo outcomes to usable public tools", () => {
  const expectedPages = new Map([
    ["build a game", "studio.html"],
    ["make a movie", "studio.html"],
    ["find grants and contracts", "government.html"],
    ["debug my repository", "test-center.html"],
    ["compare AI models", "models.html"],
  ]);
  for (const [query, url] of expectedPages) {
    const result = rankDreamSearchDocuments(index.documents, query, searchConfig, { limit: 1 });
    assert.equal(result[0]?.document.url, url, query);
  }
});

test("DreamSearch labels model and provider entries as reference-only", () => {
  const externalReferences = index.documents.filter((item) => item.type === "model" || item.type === "provider");
  assert.equal(externalReferences.length, index.summary.indexed_models + index.summary.indexed_providers);
  assert.ok(externalReferences.every((item) => item.status === "reference_catalog_not_connection"));
  assert.ok(externalReferences.every((item) => item.evidence_level === "reference_catalog"));
});

test("DreamSearch indexes Alliance members without claiming capability or connection", () => {
  const organizations = index.documents.filter((item) => item.type === "organization");
  assert.ok(organizations.length >= 280);
  const alliance = organizations.filter((item) => item.category === "AI Alliance member");
  assert.ok(alliance.length >= 190);
  assert.ok(alliance.every((item) => item.evidence_level === "official_directory_membership"));
  assert.ok(alliance.every((item) => item.status.includes("required")));
});

test("web search URLs encode one visible query", () => {
  assert.equal(
    buildDreamSearchWebUrl("https://duckduckgo.com/?q={query}", "grants & contracts"),
    "https://duckduckgo.com/?q=grants%20%26%20contracts",
  );
  assert.throws(() => buildDreamSearchWebUrl("https://example.com/?q={query}", ""), /required/);
});

test("published DreamSearch data is exactly the canonical generated index (no drift between copies)", () => {
  const publishedSearch = readPublishedGlobal("website/data/dreamco-search-index.js", "DREAMCO_SEARCH_DATA");
  const publishedMarkdown = readPublishedGlobal("website/data/markdown-documentation-search.js", "DREAMCO_MARKDOWN_DOCUMENTATION_DATA");
  assert.equal((publishedSearch as any).schema_version, 1);
  assert.equal((publishedMarkdown as any).schema_version, 1);
  assert.ok((publishedSearch as any).documents.every((item: any) => !("search_text" in item) && "i" in item));
  assert.deepEqual(expandPublishedIndex(publishedSearch), index);
  assert.deepEqual(expandPublishedIndex(publishedMarkdown), markdownIndex);
  assert.ok(index.documents.some((item) => JSON.stringify(item).includes("system-progress.html")));
});

test("regenerated public search projection contains no local workspace paths or credential material", () => {
  const published = readPublishedGlobal("website/data/dreamco-search-index.js", "DREAMCO_SEARCH_DATA");
  const data = JSON.stringify(published);
  assert.doesNotMatch(data, /\/(?:workspace|home\/agent|agent_notes)\/|\.buddy-local\/|\.codex\/sessions/);
  assert.doesNotMatch(data, /(?:github_pat_[A-Za-z0-9_]{40,}|gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)/);
  const pages = index.documents.filter((record) => record.type === "page");
  assert.equal(new Set(pages.map((record) => record.evidence)).size, pages.length);
  assert.ok(pages.every((record) => /^website\/[a-zA-Z0-9_./-]+\.html$/.test(record.evidence)));
});
