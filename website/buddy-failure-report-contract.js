// Shared local-only failure-report contract for Buddy's browser and Node CLI.
// Integrity fingerprints are NOT signed consent, delivery, or diagnostic evidence.
export const REPORT_SCHEMA = "dreamco.buddy.failure_report.v1";
export const EXPORT_SCHEMA = "dreamco.buddy.failure_report.export.v1";
export const RECEIPT_SCHEMA = "dreamco.buddy.failure_report.export_receipt.v1";
export const MAX_JSON_BYTES = 96 * 1024;
const STATUS = "LOCAL_EXPORT_PREPARED_NOT_SUBMITTED";
const AREAS = new Set(["buddy", "bot_fleet", "website", "api", "data", "other"]);
const SEVERITIES = new Set(["low", "normal", "high", "critical"]);
const LIMITS = { title: 160, details: 4000, expectedBehavior: 1500, actualBehavior: 1500,
  reproductionSteps: 2000, diagnostics: 16 * 1024, history: 16 * 1024 };
const encoder = new TextEncoder();
const HEX64 = /^[a-f0-9]{64}$/;
const scopeNotice = "Common credential/contact patterns are redacted, not every possible secret or personal detail. Review the entire preview. No diagnostics or history are collected automatically.";
export class FailureReportError extends Error {
  constructor(code) { super(code); this.name = "FailureReportError"; }
}
const fail = (code) => { throw new FailureReportError(code); };
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value) &&
  (Object.getPrototypeOf(value) === Object.prototype || Object.getPrototypeOf(value) === null);
const exactKeys = (value, keys) => isObject(value) &&
  Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key));
const byteLength = (value) => encoder.encode(value).length;
function canonical(value) {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (isObject(value)) return "{" + Object.keys(value).sort().map((key) =>
    JSON.stringify(key) + ":" + canonical(value[key])).join(",") + "}";
  return JSON.stringify(value);
}
const clone = (value) => JSON.parse(JSON.stringify(value));
async function fingerprint(value) {
  if (!globalThis.crypto?.subtle) fail("local_webcrypto_unavailable");
  const digest = await globalThis.crypto.subtle.digest("SHA-256", encoder.encode(canonical(value)));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

// Reject duplicate keys after JSON's own syntax validation. The token walk
// interprets object member names (including escaped names) in their own scope.
export function parseBoundedJson(text) {
  if (typeof text !== "string" || !text || byteLength(text) > MAX_JSON_BYTES) fail("report_file_size_out_of_bounds");
  let result;
  try { result = JSON.parse(text); } catch { fail("report_json_invalid"); }
  const tokens = text.match(/"(?:\\.|[^"\\])*"|[{}\[\]:,]|true|false|null|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g) || [];
  const stack = [];
  for (let i = 0; i < tokens.length; i++) {
    const token = tokens[i];
    if (token === "{") stack.push(new Set());
    else if (token === "[") stack.push(null);
    else if (token === "}" || token === "]") stack.pop();
    else if (token[0] === '"' && tokens[i + 1] === ":" && stack.at(-1) instanceof Set) {
      const key = JSON.parse(token);
      if (stack.at(-1).has(key)) fail("duplicate_json_key");
      stack.at(-1).add(key);
    }
  }
  return result;
}

const REDACTIONS = [
  [/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|$)/gi, "[REDACTED_PRIVATE_KEY]"],
  [/\b(?:authorization|proxy-authorization|cookie|set-cookie)\b["']?\s*:\s*(?:"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*'|[^\r\n]+)/gi, "[REDACTED_AUTH_HEADER]"],
  [/\b(?:api[\s_-]*key|client[\s_-]*secret|access[\s_-]*token|refresh[\s_-]*token|auth[\s_-]*token|session[\s_-]*(?:id|token|secret)|github[\s_-]*token|password|passwd|secret|token|private[\s_-]*key|credential)\b["']?\s*[:=]\s*(?:"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*'|[^\s,;}\]]+)/gi, "[REDACTED_CREDENTIAL]"],
  [/\b(?:bearer|basic)\s+[A-Za-z0-9._~+\/=-]{6,}/gi, "[REDACTED_AUTH_TOKEN]"],
  [/\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/gi, "[REDACTED_REPO_TOKEN]"],
  [/\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/g, "[REDACTED_AWS_KEY]"],
  [/\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9_-]{16,}\b/gi, "[REDACTED_PROVIDER_KEY]"],
  [/\b(?:sk-[A-Za-z0-9_-]{16,}|xox[baprs]-[A-Za-z0-9-]{10,}|glpat-[A-Za-z0-9_-]{16,}|npm_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})\b/g, "[REDACTED_PROVIDER_TOKEN]"],
  [/\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, "[REDACTED_JWT]"],
  [/\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?):\/\/[^\s]+/gi, "[REDACTED_CONNECTION_STRING]"],
  [/\b[a-z][a-z0-9+.-]*:\/\/[^/\s]+@[^/\s]+(?:\/[^\s]*)?/gi, "[REDACTED_CREDENTIAL_URL]"],
  [/([?&](?:access_token|api_key|apikey|token|secret|password)=)[^&#\s]*/gi, "[REDACTED_QUERY_CREDENTIAL]"],
  [/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[REDACTED_EMAIL]"],
  [/(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)/g, "[REDACTED_PHONE]"],
  [/\b\d{3}-\d{2}-\d{4}\b/g, "[REDACTED_IDENTIFIER]"],
  [/(?<!\d)(?:\d[ -]?){13,19}(?!\d)/g, "[REDACTED_NUMBER]"],
  [/\b(?:\d{1,3}\.){3}\d{1,3}\b/g, "[REDACTED_IP]"],
  [/(?:\/home\/|\/Users\/)[^/\s]+/g, "[REDACTED_LOCAL_USER_PATH]"],
  [/[A-Za-z]:\\Users\\[^\\\r\n]+/gi, "[REDACTED_LOCAL_USER_PATH]"],
  [/\b[A-Za-z0-9+/_=-]{32,}\b/g, "[REDACTED_LONG_IDENTIFIER]"],
];

export function redactReportText(value) {
  if (typeof value !== "string") fail("report_text_invalid");
  if (byteLength(value) > MAX_JSON_BYTES) fail("report_text_size_out_of_bounds");
  // Strip ANSI terminal escapes and non-printable control characters before matching.
  let count = 0;
  let safe = value.replace(/\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)/g, () => { count++; return ""; })
    .replace(/\x1b\[[0-?]*[ -/]*[@-~]/g, () => { count++; return ""; })
    .replace(/[\x00-\x08\x0b-\x1f\x7f]/g, () => { count++; return ""; });
  for (const [pattern, replacement] of REDACTIONS) {
    safe = safe.replace(pattern, () => { count++; return replacement; });
  }
  return { text: safe.trim(), count };
}

function field(value, name, required = false) {
  if (value === undefined && !required) value = "";
  if (typeof value !== "string" || byteLength(value) > LIMITS[name]) fail("report_field_invalid_" + name);
  if (required && value.trim().length < (name === "title" ? 5 : 10)) fail("report_field_required_" + name);
  return value;
}
function cleaned(value, name, required = false) {
  const result = redactReportText(field(value, name, required));
  if (byteLength(result.text) > LIMITS[name]) fail("redacted_field_too_large_" + name);
  if (required && result.text.length < (name === "title" ? 5 : 10)) fail("redacted_field_empty_" + name);
  return result;
}
function buildReport(input, selection) {
  if (!isObject(input) || Object.keys(input).some((key) => ![...Object.keys(LIMITS), "area", "severity"].includes(key)))
    fail("report_fields_invalid");
  if (!exactKeys(selection, ["includeDiagnostics", "includeHistory"]) ||
      typeof selection.includeDiagnostics !== "boolean" || typeof selection.includeHistory !== "boolean")
    fail("report_selection_invalid");
  const area = input.area ?? "other", severity = input.severity ?? "normal";
  if (!AREAS.has(area) || !SEVERITIES.has(severity)) fail("report_category_invalid");
  let redactions = 0;
  const fields = { area, severity };
  for (const name of ["title", "details", "expectedBehavior", "actualBehavior", "reproductionSteps"]) {
    const result = cleaned(input[name], name, ["title", "details"].includes(name));
    fields[name] = result.text;
    redactions += result.count;
  }
  const evidence = { diagnostics: null, history: null };
  for (const [name, flag] of [["diagnostics", "includeDiagnostics"], ["history", "includeHistory"]]) {
    // Bound even excluded input, but never redact, persist or preview excluded content.
    const raw = field(input[name], name);
    if (selection[flag]) {
      const result = cleaned(raw, name);
      if (!result.text) fail("selected_evidence_missing_" + name);
      evidence[name] = result.text;
      redactions += result.count;
    }
  }
  if (redactions > 10000) fail("too_many_redaction_matches");
  return {
    schema: REPORT_SCHEMA,
    fields,
    evidence,
    provenance: "USER_ENTERED_ONLY",
    automaticCollection: false,
    diagnosticTruth: "USER_REPORTED_NOT_INDEPENDENTLY_VERIFIED",
    redactionCount: redactions,
    redactionNotice: scopeNotice,
  };
}
const scopesFor = (report) => ["report_text", ...(report.evidence.diagnostics !== null ? ["diagnostics"] : []),
  ...(report.evidence.history !== null ? ["history"] : [])];
const idFor = (digest) => "FR-" + digest.slice(0, 24);
const sameArray = (a, b) => Array.isArray(a) && a.length === b.length && a.every((item, index) => item === b[index]);

export class FailureReportSession {
  #state = "idle";
  #draft = null;
  #approvedScopes = null;
  get state() { return this.#state; }
  async createDraft(input, selection = { includeDiagnostics: false, includeHistory: false }) {
    if (this.#state !== "idle") fail("report_session_not_idle");
    this.#state = "creating";
    try {
      const report = buildReport(input, selection);
      const draftFingerprint = await fingerprint(report);
      if (this.#state !== "creating") fail("report_session_cancelled");
      this.#draft = { reportId: idFor(draftFingerprint), draftFingerprint, report };
      this.#state = "drafted";
      return clone(this.#draft);
    } catch (error) {
      if (this.#state !== "cancelled") this.#state = "failed";
      throw error;
    }
  }
  approve(consent) {
    if (this.#state !== "drafted") fail("report_draft_not_awaiting_approval");
    if (!exactKeys(consent, ["draftFingerprint", "reportText", "diagnostics", "history"]) ||
        consent.draftFingerprint !== this.#draft.draftFingerprint || consent.reportText !== true)
      fail("report_approval_fingerprint_or_text_invalid");
    if (consent.diagnostics !== (this.#draft.report.evidence.diagnostics !== null) ||
        consent.history !== (this.#draft.report.evidence.history !== null))
      fail("report_approval_private_scope_invalid");
    this.#approvedScopes = scopesFor(this.#draft.report);
    this.#state = "approved";
  }
  cancel() {
    this.#draft = null;
    this.#approvedScopes = null;
    this.#state = "cancelled";
  }
  async prepareExport(draftFingerprint) {
    if (this.#state !== "approved" || draftFingerprint !== this.#draft.draftFingerprint)
      fail("report_export_not_approved");
    this.#state = "exporting"; // Consent is single-use, including concurrent attempts.
    try {
      const draft = this.#draft;
      const receipt = {
        schema: RECEIPT_SCHEMA,
        reportId: draft.reportId,
        draftFingerprint,
        approvedScopes: [...this.#approvedScopes],
        status: STATUS,
        externalDeliveryStatus: "NOT_ATTEMPTED",
        providerReceipt: null,
        authenticatedConsent: false,
        integrityScope: "LOCAL_CONTENT_FINGERPRINT_ONLY",
      };
      const receiptFingerprint = await fingerprint(receipt);
      if (this.#state !== "exporting") fail("report_session_cancelled");
      const output = { schema: EXPORT_SCHEMA, ...draft,
        receipt: { ...receipt, receiptFingerprint } };
      if (byteLength(JSON.stringify(output)) > MAX_JSON_BYTES) fail("report_export_size_out_of_bounds");
      this.#draft = null;
      this.#approvedScopes = null;
      this.#state = "exported";
      return clone(output);
    } catch (error) {
      if (this.#state !== "cancelled") this.#state = "failed";
      throw error;
    }
  }
}

function verifyRedactedField(value, name, required = false) {
  field(value, name, required);
  if (typeof value !== "string" || redactReportText(value).text !== value) fail("artifact_field_not_redacted");
}
export async function verifyFailureReportExport(value) {
  if (!exactKeys(value, ["schema", "reportId", "draftFingerprint", "report", "receipt"]) ||
      value.schema !== EXPORT_SCHEMA || typeof value.draftFingerprint !== "string" ||
      !HEX64.test(value.draftFingerprint) || value.reportId !== idFor(value.draftFingerprint))
    fail("artifact_shape_invalid");
  const report = value.report, receipt = value.receipt;
  if (!exactKeys(report, ["schema", "fields", "evidence", "provenance", "automaticCollection",
      "diagnosticTruth", "redactionCount", "redactionNotice"]) ||
      report.schema !== REPORT_SCHEMA || report.provenance !== "USER_ENTERED_ONLY" ||
      report.automaticCollection !== false || report.diagnosticTruth !== "USER_REPORTED_NOT_INDEPENDENTLY_VERIFIED" ||
      report.redactionNotice !== scopeNotice || !Number.isSafeInteger(report.redactionCount) ||
      report.redactionCount < 0 || report.redactionCount > 10000 ||
      !exactKeys(report.fields, ["area", "severity", "title", "details", "expectedBehavior", "actualBehavior", "reproductionSteps"]) ||
      !AREAS.has(report.fields.area) || !SEVERITIES.has(report.fields.severity) ||
      !exactKeys(report.evidence, ["diagnostics", "history"]))
    fail("artifact_report_invalid");
  for (const name of ["title", "details", "expectedBehavior", "actualBehavior", "reproductionSteps"])
    verifyRedactedField(report.fields[name], name, ["title", "details"].includes(name));
  for (const name of ["diagnostics", "history"]) {
    if (report.evidence[name] !== null) {
      verifyRedactedField(report.evidence[name], name);
      if (!report.evidence[name]) fail("artifact_evidence_empty");
    }
  }
  if (await fingerprint(report) !== value.draftFingerprint) fail("artifact_draft_fingerprint_mismatch");
  if (!exactKeys(receipt, ["schema", "reportId", "draftFingerprint", "approvedScopes", "status",
      "externalDeliveryStatus", "providerReceipt", "authenticatedConsent", "integrityScope", "receiptFingerprint"]) ||
      receipt.schema !== RECEIPT_SCHEMA || receipt.reportId !== value.reportId ||
      receipt.draftFingerprint !== value.draftFingerprint || !sameArray(receipt.approvedScopes, scopesFor(report)) ||
      receipt.status !== STATUS || receipt.externalDeliveryStatus !== "NOT_ATTEMPTED" || receipt.providerReceipt !== null ||
      receipt.authenticatedConsent !== false || receipt.integrityScope !== "LOCAL_CONTENT_FINGERPRINT_ONLY")
    fail("artifact_receipt_invalid");
  const { receiptFingerprint, ...body } = receipt;
  if (typeof receiptFingerprint !== "string" || !HEX64.test(receiptFingerprint) ||
      await fingerprint(body) !== receiptFingerprint) fail("artifact_receipt_fingerprint_mismatch");
  return { reportId: value.reportId, draftFingerprint: value.draftFingerprint, integrity: "LOCAL_FINGERPRINT_MATCH",
    externalDeliveryStatus: "NOT_ATTEMPTED", authenticatedConsent: false, diagnosticsIndependentlyVerified: false };
}
