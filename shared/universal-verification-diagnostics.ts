import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

/** Redact common credential formats before verification output reaches logs or artifacts. */
export function redactVerificationOutput(output: string): string {
  return output
    .replace(/\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/g, "[REDACTED_GITHUB_TOKEN]")
    .replace(/\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/g, "[REDACTED_AWS_KEY]")
    .replace(/\bsk-[A-Za-z0-9_-]{20,}\b/g, "[REDACTED_API_KEY]")
    .replace(/\bxox[baprs]-[A-Za-z0-9-]{10,}\b/g, "[REDACTED_SLACK_TOKEN]")
    .replace(/\bBearer\s+[A-Za-z0-9._~+/-]{16,}/gi, "Bearer [REDACTED]")
    .replace(/\b(password|secret|token|api[_-]?key)\s*([:=])\s*([^\s,;]+)/gi, "$1$2[REDACTED]");
}

/** Keep failure blocks and the final summary visible when CI output is long. */
export function summarizeVerificationOutput(output: string, maxCharacters = 30000): string {
  const safe = redactVerificationOutput(output);
  if (safe.length <= maxCharacters) return safe;
  const lines = safe.split(/\r?\n/);
  const selected = new Set<number>();
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index].trimStart();
    if (/^(?:not ok\b|# fail\b|FAIL\b|FAILED\b|ERROR\b|Traceback\b|AssertionError\b|(?:Type|Reference|Syntax)Error:|Error:|✖)/i.test(line)) {
      for (let nearby = Math.max(0, index - 3); nearby <= Math.min(lines.length - 1, index + 12); nearby += 1) {
        selected.add(nearby);
      }
    }
  }
  const indices = new Set<number>([...Array(Math.min(20, lines.length)).keys()]);
  for (const index of selected) indices.add(index);
  for (let index = Math.max(0, lines.length - 60); index < lines.length; index += 1) indices.add(index);
  const excerpt = [...indices].sort((a, b) => a - b).map(index => lines[index]).join("\n");
  if (excerpt.length <= maxCharacters) return excerpt;
  const half = Math.floor((maxCharacters - 40) / 2);
  return excerpt.slice(0, half) + "\n...[failure diagnostics truncated]...\n" + excerpt.slice(-half);
}

/** Persist complete, redacted verification output so CI artifacts retain actionable failures. */
export function persistVerificationLog(rootDirectory: string, expectationId: string, output: string): string {
  if (!/^[a-z0-9][a-z0-9-]{1,159}$/i.test(expectationId)) {
    throw new Error("Invalid verification expectation ID");
  }
  const logDirectory = resolve(rootDirectory, "logs");
  mkdirSync(logDirectory, { recursive: true });
  const logPath = resolve(logDirectory, expectationId + ".log");
  writeFileSync(logPath, redactVerificationOutput(output), "utf8");
  return logPath;
}

/** Extract failing test entries so a truncated summary still names what failed. */
export function failingTestDetails(output: string, maxLines = 30, maxCharacters = 20000): string {
  const lines = redactVerificationOutput(output).split("\n");
  const blocks: string[] = [];
  for (let index = 0; index < lines.length; index += 1) {
    if (!/^\s*(not ok \d+|✖ |FAILED )/.test(lines[index])) continue;
    let end = index + 1;
    while (end < lines.length && end < index + maxLines && !/^\s*(not ok|ok) \d+/.test(lines[end])) end += 1;
    blocks.push(lines.slice(index, end).join("\n"));
    index = end - 1;
  }
  return blocks.join("\n").slice(0, maxCharacters);
}
