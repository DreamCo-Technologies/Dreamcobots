// Builds website/data/division-jobs.json from the plain-text jobs in data/dreamco_training/division_jobs/.
// It uses the same reader teachers use (DreamSkill.fromSteps), and refuses any job that fails its
// checks or that the robot player can't finish.   node tools/build_division_jobs.mjs [--check]
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
await import(join(root, "website/skill-sim.js"));
const S = globalThis.DreamSkill;
const dir = join(root, "data/dreamco_training/division_jobs");
const crosswalk = JSON.parse(readFileSync(join(root, "config/generated/masterbot-55-domain-crosswalk.json"), "utf8"));
const divisions = new Map(crosswalk.domains.map((d) => [d.domain_id, d.domain_name]));

const jobs = [];
const problems = [];
for (const file of readdirSync(dir).filter((f) => f.endsWith(".txt")).sort()) {
  for (const block of readFileSync(join(dir, file), "utf8").split(/\n(?=Division:)/)) {
    const division = (block.match(/^Division:\s*(\S+)/m) || [])[1];
    if (!division) continue;
    const { sim, problems: found } = S.fromSteps(block);
    const goal = (block.match(/^Goal:\s*(.+)$/m) || [])[1];
    const job = { ...sim, id: `${division}-${sim.id}`, division, status: "published_first_party" };
    if (goal) job.goal = goal.trim();
    if (!divisions.has(division)) found.push(`unknown division "${division}"`);
    const played = found.length ? { ok: false } : S.playtest(job);
    if (!played.ok) found.push(`the robot player couldn't finish it${played.said ? ": " + played.said : ""}`);
    found.forEach((p) => problems.push(`${file} ${division}: ${p}`));
    jobs.push(job);
  }
}
const missing = [...divisions.keys()].filter((id) => !jobs.some((j) => j.division === id));
missing.forEach((id) => problems.push(`division ${id} has no job`));
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
const out = {
  schema: "dreamco.division_jobs.v1",
  generated_by: "tools/build_division_jobs.mjs",
  truth_boundary: "Practice jobs written by DreamCo, one per division, so every division course starts with something you do, not just read. They teach the order and the reasons. They don't replace product instructions, official rules, or a qualified professional.",
  sims: jobs.sort((a, b) => a.division.localeCompare(b.division)),
};
const text = JSON.stringify(out) + "\n";
const target = join(root, "website/data/division-jobs.json");
if (process.argv.includes("--check")) {
  const current = readFileSync(target, "utf8");
  if (current !== text) { console.error("website/data/division-jobs.json is stale: run node tools/build_division_jobs.mjs"); process.exit(1); }
} else {
  writeFileSync(target, text);
}
console.log(`${jobs.length} jobs for ${divisions.size} divisions, all checked and finished by the robot player`);
