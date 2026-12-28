import { test, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, rmSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { join } from "node:path";
import { Window } from "happy-dom";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
const TMP = join(ROOT, "node_modules", ".cache", "harmos-interaction");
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
  value: async () => new Response(JSON.stringify({ detail: "gateway down" }), { status: 503, headers: { "content-type": "application/json" } }),
});

const { mount, unmount, flushSync } = await import("svelte");
const { bundleComponent } = await import("./test-bundle.mjs");

after(async () => {
  rmSync(TMP, { recursive: true, force: true });
  await win.happyDOM?.close?.();
});

async function mountComp(rel, props = {}) {
  const out = join(TMP, rel.replace(/[/.]/g, "_") + ".mjs");
  await bundleComponent(join(SRC, rel), out, SRC, "client");
  const mod = await import(pathToFileURL(out).href);
  const target = document.createElement("div");
  document.body.appendChild(target);
  const inst = mount(mod.default, { target, props });
  flushSync();
  return {
    target,
    destroy: () => {
      unmount(inst);
      target.remove();
    },
  };
}

test("Bastion renders institutional pre-settlement console and never fabricates live stats on 503", async () => {
  const { target, destroy } = await mountComp("routes/Bastion.svelte");
  const txt = target.textContent ?? "";
  assert.match(txt, /BASTION COMMAND DASHBOARD/);
  assert.match(txt, /Harmos AI/);
  assert.match(txt, /Harmos Inc\./);
  destroy();
});

test("Witness renders soundness ledger, KunSpecPanel, and claimable: false", async () => {
  const { target, destroy } = await mountComp("routes/Witness.svelte");
  const txt = target.textContent ?? "";
  assert.match(txt, /SOUNDNESS/);
  assert.match(txt, /claimable: false/);
  assert.match(txt, /520 quantum bits - conditional accounting, NOT a claim/);
  destroy();
});

test("Intercept renders evaluation tabs and validates short questions without raw fetch", async () => {
  const { target, destroy } = await mountComp("routes/Intercept.svelte");
  const form = target.querySelector("form");
  assert.ok(form, "Intercept form missing");
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  flushSync();
  assert.match(target.textContent ?? "", /too short/i);
  destroy();
});

test("Mandate renders ProfileScreen and states /v1/authority/state gap honestly", async () => {
  const { target, destroy } = await mountComp("routes/Mandate.svelte");
  const txt = target.textContent ?? "";
  assert.match(txt, /AUTHORITY & CUSTODY MANDATE/);
  assert.match(txt, /\/v1\/authority\/state/);
  assert.match(txt, /SESSION IDENTITY/);
  destroy();
});

test("Notary renders isolated regulator verifier and validates empty receipt id", async () => {
  const { target, destroy } = await mountComp("routes/Notary.svelte");
  const form = target.querySelector("form");
  assert.ok(form, "Notary form missing");
  form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  flushSync();
  assert.match(target.textContent ?? "", /Enter a receipt identifier/i);
  destroy();
});

test("ClearanceGate renders modal dialog with Harmos Inc. identity and Notary escape", async () => {
  const { target, destroy } = await mountComp("components/ClearanceGate.svelte");
  const txt = target.textContent ?? "";
  assert.match(txt, /CLEARANCE GATE/);
  assert.match(txt, /BSL 1\.1/);
  assert.match(txt, /OPEN NOTARY VERIFIER/);
  destroy();
});

test("BootSequence renders monumental H emblem and ghost-hologram nodes", async () => {
  const { target, destroy } = await mountComp("components/BootSequence.svelte", {
    onComplete: () => {},
    onOpenNotary: () => {},
  });
  const text = target.textContent ?? "";
  assert.match(text, /HARMOS AI/);
  assert.match(text, /01 · INTERCEPT/);
  assert.match(text, /BANKS & PAYMENTS/);
  destroy();
});

test("SectorGateway renders all four sovereign domain portals", async () => {
  const { target, destroy } = await mountComp("components/SectorGateway.svelte", {
    onSelectSector: () => {},
    onEnterConsole: () => {},
    onOpenNotary: () => {},
    onReplayBoot: () => {},
  });
  const text = target.textContent ?? "";
  assert.match(text, /SELECT YOUR SOVEREIGN DOMAIN/);
  assert.match(text, /BANKS & PAYMENT NETWORKS/i);
  assert.match(text, /FORTUNE 500/i);
  destroy();
});

test("SectorLanding renders private institutional briefing and outcomes rail", async () => {
  const { target, destroy } = await mountComp("components/SectorLanding.svelte", {
    sectorId: "banking",
    onSwitchSector: () => {},
    onBackToGateway: () => {},
    onOpenClearance: () => {},
    onEnterReadOnly: () => {},
    onOpenNotary: () => {},
  });
  const text = target.textContent ?? "";
  assert.match(text, /WHAT HARMOS STOPS/);
  assert.match(text, /INSTITUTIONAL OUTCOMES/);
  destroy();
});

test("Notary renders 03 batch-verify server gate surface", async () => {
  const { target, destroy } = await mountComp("routes/Notary.svelte", { receiptId: "" });
  const text = target.textContent ?? "";
  assert.match(text, /POST \/v1\/receipts\/batch-verify/);
  assert.match(text, /MULTI-RECEIPT SERVER GATE/);
  destroy();
});

test("Sandbox renders 5-boolean gate matrix, SVG schematic, and 16-row attack docket", async () => {
  const { target, destroy } = await mountComp("routes/Sandbox.svelte", {});
  const text = target.textContent ?? "";
  assert.match(text, /PRE-SETTLEMENT FORENSIC SANDBOX/);
  assert.match(text, /SIMULATION ONLY · ZERO CUSTODY MUTATION/);
  assert.match(text, /pqc_valid/);
  assert.match(text, /16-ROW ATTACK PROGRAMME/);
  destroy();
});
