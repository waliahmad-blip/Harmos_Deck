import { readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, relative } from "node:path";

const BE = "http://127.0.0.1:8002";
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
const sources = walk(SRC).map((f) => ({ f: relative(ROOT, f), t: readFileSync(f, "utf8") }));
const usedBy = (stem) => sources.filter((s) => s.t.includes(stem)).map((s) => s.f).slice(0, 3);

async function probe(url, method) {
  const c = new AbortController();
  const t = setTimeout(() => c.abort(), 6000);
  try {
    const init = method === "GET" ? {} : { method, headers: { "content-type": "application/json" }, body: "{}" };
    const r = await fetch(url, { ...init, signal: c.signal });
    return r.status;
  } catch { return 0; } finally { clearTimeout(t); }
}

const spec = await (await fetch(BE + "/openapi.json")).json();
const rows = [];
for (const [path, ops] of Object.entries(spec.paths || {})) {
  if (!/verify|proof|receipt|anchor/i.test(path)) continue;
  if (/register|create|mint|issue/i.test(path)) continue;
  for (const method of Object.keys(ops)) {
    if (!["get", "post"].includes(method)) continue;
    const url = BE + path.replace(/\{[^}]+\}/g, "probe_nonexistent");
    const status = await probe(url, method.toUpperCase());
    const gated = status === 401 || status === 403;
    const declared = JSON.stringify(ops[method].security ?? "inherits");
    const stem = path.split("{")[0].replace(/\/$/, "");
    rows.push({ path, method: method.toUpperCase(), status, gated, declared, users: usedBy(stem) });
  }
}
rows.sort((a, b) => (b.gated - a.gated) || a.path.localeCompare(b.path));

console.log("=== VERIFICATION SURFACE · PUBLIC vs GATED ===");
for (const r of rows) {
  console.log(`${r.gated ? "GATED " : "PUBLIC"} ${r.method.padEnd(4)} ${r.path.padEnd(52)} HTTP ${String(r.status).padEnd(3)} sec=${r.declared}`);
  if (r.users.length) console.log(`         used by: ${r.users.join(", ")}`);
}
const gated = rows.filter((r) => r.gated);
const usedGated = gated.filter((r) => r.users.length);
console.log(`\n${rows.length} verification endpoints · ${gated.length} GATED · ${usedGated.length} GATED and referenced by frontend`);
if (usedGated.length) {
  console.log("--- sovereignty risk: frontend calls these without an account ---");
  for (const r of usedGated) console.log(`  ${r.method} ${r.path}  <- ${r.users.join(", ")}`);
}
