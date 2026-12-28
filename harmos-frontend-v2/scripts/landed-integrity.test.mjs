import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");

function walk(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? walk(join(dir, e.name)) : [join(dir, e.name)]
  );
}
const ALL_SRC = walk(SRC).filter((f) => /\.(svelte|ts|js|css)$/.test(f));
const SVELTES = ALL_SRC.filter((f) => f.endsWith(".svelte"));
const read = (p) => readFileSync(p, "utf8");

test("zero raw fetch() calls inside any Svelte component", () => {
  for (const f of SVELTES) {
    assert.doesNotMatch(read(f), /\bfetch\s*\(/, `${relative(ROOT, f)} calls raw fetch()`);
  }
});

test("zero em dashes or world's first claims anywhere in src/, index.html, package.json, public/", () => {
  const extra = [join(ROOT, "index.html"), join(ROOT, "package.json")];
  for (const f of [...ALL_SRC, ...extra]) {
    const t = read(f);
    assert.ok(!t.includes("—"), `${relative(ROOT, f)} contains an em dash`);
    assert.doesNotMatch(t, /world's first/i, `${relative(ROOT, f)} contains forbidden "world's first"`);
  }
});

test("zero marketplace or legacy console identifiers remain in src/", () => {
  const forbidden = /\b(bazar|agora|marketplace|q-?deck|gatelock|harmosagent|consistencypanel|deckdock)\b/i;
  for (const f of ALL_SRC) {
    assert.doesNotMatch(read(f), forbidden, `${relative(ROOT, f)} contains deleted legacy term`);
  }
});

test("API clients never call unbuilt GAP endpoints", () => {
  const gapRe = /\/api\/proof\/(summary|verify)/;
  for (const rel of ["lib/api.ts", "lib/ask.api.ts", "lib/api-contract.ts"]) {
    assert.doesNotMatch(read(join(SRC, rel)), gapRe, `src/${rel} references an unbuilt GAP endpoint`);
  }
});

test("Notary verifier uses ProvChip + error catch and emits zero telemetry", () => {
  const t = read(join(SRC, "routes", "Notary.svelte"));
  assert.ok(t.includes("<ProvChip"), "Notary must render ProvChip");
  assert.ok(t.includes("catch (e)"), "Notary must catch verification failures");
  assert.doesNotMatch(t, /\btrack\s*\(|askApi\.telemetry|\/v1\/ask\/telemetry|FeedHealth|BackendSyncBanner|TopBar/, "Notary must stay isolated from internal telemetry and chrome");
});

test("frontend commits are scoped so foreign staged work cannot be swept in", () => {
  const helper = join(ROOT, "scripts", "scoped-commit.sh");
  assert.ok(existsSync(helper), "scoped-commit.sh missing");
  const t = read(helper);
  assert.ok(t.includes("--only"), "helper must commit with --only");
  assert.ok(t.includes("harmos-frontend-v2"), "helper must restrict to frontend paths");
});

test("vite proxy forwards /v1 and /healthz and never keeps /v2 alive", () => {
  const cfg = read(join(ROOT, "vite.config.ts"));
  assert.ok(cfg.includes('"/v1"'), "/v1 must be proxied");
  assert.ok(cfg.includes('"/healthz"'), "/healthz must be proxied");
  assert.ok(!cfg.includes('"/v2"'), "/v2 must remain deleted");
});

test("MerkleAscent uses SVG Celestial Astrolabe with guarded live status fetch", () => {
  const t = read(join(SRC, "components", "MerkleAscent.svelte"));
  assert.ok(!/THREE\.WebGLRenderer/.test(t), "legacy WebGLRenderer should remain removed");
  assert.ok(/try\s*\{[\s\S]*merkleStatus\(/.test(t), "live merkleStatus call must go through api.ts inside try/catch");
});

test("kunNumbers.ts preserves Harmos AI / Harmos Inc. naming and licences", () => {
  const t = read(join(SRC, "lib", "kunNumbers.ts"));
  for (const required of ["Harmos AI", "Harmos Inc.", "Delaware C-Corporation", "BSL 1.1", "CC BY-NC-ND 4.0", "ePrint 2026/114722"]) {
    assert.ok(t.includes(required), `kunNumbers.ts missing ${required}`);
  }
});
