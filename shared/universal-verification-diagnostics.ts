import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

/** Persist complete verification output so CI artifacts retain actionable failures. */
export function persistVerificationLog(rootDirectory: string, expectationId: string, output: string): string {
  if (!/^[a-z0-9][a-z0-9-]{1,159}$/i.test(expectationId)) {
    throw new Error("Invalid verification expectation ID");
  }
  const logDirectory = resolve(rootDirectory, "logs");
  mkdirSync(logDirectory, { recursive: true });
  const logPath = resolve(logDirectory, `${expectationId}.log`);
  writeFileSync(logPath, output, "utf8");
  return logPath;
}

/** Extract failing test entries so a truncated summary still names what failed. */
export function failingTestDetails(output: string, maxLines = 30, maxCharacters = 20000): string {
  const lines = output.split("\n");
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
