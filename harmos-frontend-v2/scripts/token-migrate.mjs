// Exact-value colour migration: bare hex -> semantic scale token.
// Reuses an existing token when the value is identical; creates one only when
// needed. var(--x, #hex) fallbacks are left alone. Rendering never changes.
// usage: node scripts/token-migrate.mjs src/path/File.svelte
import { readFileSync, writeFileSync } from "node:fs";
const file = process.argv[2];
if (!file) { console.error("usage: node scripts/token-migrate.mjs <path.svelte>"); process.exit(1); }
let css = readFileSync("src/app.css", "utf8");
const existing = new Map();
for (const m of css.matchAll(/(--sc-[a-z0-9-]+):\s*#([0-9a-fA-F]{6});/g)) existing.set(m[2].toLowerCase(), m[1]);
const s = readFileSync(file, "utf8");
const a = s.indexOf("<style>"), b = s.indexOf("</style>", a);
if (a < 0 || b < 0) { console.error("no <style> block"); process.exit(1); }
const style = s.slice(a, b);
function hsl(hex) {
  const n = parseInt(hex, 16), r = ((n >> 16) & 255) / 255, g = ((n >> 8) & 255) / 255, bl = (n & 255) / 255;
  const mx = Math.max(r, g, bl), mn = Math.min(r, g, bl), l = (mx + mn) / 2, d = mx - mn;
  let h = 0, sat = 0;
  if (d) { sat = d / (1 - Math.abs(2 * l - 1)); h = mx === r ? ((g - bl) / d) % 6 : mx === g ? (bl - r) / d + 2 : (r - g) / d + 4; h *= 60; if (h < 0) h += 360; }
  return { h, sat, l };
}
function fam(hex) { const { h, sat } = hsl(hex);
  if (sat < 0.22) return "slate"; if (h >= 250 && h < 330) return "violet";
  if (h >= 180 && h < 250) return "azure"; if (h >= 80 && h < 180) return "mint"; return "tone"; }
const taken = new Set([...existing.values()]), added = new Map(), rows = [];
const out = style.replace(/#([0-9a-fA-F]{6})\b/g, (m, h, off) => {
  if (/var\(\s*--[a-zA-Z0-9-]+\s*,\s*$/.test(style.slice(Math.max(0, off - 40), off))) return m;
  const hex = h.toLowerCase();
  let name = existing.get(hex) || added.get(hex);
  if (!name) {
    const step = Math.round(hsl(hex).l * 100);
    name = "--sc-" + fam(hex) + "-" + step; let i = 2;
    while (taken.has(name)) name = "--sc-" + fam(hex) + "-" + step + "-" + (i++);
    taken.add(name); added.set(hex, name);
  }
  rows.push("#" + hex + " -> var(" + name + ")");
  return "var(" + name + ")";
});
if (!rows.length) { console.log("nothing to migrate"); process.exit(0); }
if (added.size) {
  const mi = css.indexOf("/* ── SEMANTIC COLOUR SCALE");
  const ri = css.indexOf(":root {", mi), ci = css.indexOf("}", ri);
  if (mi < 0 || ri < 0 || ci < 0) { console.error("scale block missing"); process.exit(1); }
  css = css.slice(0, ci) + [...added.entries()].map(([hex, n]) => "  " + n + ": #" + hex + ";").join("\n") + "\n" + css.slice(ci);
  writeFileSync("src/app.css", css);
}
writeFileSync(file, s.slice(0, a) + out + s.slice(b));
const counts = {}; for (const r of rows) counts[r] = (counts[r] || 0) + 1;
console.log(file + " | REUSED:" + (rows.length - added.size) + " NEW:" + added.size + " REPLACED:" + rows.length);
for (const [k, v] of Object.entries(counts)) console.log("  " + k + "  x" + v);
