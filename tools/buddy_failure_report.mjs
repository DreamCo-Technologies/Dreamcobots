/**
 * Offline owner CLI: preview a selected JSON input, explicitly approve the exact
 * redacted preview, export locally, or verify an exported package's integrity.
 * Does not read device logs/history automatically, send a report, or sign consent.
 */
import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";
import {
  FailureReportError, FailureReportSession, MAX_JSON_BYTES,
  parseBoundedJson, verifyFailureReportExport,
} from "../website/buddy-failure-report-contract.js";

const fail = (code) => { throw new FailureReportError(code); };
const usage = "Usage: node tools/buddy_failure_report.mjs preview INPUT.json [--include-diagnostics] [--include-history]\n" +
  "       node tools/buddy_failure_report.mjs export INPUT.json --output REPORT.json [--include-diagnostics] [--include-history]\n" +
  "       node tools/buddy_failure_report.mjs verify REPORT.json\n" +
  "The input is only manually selected text. Diagnostics/history are excluded by default. Export prompts for the exact draft fingerprint and separate private scope approvals. No network submission.";

function parseArgs(args) {
  const [command, input, ...flags] = args;
  if (!["preview", "export", "verify"].includes(command) || !input || input.startsWith("--")) fail("invalid_cli_arguments");
  const selection = { includeDiagnostics: false, includeHistory: false };
  let output = null;
  const seen = new Set();
  for (let i = 0; i < flags.length; i++) {
    const flag = flags[i];
    if (seen.has(flag)) fail("invalid_cli_arguments");
    seen.add(flag);
    if (flag === "--include-diagnostics" && command !== "verify") selection.includeDiagnostics = true;
    else if (flag === "--include-history" && command !== "verify") selection.includeHistory = true;
    else if (flag === "--output" && command === "export" && flags[i + 1] && !flags[i + 1].startsWith("--")) output = flags[++i];
    else fail("invalid_cli_arguments");
  }
  if (command === "export" && !output) fail("output_path_required");
  return { command, input, output, selection };
}

function readSelectedJson(file) {
  let fd;
  try {
    const stat = fs.lstatSync(file);
    if (!stat.isFile() || stat.isSymbolicLink()) fail("selected_input_not_regular_file");
    if (stat.size < 1 || stat.size > MAX_JSON_BYTES) fail("report_file_size_out_of_bounds");
    fd = fs.openSync(file, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW || 0) | (fs.constants.O_NONBLOCK || 0));
    const actual = fs.fstatSync(fd);
    if (!actual.isFile()) fail("selected_input_not_regular_file");
    if (actual.size < 1 || actual.size > MAX_JSON_BYTES) fail("report_file_size_out_of_bounds");
    const buffer = Buffer.alloc(MAX_JSON_BYTES + 1);
    let count = 0;
    while (count < buffer.length) {
      const n = fs.readSync(fd, buffer, count, buffer.length - count, null);
      if (!n) break;
      count += n;
    }
    if (!count || count > MAX_JSON_BYTES) fail("report_file_size_out_of_bounds");
    let text;
    try { text = new TextDecoder("utf-8", { fatal: true }).decode(buffer.subarray(0, count)); }
    catch { fail("report_input_encoding_invalid"); }
    return parseBoundedJson(text);
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
}
function safeOutputPath(file) {
  const absolute = path.resolve(file);
  const realParent = fs.realpathSync(path.dirname(absolute));
  let parent = realParent;
  while (true) {
    if (fs.existsSync(path.join(parent, ".git"))) fail("report_export_must_be_outside_repository");
    const next = path.dirname(parent);
    if (next === parent) break;
    parent = next;
  }
  return path.join(realParent, path.basename(absolute));
}
function writeExclusive(file, value) {
  const data = JSON.stringify(value, null, 2) + "\n";
  const bytes = Buffer.from(data, "utf8");
  if (bytes.length > MAX_JSON_BYTES) fail("report_export_size_out_of_bounds");
  // Write only to an explicitly selected local file; reject overwrites/symlinks.
  const output = safeOutputPath(file);
  const fd = fs.openSync(output, "wx", 0o600);
  try { fs.writeFileSync(fd, bytes); }
  catch (error) {
    fs.closeSync(fd);
    try { fs.unlinkSync(output); } catch { /* Owner may remove a partial local file. */ }
    throw error;
  }
  fs.closeSync(fd);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const input = readSelectedJson(args.input);
  if (args.command === "verify") {
    console.log(JSON.stringify(await verifyFailureReportExport(input), null, 2));
    return;
  }
  const session = new FailureReportSession();
  const draft = await session.createDraft(input, args.selection);
  console.log(JSON.stringify(draft, null, 2));
  if (args.command === "preview") return;
  // No noninteractive bypass flag or reusable approval file; exact preview first.
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  const lines = rl[Symbol.asyncIterator]();
  async function prompt(text) {
    process.stderr.write(text + "\n");
    const next = await lines.next();
    return next.done ? "" : next.value.trim();
  }
  try {
    const confirmed = await prompt("Review the redacted preview. Type its full draftFingerprint to approve LOCAL EXPORT, or CANCEL:");
    if (confirmed !== draft.draftFingerprint) {
      session.cancel();
      console.error("CANCELLED_NOT_EXPORTED");
      return;
    }
    const diagnostics = draft.report.evidence.diagnostics !== null;
    const history = draft.report.evidence.history !== null;
    if (diagnostics && await prompt("Type INCLUDE DIAGNOSTICS to approve exporting the selected redacted logs, or CANCEL:") !== "INCLUDE DIAGNOSTICS") {
      session.cancel(); console.error("CANCELLED_NOT_EXPORTED"); return;
    }
    if (history && await prompt("Type INCLUDE HISTORY to approve exporting the selected redacted history, or CANCEL:") !== "INCLUDE HISTORY") {
      session.cancel(); console.error("CANCELLED_NOT_EXPORTED"); return;
    }
    session.approve({ draftFingerprint: confirmed, reportText: true, diagnostics, history });
    const artifact = await session.prepareExport(confirmed);
    await verifyFailureReportExport(artifact);
    writeExclusive(args.output, artifact);
    console.error("LOCAL_EXPORT_WRITTEN_NOT_SUBMITTED: " + artifact.reportId + ". No external delivery attempted.");
  } finally { rl.close(); }
}

main().catch((error) => {
  // Don't reflect unvalidated file paths, raw diagnostics, or exception stacks.
  console.error(error instanceof FailureReportError ? error.message : "local_report_operation_failed");
  process.exitCode = 2;
});
