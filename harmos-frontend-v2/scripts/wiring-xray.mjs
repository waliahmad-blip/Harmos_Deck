// X-ray every wiring path: served vs callable vs actually used.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const SRC = "src";
const walk = (d) => readdirSync(d, { withFileTypes: true })
  .flatMap((e) => e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]);
const files = walk(SRC).filter((f) => /\.(svelte|ts)$/.test(f));
const text = new Map(files.map((f) => [f, readFileSync(f, "utf8")]));

const canon = (p) => {
  let s = p.split("?")[0];
  s = s.replace(/\/\$\{[^}]*\}/g, "/{}");   // template path param
  s = s.replace(/\$\{[^}]*\}/g, "");        // template query suffix
  s = s.replace(/\/:[^/]+/g, "/{}");         // colon path param
  s = s.replace(/\{[^}]*\}/g, "{}");
  return s.replace(/\/+$/, "");
};

// every /v1 or /v2 path the frontend mentions
const called = new Map();
for (const [f, t] of text) {
  for (const m of t.matchAll(/["`](\/(?:v[12]|healthz|metrics|api)[^"'`\s]*)["`]/g)) {
    const raw = m[1];
    const key = canon(raw);
    if (!called.has(key)) called.set(key, { raw, where: [] });
    called.get(key).where.push(f);
  }
}

const spec = await (await fetch("http://127.0.0.1:8002/openapi.json")).json();
const served = new Map();
for (const p of Object.keys(spec.paths || {})) served.set(canon(p), p);

const show = (title, rows, cap = 14) => {
  console.log(`\n=== ${title} === ${rows.length}`);
  rows.slice(0, cap).forEach((r) => console.log("   " + r));
  if (rows.length > cap) console.log(`    … ${rows.length - cap} more`);
};

// 1. DANGEROUS: frontend calls a path the backend does not serve
const ghost = [];
for (const [k, v] of called) {
  if (served.has(k)) continue;
  if (v.where.every((w) => /api-contract|\.sample\./.test(w))) continue;
  ghost.push(`${v.raw}   <- ${[...new Set(v.where)].slice(0, 2).join(", ")}`);
}
show("CALLED BUT NOT SERVED (broken wiring)", ghost);

// 2. served but never mentioned anywhere in the frontend
const unwired = [];
for (const [k, p] of served) if (!called.has(k)) unwired.push(p);
show("SERVED BUT NEVER CALLED (unwired capability)", unwired, 20);

// 3. client methods defined but never used by any component
const apiSrc = text.get("src/lib/api.ts") || "";
const methods = [...apiSrc.matchAll(/^\s{4}(\w+):\s*(?:\(|async)/gm)].map((m) => m[1]);
const unused = [];
for (const m of new Set(methods)) {
  let used = false;
  for (const [f, t] of text) {
    if (f === "src/lib/api.ts") continue;
    if (new RegExp(`\\b${m}\\s*\\(`).test(t)) { used = true; break; }
  }
  if (!used) unused.push(m);
}
show("CLIENT METHODS NEVER USED (dead surface)", unused, 20);

console.log(`\nserved=${served.size} frontend-paths=${called.size} client-methods=${new Set(methods).size}`);
