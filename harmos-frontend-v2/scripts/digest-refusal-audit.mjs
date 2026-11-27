import { readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, relative } from "node:path";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
function walk(d, out = []) {
  for (const e of readdirSync(d)) {
    const p = join(d, e);
    if (statSync(p).isDirectory()) walk(p, out);
    else if (/\.(svelte|ts)$/.test(p)) out.push(p);
  }
  return out;
}

// A surface is in scope if it renders receipt / proof / verification payloads.
const CONSUMES = /receipt|merkle|proof|verify|anchor|digest|signature/i;
const HANDLES = /digest_algorithm|algorithmAcceptable|algorithmForeign|algorithmRefusalDetail|SIGNATURE_WIDTH_REFUSAL|ALGORITHM_UNDECLARED/;
// A real verdict line binds a verification RESULT and shows a positive badge.
const RESULT_BIND = /verified|signatureOk|hash_format_valid|content_digest|anchor_state|\.compliant|\.valid\b|pathChecked|receiptDigest/;
const POSITIVE = /\bVERIFIED\b|\bVALID\b|\bPASS\b|\bSEALED\b|\bANCHORED\b|✓/;

const rows = [];
for (const f of walk(SRC)) {
  const rel = relative(ROOT, f);
  if (/lib\/(verifyProof|verifyCopy|rfc6962|proof)\.ts$/.test(rel)) continue; // the primitives themselves
  const t = readFileSync(f, "utf8");
  const consumes = CONSUMES.test(t) && /(gateway|api)\.\w+\.\w*(receipt|proof|verify|anchor)\w*\s*\(|loadProof|verifyMerklePath|ReceiptProof/i.test(t);
  if (!consumes) continue;
  const handles = HANDLES.test(t);
  const verdictLines = [];
  t.split("\n").forEach((ln, i) => {
    const tr = ln.trim();
    if (tr.startsWith("//") || tr.startsWith("*")) return;
    if (RESULT_BIND.test(ln) && POSITIVE.test(ln)) verdictLines.push(`${rel}:${i + 1}  ${tr.slice(0, 150)}`);
  });
  const asserts = verdictLines.length > 0;
  rows.push({ rel, handles, asserts, verdictLines });
}
rows.sort((a, b) => (a.handles - b.handles) || a.rel.localeCompare(b.rel));

console.log("=== DIGEST-ALGORITHM REFUSAL COVERAGE ===");
for (const r of rows) {
  const state = r.handles ? "COVERED" : (r.asserts ? "GAP+VERDICT" : "GAP");
  console.log(`${state.padEnd(12)} ${r.rel}`);
}
const gaps = rows.filter((r) => !r.handles);
const risky = gaps.filter((r) => r.asserts);
console.log(`\n${rows.length} receipt surfaces · ${gaps.length} without digest handling · ${risky.length} of those also render a verdict`);
if (risky.length) {
  console.log("--- renders a verdict without checking the declared digest ---");
  risky.forEach((r) => { console.log("  " + r.rel); r.verdictLines.forEach((l) => console.log("      " + l)); });
}
