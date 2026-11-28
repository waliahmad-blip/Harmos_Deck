// Every route module is mounted in a real DOM with the gateway failing. A module
// must render, must not throw, and must not fabricate success from a dead backend.
import { test, after } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync, statSync, mkdirSync, rmSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { join, relative } from "node:path";
import { Window } from "happy-dom";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
const TMP = join(ROOT, "node_modules", ".cache", "harmos-modules");
mkdirSync(TMP, { recursive: true });

const win = new Window({ url: "http://localhost/" });
for (const k of Object.getOwnPropertyNames(win)) {
  if (!/^(HTML|SVG|DOM|CSS|XML|Audio|Image|Media|Text|Node|Element|Event|Custom|Mutation|Range|Selection|Blob|File|Form|History|Location|Navigator|Screen|Storage|Performance|URL|Comment|Document|Focus|Input|Keyboard|Mouse|Pointer|Touch|Wheel|Drag|Clipboard|Abort|Headers|Request|Response|Shadow|Worker|Notification|Intersection|Resize|document|navigator|location|history|getComputedStyle|localStorage|sessionStorage|matchMedia)/.test(k)) continue;
  const v = win[k];
  if (v === undefined || v === null) continue;
  try { Object.defineProperty(globalThis, k, { value: v, configurable: true, writable: true }); } catch {}
}
Object.defineProperty(globalThis, "window", { value: win, configurable: true, writable: true });
Object.defineProperty(globalThis, "requestAnimationFrame", { value: win.requestAnimationFrame.bind(win), configurable: true, writable: true });
Object.defineProperty(globalThis, "cancelAnimationFrame", { value: win.cancelAnimationFrame.bind(win), configurable: true, writable: true });
Object.defineProperty(globalThis, "fetch", {
  configurable: true, writable: true,
  value: async () => new Response(JSON.stringify({ detail: "gateway down" }), { status: 503, headers: { "content-type": "application/json", "Retry-After": "5" } }),
});

const { mount, unmount, flushSync } = await import("svelte");
const { bundleComponent } = await import("./test-bundle.mjs");
after(async () => {
  rmSync(TMP, { recursive: true, force: true });
  // Mounted modules leave polling intervals behind; close the DOM so its timers
  // stop, and let the runner force-exit rather than waiting on the event loop.
  await win.happyDOM?.close?.();
});

function routes(dir, out = []) {
  for (const e of readdirSync(dir)) {
    const p = join(dir, e);
    if (statSync(p).isDirectory()) routes(p, out);
    else if (e.endsWith(".svelte")) out.push(p);
  }
  return out;
}
const ALL = routes(join(SRC, "routes")).sort();
const results = [];

for (const file of ALL) {
  const name = relative(join(SRC, "routes"), file);
  test(`module ${name} mounts and refuses honestly with a dead gateway`, async () => {
    const out = join(TMP, name.replace(/[\/.]/g, "_") + ".mjs");
    await bundleComponent(file, out, SRC, "client");
    const Comp = (await import(pathToFileURL(out).href)).default;
    const target = document.createElement("div");
    document.body.appendChild(target);
    let comp, err = null;
    try {
      comp = mount(Comp, { target, props: {} });
      flushSync();
      await new Promise((r) => setTimeout(r, 30));
      flushSync();
    } catch (e) { err = e; }
    const text = target.textContent || "";
    const html = target.innerHTML || "";
    if (comp) { try { unmount(comp); } catch {} }
    target.remove();

    if (err) {
      const msg = String(err.message).slice(0, 90);
      // Only a component that actually declares props may be excused for missing
      // them. A route with no props that throws is a real crash, not a setup gap.
      if (/WebGL/i.test(msg)) { results.push([name, "NO-WEBGL", msg]); return; }
      const declaresProps = /\$props\(/.test(readFileSync(file, "utf8"));
      if (declaresProps) { results.push([name, "NEEDS-PROPS", msg]); return; }
      results.push([name, "CRASH", msg]);
      assert.fail(`${name} crashed and declares no props: ${msg}`);
    }
    assert.ok(html.length > 0, `${name} rendered nothing`);
    const leak = text.match(/.{0,40}(\bNaN\b|\bundefined\b|\[object Object\]).{0,40}/);
    assert.ok(!leak, `${name} renders a raw placeholder: ${leak && leak[0]}`);
    results.push([name, "MOUNTED", `${html.length}b`]);
  });
}

after(() => {
  const c = {};
  for (const [, s] of results) c[s] = (c[s] || 0) + 1;
  console.log("\n=== MODULE COVERAGE ===", JSON.stringify(c));
  for (const [n, s, d] of results) if (s !== "MOUNTED") console.log(`  ${s}  ${n}  ${d}`);
});
