import { test, after } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, mkdirSync, rmSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { join } from "node:path";
import { compile } from "svelte/compiler";
import { render } from "svelte/server";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
const TMP = join(ROOT, "node_modules", ".cache", "harmos-behavior");
mkdirSync(TMP, { recursive: true });
after(() => rmSync(TMP, { recursive: true, force: true }));

const cache = new Map();
async function load(name, rel) {
  if (cache.has(name)) return cache.get(name);
  const file = join(SRC, rel);
  const { js } = compile(readFileSync(file, "utf8"), { generate: "server", filename: file });
  const out = join(TMP, name + ".mjs");
  writeFileSync(out, js.code);
  const mod = await import(pathToFileURL(out).href);
  cache.set(name, mod.default);
  return mod.default;
}
const html = async (name, rel, props) => render(await load(name, rel), { props }).body;

const AR = ["ActionRefusal", "components/ActionRefusal.svelte"];
const FS = ["FeedStale", "components/FeedStale.svelte"];
const LE = ["ListEmpty", "components/ListEmpty.svelte"];
const LF = ["LocalFallback", "components/LocalFallback.svelte"];

test("ActionRefusal renders the named action and its state clause", async () => {
  const b = await html(...AR, { label: "SHIPMENT", message: "signer down", dismiss: () => {} });
  assert.match(b, /SHIPMENT REFUSED/);
  assert.match(b, /TRADE STATE UNCHANGED/);
  assert.match(b, /signer down/);
});

test("ActionRefusal is an alert with labelled controls", async () => {
  const b = await html(...AR, { label: "TERMS", message: "x", dismiss: () => {} });
  assert.match(b, /role="alert"/);
  assert.match(b, /aria-label="Dismiss refusal"/);
  assert.match(b, /aria-label="Copy refusal detail"/);
});

test("ActionRefusal honours a custom state clause", async () => {
  const b = await html(...AR, { label: "SLA BREACH CHECK", message: "x", dismiss: () => {}, state: "NOTHING RECORDED" });
  assert.match(b, /NOTHING RECORDED/);
  assert.doesNotMatch(b, /TRADE STATE UNCHANGED/);
});

test("ActionRefusal switches accent and glyph on unconfirmed severity", async () => {
  const warn = await html(...AR, { label: "BATCH", message: "x", dismiss: () => {}, severity: "unconfirmed" });
  const hard = await html(...AR, { label: "BATCH", message: "x", dismiss: () => {} });
  assert.match(warn, /ar-warn/);
  assert.doesNotMatch(hard, /ar-warn/);
  assert.notEqual(warn.match(/<svg[\s\S]*?<\/svg>/)[0], hard.match(/<svg[\s\S]*?<\/svg>/)[0]);
});

test("ActionRefusal shows RETRY only when a retry handler exists", async () => {
  const withRetry = await html(...AR, { label: "X", message: "x", dismiss: () => {}, retry: () => {} });
  const without = await html(...AR, { label: "X", message: "x", dismiss: () => {} });
  assert.match(withRetry, /RETRY/);
  assert.doesNotMatch(without, /RETRY/);
});

test("ActionRefusal compact reflows to a single dense row", async () => {
  const b = await html(...AR, { label: "CHANNELS", message: "x", dismiss: () => {}, compact: true });
  assert.match(b, /ar-compact/);
  assert.match(b, /×/);
  assert.doesNotMatch(b, /COPY/);
  assert.doesNotMatch(b, /DISMISS<\/span>/);
});

test("ActionRefusal full density keeps copy and dismiss affordances", async () => {
  const b = await html(...AR, { label: "X", message: "x", dismiss: () => {} });
  assert.match(b, /COPY/);
  assert.match(b, /DISMISS/);
  assert.doesNotMatch(b, /ar-compact/);
});

test("FeedStale splits a joined label into one chip per feed", async () => {
  const b = await html(...FS, { label: "WALLETS · HOLDS · LEDGER" });
  const chips = b.match(/class="fs-chip mono[^"]*"/g) || [];
  assert.equal(chips.length, 3);
  for (const n of ["WALLETS", "HOLDS", "LEDGER"]) assert.ok(b.includes(n), n);
});

test("FeedStale renders a single chip for a single feed", async () => {
  const b = await html(...FS, { label: "LATENCY FEED" });
  assert.equal((b.match(/class="fs-chip mono[^"]*"/g) || []).length, 1);
});

test("FeedStale starts its staleness clock at zero and announces politely", async () => {
  const b = await html(...FS, { label: "ORDERS" });
  assert.match(b, /00:00/);
  assert.match(b, /role="status"/);
  assert.match(b, /aria-live="polite"/);
  assert.match(b, /SHOWING LAST KNOWN SAMPLE/);
});

test("FeedStale carries its provenance detail and offers re-read only when wired", async () => {
  const plain = await html(...FS, { label: "A", detail: "not a live reading" });
  const wired = await html(...FS, { label: "A", onRetry: () => {} });
  assert.match(plain, /not a live reading/);
  assert.doesNotMatch(plain, /RE-READ/);
  assert.match(wired, /RE-READ/);
});

test("ListEmpty renders bespoke copy for every list", async () => {
  const cases = [
    ["evidence", "NO EVIDENCE SERVED"], ["holds", "NO HOLDS SERVED"],
    ["ledger", "NO LEDGER ENTRIES SERVED"], ["settlements", "NO SETTLEMENTS SERVED"],
    ["deliveries", "NO DELIVERIES SERVED"], ["templates", "NO TEMPLATES SERVED"],
    ["webhooks", "NO WEBHOOKS SERVED"],
  ];
  for (const [icon, title] of cases) {
    const b = await html(...LE, { icon, title, body: "b", hint: "H" });
    assert.ok(b.includes(title), title);
    assert.match(b, /class="le-hint mono[^"]*"/);
    assert.match(b, /<svg/);
  }
});

test("ListEmpty injects its accent and draws a distinct glyph per icon", async () => {
  const a = await html(...LE, { icon: "holds", title: "T", body: "B", accent: "#f59e0b" });
  const b = await html(...LE, { icon: "webhooks", title: "T", body: "B", accent: "#22c55e" });
  assert.match(a, /--le-accent:\s*#f59e0b/);
  assert.match(b, /--le-accent:\s*#22c55e/);
  assert.notEqual(a.match(/<svg[\s\S]*?<\/svg>/)[0], b.match(/<svg[\s\S]*?<\/svg>/)[0]);
});

test("ListEmpty omits the hint pill when no hint is given", async () => {
  const b = await html(...LE, { icon: "ledger", title: "T", body: "B" });
  assert.doesNotMatch(b, /le-hint/);
});

test("LocalFallback labels the estimate as a client-side heuristic", async () => {
  const b = await html(...LF, {});
  assert.match(b, /LOCAL HEURISTIC/);
  assert.match(b, /client-side estimate/);
  assert.match(b, /role="status"/);
});

test("LocalFallback accepts an override label and detail", async () => {
  const b = await html(...LF, { label: "OFFLINE ESTIMATE", detail: "engine unreachable" });
  assert.match(b, /OFFLINE ESTIMATE/);
  assert.match(b, /engine unreachable/);
});

test("LocalFallback marks the estimate as non-authoritative", async () => {
  const b = await html(...LF, {});
  assert.match(b, /NOT THE ENGINE/);
  assert.match(b, /lf-hatch/);
  assert.match(b, /lf-pill/);
});

test("LocalFallback exposes a breathing medallion and a status region", async () => {
  const b = await html(...LF, {});
  assert.match(b, /lf-ring/);
  assert.match(b, /role="status"/);
  assert.match(b, /aria-live="polite"/);
});

test("LocalFallback keeps its default estimate copy intact", async () => {
  const b = await html(...LF, {});
  assert.match(b, /Server simulate is unavailable/);
  assert.match(b, /not the engine&#39;s ruling|not the engine's ruling/);
});

test("LocalFallback override replaces both label and detail", async () => {
  const b = await html(...LF, { label: "OFFLINE ESTIMATE", detail: "engine unreachable" });
  assert.match(b, /OFFLINE ESTIMATE/);
  assert.doesNotMatch(b, /LOCAL HEURISTIC/);
  assert.match(b, /engine unreachable/);
});
