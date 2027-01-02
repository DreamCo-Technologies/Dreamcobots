import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
globalThis.window = globalThis;
for (const file of ["world-sims", "world-engine", "maker-words", "game-rules", "vibe-maker", "app-builder-core"]) await import(`../website/${file}.js`);
const code = readFileSync(new URL("../website/buddy.js", import.meta.url), "utf8");
const part = code.slice(code.indexOf("async function answerWithBuilder"), code.indexOf("\n  async function send("));
// The page loads these files itself. Here they are already loaded, so loading is a no-op.
const { answer } = await import("data:text/javascript," + encodeURIComponent(`const document = { baseURI: "https://dreamco.test/" }; const window = globalThis; const load = async () => {};\nexport const answer = ${part.replaceAll("await import(", "await load(")}`));
const page = async (words) => (await answer(words))?.page ?? null;

test("Buddy sends each request to the maker that can build it", async () => {
  for (const [words, kind] of [["Make a 4D racing game in space", "game"], ["Build a game inspired by Need for Speed", "game"], ["Make a game inspired by Call of Duty", "game"], ["Make an original game inspired by Grand Theft Auto", "game"], ["Make a 4D open world city adventure", "game"], ["Invent a solar powered backpack", "invention"], ["Create an ad for Fresh Cuts, $20 fades", "ad"], ["simulate a flu outbreak", "simulation"], ["help me start a side job mowing lawns", "hustle"], ["make a lesson about fractions", "lesson"]]) {
    const to = await page(words);
    assert.ok(to?.startsWith(`dream-maker.html#make=${kind}&idea=`), `${words} -> ${to}`);
    assert.equal(decodeURIComponent(to.split("idea=")[1]), words);
  }
});

test("the earlier makers still get their own requests", async () => {
  assert.match(await page("make a space game with 8 stars"), /^vibe-game-builder\.html/);
  assert.match(await page("make me a trap beat"), /^my-studio\.html/);
  assert.match(await page("reverse engineer my barber app"), /^reverse-engineer\.html/);
});

test("questions and work for other tools are left alone", async () => {
  for (const words of ["what is a good ad?", "write a report on our ads", "make a plan for a lesson", "build a multiplayer racing game in Unity", "who invented the light bulb?"]) assert.equal(await page(words), null, words);
});

test("Buddy routes new supported and custom-required categories to the honest genre picker", async () => {
  for (const prompt of ["Build a rhythm dance game","Build a VR spatial game","Create a sports target game","Make a visual novel game","Build a tower defense game","Create a spatial puzzle game"]) {
    const result = await answer(prompt);
    assert.ok(result?.page.startsWith("dream-maker.html#make=game&idea="), prompt);
    assert.match(result.text, /unsupported features/);
  }
});

test("Buddy opens favorite-parts review even for unfamiliar game inspirations", async () => {
  const words = "Build a game with the best parts of my favorite games";
  const result = await answer(words);
  const url = new URL(result.page,"https://dreamco.test/");
  const args = new URLSearchParams(url.hash.slice(1));
  assert.equal(args.get("make"),"game");
  assert.equal(args.get("parts"),"1");
  assert.equal(args.get("idea"),words);
  assert.match(result.text,/Confirm the parts you enjoy/);
});
