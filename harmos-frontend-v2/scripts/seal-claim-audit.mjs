import { readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, relative } from "node:path";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
function walk(d, out = []) {
  for (const e of readdirSync(d)) {
    const p = join(d, e);
    if (statSync(p).isDirectory()) walk(p, out);
    else if (/\.(svelte|ts|js)$/.test(p)) out.push(p);
  }
  return out;
}
const PLANES = ["synod","conclave","bazar","agora","custody","custodian","herald","verdict",
  "machina","citadel","oracle","genesis","stamp","fleet","conduit","sentinel","chronicle"];

const findings = [];
for (const f of walk(SRC)) {
  const rel = relative(ROOT, f);
  readFileSync(f, "utf8").split("\n").forEach((ln, i) => {
    const t = ln.trim();
    if (t.startsWith("//") || t.startsWith("*") || t.startsWith("<!--")) return;
    if (/plane_cutovers/.test(ln)) {
      findings.push(["MED", rel, i + 1, "uses plane_cutovers as a sealing source; seal_streams is authoritative", t]);
    }
    if (!/SEALED/i.test(ln)) return;
    // A binding to a real sealed_* field is live data, not a claim.
    const binds = [...ln.matchAll(/\{([^}]+)\}/g)].map((m) => m[1]);
    if (binds.some((b) => /sealed/i.test(b))) return;
    if (/\bgo\(/.test(ln)) return; // navigation label, not a sealing assertion
    // Label says SEALED but the number bound beside it is not a sealed count.
    if (/SEALED/.test(ln.replace(/\{[^}]+\}/g, "")) && binds.length &&
        binds.some((b) => /count|total|_n\b|length/i.test(b) && !/sealed/i.test(b))) {
      findings.push(["MED", rel, i + 1, "label says SEALED but binds a non-sealed count", t]);
      return;
    }
    const named = PLANES.filter((p) => new RegExp("\\b" + p + "\\b", "i").test(ln));
    if (named.length) findings.push(["REVIEW", rel, i + 1, `static SEALED text near ${named.join(",")}`, t]);
  });
}
console.log("=== SEALING CLAIMS ===");
if (!findings.length) console.log("  none — no surface asserts a non-identity plane is sealed");
for (const [sev, f, l, msg, t] of findings) console.log(`${sev} ${f}:${l}  ${msg}\n     ${t}`);

const r = await fetch("http://127.0.0.1:8002/v1/proof/summary").catch(() => null);
if (r && r.ok) {
  const j = await r.json();
  const keys = Object.keys(j).filter((k) => /seal|plane|stream|root|anchor/i.test(k));
  console.log("\n=== LIVE proof/summary seal-shaped fields ===");
  for (const k of keys) console.log(`  ${k}: ${JSON.stringify(j[k]).slice(0, 200)}`);
  if (!keys.length) console.log("  (no seal-shaped fields exposed publicly)");
}
console.log(`\n${findings.length} findings`);
