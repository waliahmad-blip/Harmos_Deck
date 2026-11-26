import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const CONTRACT = "src/lib/api-contract.ts";
const LEDGER = "scripts/plane-coverage-ledger.json";
const ROUTES = "src/routes";
const COMPONENTS = "src/components";

function readPlanes(src) {
  const m = src.match(/export const API_PLANES:\s*string\[\]\s*=\s*\[([\s\S]*?)\];/);
  if (!m) throw new Error("API_PLANES not found in " + CONTRACT);
  return [...m[1].matchAll(/"([^"]+)"/g)].map((x) => x[1]);
}

function walk(dir) {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...walk(p));
    else if (e.name.endsWith(".svelte")) out.push(p);
  }
  return out;
}

function token(plane) {
  return plane.replace(/[\s-]/g, "").toLowerCase();
}

/** Pure detector. Returns the three ways the ledger can disagree with reality. */
function audit(planes, screenTexts, ledger) {
  const covered = new Set();
  for (const pl of planes) {
    const t = token(pl);
    if (screenTexts.some((s) => s.toLowerCase().includes(t))) covered.add(pl);
  }
  const exempt = Object.keys(ledger.uncovered ?? {});
  const uncovered = planes.filter((p) => !covered.has(p));
  return {
    covered,
    uncovered,
    unlisted: uncovered.filter((p) => !exempt.includes(p)),
    stale: exempt.filter((p) => !planes.includes(p)),
    newlyCovered: exempt.filter((p) => covered.has(p)),
  };
}

const contractSrc = fs.readFileSync(CONTRACT, "utf8");
const planes = readPlanes(contractSrc);
const ledger = JSON.parse(fs.readFileSync(LEDGER, "utf8"));
// A plane is surfaced either by a route screen or by a persistent
// component mounted in the shell. Scoping to routes alone reported the
// presenter as a gap when HarmosAgent has always carried it.
const screenFiles = [...walk(ROUTES), ...walk(COMPONENTS)];
const screenTexts = screenFiles.map((f) => fs.readFileSync(f, "utf8"));
const result = audit(planes, screenTexts, ledger);

test("contract declares planes", () => {
  assert.ok(planes.length > 0, "API_PLANES parsed empty");
  assert.ok(screenFiles.length > 0, "no screens found");
  assert.ok(screenFiles.some((f) => f.includes("components")), "component scope missing");
});

test("every uncovered plane is listed with a reason", () => {
  assert.deepEqual(result.unlisted, [],
    "planes with no screen and no ledger entry: " + result.unlisted.join(", "));
  for (const [k, v] of Object.entries(ledger.uncovered)) {
    assert.ok(typeof v === "string" && v.trim().length > 10,
      "ledger entry lacks a real reason: " + k);
  }
});

test("ledger carries no stale entries", () => {
  assert.deepEqual(result.stale, [],
    "ledger names planes that no longer exist: " + result.stale.join(", "));
});

test("ledger only tightens: a covered plane must be removed from it", () => {
  assert.deepEqual(result.newlyCovered, [],
    "these planes now have screens; delete their ledger entries in this commit: "
    + result.newlyCovered.join(", "));
});

test("exact count holds", () => {
  assert.equal(result.uncovered.length, Object.keys(ledger.uncovered).length,
    "uncovered count drifted from the ledger");
});

test("detector fires on an unlisted uncovered plane", () => {
  const r = audit([...planes, "synthetic-uncovered-plane"], screenTexts, ledger);
  assert.ok(r.unlisted.includes("synthetic-uncovered-plane"),
    "detector failed to flag a new uncovered plane: the gate would be vacuous");
});

test("detector fires on a stale ledger entry", () => {
  const r = audit(planes, screenTexts,
    { uncovered: { ...ledger.uncovered, "ghost-plane": "a reason long enough to pass" } });
  assert.ok(r.stale.includes("ghost-plane"), "detector failed to flag a stale entry");
});

test("detector fires when an exempted plane gains a screen", () => {
  const exempt = Object.keys(ledger.uncovered);
  assert.ok(exempt.length > 0, "ledger empty; this self-test needs a live entry");
  const probe = exempt[0];
  const r = audit(planes, [...screenTexts, probe], ledger);
  assert.ok(r.newlyCovered.includes(probe),
    "detector failed to demand tightening after coverage improved");
});

test("a space-bearing plane name is recorded as a contract defect", () => {
  const spaced = planes.filter((p) => /\s/.test(p));
  for (const p of spaced) {
    assert.ok(ledger.uncovered[p], "space-bearing plane not recorded: " + p);
    assert.match(ledger.uncovered[p], /DEFECT/i,
      "space-bearing plane must be labelled a defect: " + p);
  }
});
