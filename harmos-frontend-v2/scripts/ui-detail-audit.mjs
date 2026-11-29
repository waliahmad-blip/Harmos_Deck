// Ranks surfaces by the micro-detail they ACTUALLY carry. A component inherits
// hover/transition from shared classes in app.css, so reading only its own style
// block produces false positives — VerdictFeed and the popups are styled globally.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

const css = readFileSync("src/app.css", "utf8");
// class names that carry motion or hover globally
const globalMotion = new Set();
for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
  const [, sel, body] = m;
  if (!/transition:|animation:|:hover/.test(body) && !/:hover/.test(sel)) continue;
  for (const c of sel.matchAll(/\.([a-zA-Z][\w-]*)/g)) globalMotion.add(c[1]);
}

const files = [];
const walk = (d) => { for (const e of readdirSync(d)) {
  const p = join(d, e); statSync(p).isDirectory() ? walk(p) : p.endsWith(".svelte") && files.push(p); } };
walk("src/components"); walk("src/routes");

const rows = files.map((f) => {
  const s = readFileSync(f, "utf8");
  const si = s.indexOf("<style");
  const style = si > 0 ? s.slice(si) : "";
  const body = si > 0 ? s.slice(0, si) : s;
  const n = (re, t) => (t.match(re) || []).length;
  const used = new Set();
  for (const c of body.matchAll(/class="([^"]+)"/g))
    c[1].split(/\s+/).forEach((x) => used.add(x));
  const inherited = [...used].filter((c) => globalMotion.has(c));
  const ownTrans = n(/transition:/g, style), ownHover = n(/:hover/g, style);
  const noFb = style.replace(/var\([^)]*\)/g, "");
  const rawHex = noFb.match(/#[0-9a-fA-F]{3,8}\b/g) || [];
  return {
    f: f.replace("src/", ""), lines: s.split("\n").length,
    interactive: /<button|onclick=|role="button"/.test(body),
    asyncLoad: /await |load[A-Z]/.test(body),
    lists: /\{#each/.test(body), hasStyle: si > 0,
    motion: ownTrans + ownHover + n(/@keyframes/g, style) + inherited.length,
    inherited: inherited.slice(0, 4),
    rm: /prefers-reduced-motion/.test(style), focus: /:focus-visible/.test(style),
    tabnum: /tabular-nums/.test(style) || /tabular-nums/.test(css),
    live: /aria-live|role="status"/.test(body),
    rawHex: rawHex.length, hexes: [...new Set(rawHex)].slice(0, 4),
  };
});

const show = (t, l, fmt) => { console.log(`\n=== ${t} === ${l.length}`); l.slice(0, 12).forEach((r) => console.log("  " + fmt(r))); };
show("TRULY FLAT INTERACTIVE (no own AND no inherited motion)",
  rows.filter((r) => r.interactive && r.motion === 0).sort((a, b) => b.lines - a.lines),
  (r) => `${r.f} (${r.lines}L)`);
show("ASYNC BUT SILENT (no aria-live / role=status)",
  rows.filter((r) => r.asyncLoad && !r.live).sort((a, b) => b.lines - a.lines),
  (r) => `${r.f} (${r.lines}L)`);
show("PALETTE BREAKAGE (raw hex outside var fallback)",
  rows.filter((r) => r.rawHex > 0).sort((a, b) => b.rawHex - a.rawHex),
  (r) => `${r.f} ${r.rawHex}: ${r.hexes.join(" ")}`);
show("ANIMATED BUT NO REDUCED-MOTION GUARD",
  rows.filter((r) => !r.rm && /@keyframes|transition:/.test(readFileSync("src/" + r.f, "utf8"))).sort((a,b)=>b.lines-a.lines),
  (r) => `${r.f} (${r.lines}L)`);
console.log(`\nscanned ${rows.length} surfaces; ${globalMotion.size} global classes carry motion`);
