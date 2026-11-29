import { test, after } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, mkdirSync, rmSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
import { join } from "node:path";
import { Window } from "happy-dom";
import { compile } from "svelte/compiler";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
const TMP = join(ROOT, "node_modules", ".cache", "harmos-interaction");
mkdirSync(TMP, { recursive: true });

const win = new Window({ url: "http://localhost/" });
for (const k of ["document","navigator","location","history","Node","Element","HTMLElement",
  "SVGElement","Text","Comment","DocumentFragment","CustomEvent","Event","MouseEvent",
  "KeyboardEvent","InputEvent","FocusEvent","getComputedStyle","MutationObserver",
  "HTMLInputElement","HTMLButtonElement","HTMLTemplateElement","ShadowRoot"]) {
  if (win[k] === undefined) continue;
  // Node 22 exposes some of these (navigator) as getter-only globals, so plain
  // assignment throws. defineProperty replaces them regardless.
  Object.defineProperty(globalThis, k, { value: win[k], configurable: true, writable: true });
}
// Svelte's event delegation reaches for DOM constructors beyond the handful
// above (HTMLMediaElement among them). Sweep the whole interface surface rather
// than hand-listing and rediscovering each missing one as a failure.
for (const k of Object.getOwnPropertyNames(win)) {
  if (!/^(HTML|SVG|DOM|CSS|XML|Audio|Image|Media|Text|Node|Element|Event|Custom|Mutation|Range|Selection|Blob|File|Form|History|Location|Navigator|Screen|Storage|Performance|URL|localStorage|sessionStorage|matchMedia|getComputedStyle)/.test(k)) continue;
  const v = win[k];
  if (v === undefined || v === null) continue;
  try { Object.defineProperty(globalThis, k, { value: v, configurable: true, writable: true }); } catch {}
}
Object.defineProperty(globalThis, "window", { value: win, configurable: true, writable: true });
Object.defineProperty(globalThis, "requestAnimationFrame", { value: win.requestAnimationFrame.bind(win), configurable: true, writable: true });
Object.defineProperty(globalThis, "cancelAnimationFrame", { value: win.cancelAnimationFrame.bind(win), configurable: true, writable: true });

const { mount, unmount, flushSync } = await import("svelte");
after(() => { rmSync(TMP, { recursive: true, force: true }); win.happyDOM?.close?.(); });

const { bundleComponent } = await import("./test-bundle.mjs");
const cache = new Map();
async function load(rel) {
  if (cache.has(rel)) return cache.get(rel);
  const out = join(TMP, rel.replace(/[\/.]/g, "_") + ".mjs");
  await bundleComponent(join(SRC, rel), out, SRC, "client");
  const mod = await import(pathToFileURL(out).href);
  cache.set(rel, mod.default);
  return mod.default;
}
async function withMount(rel, props, fn) {
  const Comp = await load(rel);
  const target = document.createElement("div");
  document.body.appendChild(target);
  const comp = mount(Comp, { target, props });
  flushSync();
  try { await fn(target); } finally { unmount(comp); target.remove(); }
}
const settle = async () => { await new Promise((r) => setTimeout(r, 0)); flushSync(); };
const settleUntil = async (pred, ms = 3000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    await new Promise((r) => setTimeout(r, 10));
    flushSync();
    if (pred()) return true;
  }
  return false;
};

const AR = "components/ActionRefusal.svelte";
const FS = "components/FeedStale.svelte";
const VP = "components/VerifyPanel.svelte";

test("DISMISS actually invokes the dismiss handler", async () => {
  let calls = 0;
  await withMount(AR, { label: "X", message: "m", dismiss: () => { calls++; } }, (t) => {
    t.querySelector(".ar-dismiss").click(); flushSync();
    assert.equal(calls, 1);
  });
});

test("RETRY actually invokes the retry handler", async () => {
  let calls = 0;
  await withMount(AR, { label: "X", message: "m", dismiss: () => {}, retry: () => { calls++; } }, (t) => {
    const b = t.querySelector(".ar-retry");
    assert.ok(b && !b.disabled, "retry must be enabled with no cooldown");
    b.click(); flushSync();
    assert.equal(calls, 1);
  });
});

test("a cooldown disables RETRY and shows the remaining seconds", async () => {
  await withMount(AR, { label: "X", message: "m", dismiss: () => {}, retry: () => {}, retryAfterS: 5 }, (t) => {
    const b = t.querySelector(".ar-retry");
    assert.ok(b.disabled, "retry must be disabled during cooldown");
    assert.match(b.textContent, /5s/);
    assert.ok(t.querySelector(".ar-ring"), "countdown ring must render");
  });
});

test("Escape dismisses the refusal", async () => {
  let calls = 0;
  await withMount(AR, { label: "X", message: "m", dismiss: () => { calls++; } }, () => {
    win.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    flushSync();
    assert.equal(calls, 1);
  });
});

test("COPY writes the refusal detail to the clipboard", async () => {
  let written = "";
  Object.defineProperty(globalThis.navigator, "clipboard", {
    configurable: true, value: { writeText: async (s) => { written = s; } },
  });
  await withMount(AR, { label: "TERMS", message: "signer down", dismiss: () => {} }, async (t) => {
    t.querySelector(".ar-copy").click();
    await settle();
    assert.match(written, /TERMS REFUSED/);
    assert.match(written, /signer down/);
    assert.match(t.querySelector(".ar-copy").textContent, /COPIED/);
  });
});

test("FeedStale RE-READ invokes its handler", async () => {
  let calls = 0;
  await withMount(FS, { label: "WALLETS", onRetry: () => { calls++; } }, (t) => {
    t.querySelector(".fs-retry").click(); flushSync();
    assert.equal(calls, 1);
  });
});

test("VerifyPanel does not call the loader for an empty receipt number", async () => {
  let calls = 0;
  await withMount(VP, { loadProof: async () => { calls++; return {}; } }, async (t) => {
    t.querySelector("button[type=submit]").click();
    await settle();
    assert.equal(calls, 0);
  });
});

test("VerifyPanel passes the typed receipt number to the loader", async () => {
  const seen = [];
  await withMount(VP, { loadProof: async (id) => { seen.push(id); return { hasReceipt: false, signatureOk: null, fingerprint: null, receiptDigestHex: null, pathHex: null, root: null, blockHeight: null }; } }, async (t) => {
    const inp = t.querySelector("input");
    inp.value = "R-42";
    inp.dispatchEvent(new win.Event("input", { bubbles: true }));
    flushSync();
    t.querySelector("button[type=submit]").click();
    await settle();
    assert.deepEqual(seen, ["R-42"]);
  });
});

test("a failed loader renders COULD NOT CHECK, never a verdict", async () => {
  await withMount(VP, { loadProof: async () => { throw new Error("gateway down"); } }, async (t) => {
    const inp = t.querySelector("input");
    inp.value = "R-9";
    inp.dispatchEvent(new win.Event("input", { bubbles: true }));
    flushSync();
    t.querySelector("button[type=submit]").click();
    await settle();
    const status = t.querySelector(".status").textContent;
    assert.match(status, /Could not check/i);
    assert.match(status, /Nothing has been decided/i);
    assert.equal(t.querySelectorAll(".step").length, 0, "no chain step may be asserted");
  });
});

test("an absent receipt never renders a confirmed anchor", async () => {
  await withMount(VP, { loadProof: async () => ({ hasReceipt: false, signatureOk: null, fingerprint: null, receiptDigestHex: null, pathHex: null, root: null, blockHeight: null }) }, async (t) => {
    const inp = t.querySelector("input");
    inp.value = "R-none";
    inp.dispatchEvent(new win.Event("input", { bubbles: true }));
    flushSync();
    t.querySelector("button[type=submit]").click();
    await settle();
    assert.doesNotMatch(t.querySelector(".status").textContent, /Locked into Bitcoin/i);
  });
});

test("the staleness clock actually ticks", async (t) => {
  t.mock.timers.enable({ apis: ["setInterval"] });
  try {
    await withMount(FS, { label: "ORDERS" }, (el) => {
      assert.match(el.textContent, /00:00/);
      t.mock.timers.tick(61_000); flushSync();
      assert.match(el.textContent, /01:01/);
    });
  } finally { t.mock.timers.reset(); }
});

test("staleness escalates to deep at two minutes, not before", async (t) => {
  t.mock.timers.enable({ apis: ["setInterval"] });
  try {
    await withMount(FS, { label: "ORDERS" }, (el) => {
      t.mock.timers.tick(119_000); flushSync();
      assert.ok(!el.querySelector(".fs").classList.contains("fs-deep"), "must not escalate early");
      t.mock.timers.tick(1_000); flushSync();
      assert.ok(el.querySelector(".fs").classList.contains("fs-deep"), "must escalate at 120s");
    });
  } finally { t.mock.timers.reset(); }
});

test("the retry cooldown counts down and unlocks at zero", async (t) => {
  t.mock.timers.enable({ apis: ["setInterval", "setTimeout"] });
  let calls = 0;
  try {
    await withMount(AR, { label: "X", message: "m", dismiss: () => {}, retry: () => { calls++; }, retryAfterS: 3 }, (el) => {
      const b = () => el.querySelector(".ar-retry");
      assert.ok(b().disabled);
      assert.match(b().textContent, /3s/);
      t.mock.timers.tick(2_000); flushSync();
      assert.ok(b().disabled, "still cooling down at 1s remaining");
      assert.match(b().textContent, /1s/);
      t.mock.timers.tick(1_000); flushSync();
      assert.ok(!b().disabled, "must unlock when the cooldown expires");
      b().click(); flushSync();
      assert.equal(calls, 1);
    });
  } finally { t.mock.timers.reset(); }
});

const MP = "routes/MarketplaceAdmin.svelte";
const json = (status, body, headers = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", ...headers } });

async function withGateway(responder, fn) {
  const original = globalThis.fetch;
  const calls = [];
  Object.defineProperty(globalThis, "fetch", {
    configurable: true, writable: true,
    value: async (url, init) => { calls.push(String(url)); return responder(String(url), init, calls.length); },
  });
  try { await fn(calls); } finally {
    Object.defineProperty(globalThis, "fetch", { configurable: true, writable: true, value: original });
  }
}
const fill = (el, i, v) => {
  const inp = el.querySelectorAll(".mk-input")[i];
  inp.value = v;
  inp.dispatchEvent(new win.Event("input", { bubbles: true }));
  flushSync();
};
const submit = (el) => {
  el.querySelector(".mk-panel").dispatchEvent(new win.Event("submit", { bubbles: true, cancelable: true }));
};

test("a 409 keeps every typed field instead of clearing the form", async () => {
  await withGateway(() => json(409, { detail: "slug taken" }), async () => {
    await withMount(MP, {}, async (el) => {
      fill(el, 0, "acme-market"); fill(el, 1, "Acme Market");
      submit(el); await settle();
      const inputs = el.querySelectorAll(".mk-input");
      assert.equal(inputs[0].value, "acme-market", "slug must survive");
      assert.equal(inputs[1].value, "Acme Market", "name must survive");
      assert.match(el.textContent, /your other fields are kept/i);
    });
  });
});

test("a 503 refuses visibly and RETRY re-issues the registration", async () => {
  await withGateway(() => json(503, { detail: "signer unavailable" }, { "Retry-After": "7" }), async (calls) => {
    await withMount(MP, {}, async (el) => {
      fill(el, 0, "acme-market"); fill(el, 1, "Acme Market");
      submit(el); await settle();
      const strip = el.querySelector(".mk-retry");
      assert.ok(strip, "503 must surface a refusal strip");
      assert.match(strip.textContent, /NOT COMMITTED/i);
      const before = calls.length;
      el.querySelector(".mk-retry-btn").click(); await settle();
      assert.ok(calls.length > before, "RETRY must actually re-issue the write");
    });
  });
});

test("a successful registration reveals the seed exactly once", async () => {
  const seed = "a".repeat(64);
  await withGateway(() => json(200, {
    realm_id: "realm_1",
    signer: { key_id: "key_1", public_key_hex: "b".repeat(5184), algorithm: "ML-DSA-87" },
    delegation: { body: {}, signature_hex: "c".repeat(9254) },
    seed_hex: seed, created_at: "2026-11-28T00:00:00Z",
  }), async () => {
    await withMount(MP, {}, async (el) => {
      fill(el, 0, "acme-market"); fill(el, 1, "Acme Market");
      submit(el); await settle();
      assert.ok(el.textContent.includes(seed), "the seed must be shown to the operator");
    });
  });
});

test("the seed cannot be escaped before it is acknowledged", async () => {
  const seed = "d".repeat(64);
  await withGateway(() => json(200, {
    realm_id: "realm_2",
    signer: { key_id: "key_2", public_key_hex: "b".repeat(5184), algorithm: "ML-DSA-87" },
    delegation: { body: {}, signature_hex: "c".repeat(9254) },
    seed_hex: seed, created_at: "2026-11-28T00:00:00Z",
  }), async () => {
    await withMount(MP, {}, async (el) => {
      fill(el, 0, "acme-market"); fill(el, 1, "Acme Market");
      submit(el); await settle();
      win.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      flushSync();
      assert.ok(el.textContent.includes(seed), "Escape must not discard the only copy of the seed");
    });
  });
});

const PC = "routes/ProofCheck.svelte";

test("ProofCheck mounts the real verification form", async () => {
  await withGateway(() => json(404, { detail: "no proof" }), async () => {
    await withMount(PC, {}, async (el) => {
      assert.ok(el.querySelector("input"), "receipt input must render");
      assert.ok(el.querySelector("button[type=submit]"), "check button must render");
      assert.match(el.textContent, /SOURCE/);
    });
  });
});

test("ProofCheck: a failed gateway renders could-not-check, never an absent receipt", async () => {
  await withGateway(() => json(500, { detail: "proof service down" }), async () => {
    await withMount(PC, {}, async (el) => {
      const inp = el.querySelector("input");
      inp.value = "R-1";
      inp.dispatchEvent(new win.Event("input", { bubbles: true }));
      flushSync();
      el.querySelector("button[type=submit]").click();
      await settleUntil(() => !/Checking this receipt/i.test(el.querySelector(".status").textContent));
      const status = el.querySelector(".status").textContent;
      assert.match(status, /Could not check/i, "a failed fetch must not become a verdict");
      assert.match(status, /Nothing has been decided/i);
      assert.equal(el.querySelectorAll(".step").length, 0, "no chain step may be asserted");
    });
  });
});

test("ProofCheck: a missing proof is not reported as a confirmed anchor", async () => {
  await withGateway(() => json(404, { detail: "no proof for this receipt" }), async () => {
    await withMount(PC, {}, async (el) => {
      const inp = el.querySelector("input");
      inp.value = "R-none";
      inp.dispatchEvent(new win.Event("input", { bubbles: true }));
      flushSync();
      el.querySelector("button[type=submit]").click();
      await settle();
      assert.doesNotMatch(el.textContent, /Locked into Bitcoin/i);
    });
  });
});

const TT = "components/ThemeToggle.svelte";
const themeSnap = () => JSON.stringify([
  document.documentElement.getAttribute("data-theme"),
  document.documentElement.className,
  document.body.getAttribute("data-theme"),
  document.body.className,
]);

test("ThemeToggle actually changes the document theme", async () => {
  await withMount(TT, {}, async (el) => {
    const btn = el.querySelector("button");
    assert.ok(btn, "the toggle must render a control");
    const before = themeSnap();
    btn.click(); flushSync();
    assert.notEqual(themeSnap(), before, "clicking must change the theme on the document");
  });
});

test("ThemeToggle cycles three choices and returns to the first", async () => {
  await withMount(TT, {}, async (el) => {
    const btn = el.querySelector("button");
    const start = themeSnap();
    const seen = [start];
    for (let i = 0; i < 3; i++) { btn.click(); flushSync(); seen.push(themeSnap()); }
    assert.equal(new Set(seen.slice(0, 3)).size, 3, "System, Light and Dark must be distinct");
    assert.equal(seen[3], start, "three presses must return to the original choice");
  });
});

const MT = "components/MerkleTutorial.svelte";
const TKEY = "harmos.merkleTutorial.v1";
const seen = (v) => { try { v ? localStorage.setItem(TKEY, "seen") : localStorage.removeItem(TKEY); } catch {} };

test("the tutorial opens on first visit at step one", async () => {
  seen(false);
  await withMount(MT, {}, async (el) => {
    await settle();
    assert.ok(el.querySelector(".mt-panel"), "first visit must show the tutorial");
    assert.match(el.querySelector(".mt-count").textContent, /01 \/ 07/);
  });
});

test("NEXT advances and the last step offers DONE", async () => {
  seen(false);
  await withMount(MT, {}, async (el) => {
    await settle();
    el.querySelector(".mt-next").click(); flushSync();
    assert.match(el.querySelector(".mt-count").textContent, /02 \/ 07/);
    el.querySelectorAll(".mt-dot")[6].click(); flushSync();
    assert.match(el.querySelector(".mt-count").textContent, /07 \/ 07/);
    assert.match(el.querySelector(".mt-next").textContent, /DONE/);
    el.querySelector(".mt-next").click(); flushSync();
    assert.ok(!el.querySelector(".mt-panel"), "DONE must close the tutorial");
  });
});

test("SKIP closes it and remembers the dismissal", async () => {
  seen(false);
  await withMount(MT, {}, async (el) => {
    await settle();
    el.querySelector(".mt-skip").click(); flushSync();
    assert.ok(!el.querySelector(".mt-panel"));
    assert.equal(localStorage.getItem(TKEY), "seen");
  });
});

test("Escape closes the tutorial", async () => {
  seen(false);
  await withMount(MT, {}, async (el) => {
    await settle();
    win.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    flushSync();
    assert.ok(!el.querySelector(".mt-panel"));
  });
});

test("once seen it stays closed, and the ? trigger re-opens it", async () => {
  seen(true);
  await withMount(MT, {}, async (el) => {
    await settle();
    assert.ok(!el.querySelector(".mt-panel"), "must not auto-open once seen");
    el.querySelector(".mt-help").click(); flushSync();
    assert.ok(el.querySelector(".mt-panel"), "the ? trigger must re-open it");
    assert.match(el.querySelector(".mt-count").textContent, /01 \/ 07/, "re-opening starts at step one");
  });
});

test("progress dots jump directly to a step", async () => {
  seen(false);
  await withMount(MT, {}, async (el) => {
    await settle();
    el.querySelectorAll(".mt-dot")[4].click(); flushSync();
    assert.match(el.querySelector(".mt-count").textContent, /05 \/ 07/);
    assert.match(el.querySelector(".mt-title").textContent, /checkpoint log/i);
  });
});

// ── the two prop-taking Ask components, mounted with a real card ──────────
const REPAIR = {
  offered: true, path: "template",
  issue_line: 'The claim "Second claim." has no bound source.',
  corrected_answer: "A narrower answer that holds.",
  next_step: "Bind a source to the second claim.",
  escalation_note: "", refusal_reason: "", repair_hash: "f".repeat(64),
};
const CARD = {
  query_id: "q-test-1", question: "Does the claim hold?", answer: "The recorded answer.",
  domain: "general", risk: "low", level: "l1", channel: "web",
  verdict: { state: "check", trust: "medium", evidence_strength: "medium", freshness: "current",
    risk: "low", reasons: ["one claim unbound"], explanation: "Partly supported.",
    abstained: false, abstain_reason: "", escalation_note: "", repair_wanted: true },
  claims: [
    { claim_id: "c1", text: "First claim.", claim_type: "fact", support: "supported",
      source_urls: ["https://example.test/a"], risk: "low" },
    { claim_id: "c2", text: "Second claim.", claim_type: "fact", support: "unsupported",
      source_urls: [], risk: "low" },
  ],
  evidence: [
    { evidence_id: "e1", url: "https://example.test/a", title: "Source A", publisher: "Example",
      tier: "t2", authority_score: 0.7, snippet: "a snippet", published_at: null,
      retrieved_at: 1760000000, freshness: "current", stance: "supports" },
  ],
  evidence_available: true, evidence_unavailable_reason: "", repair: REPAIR,
  receipt: { receipt_id: "R-test-1", merkle_root: "a".repeat(64), question_hash: "b".repeat(64),
    answer_hash: "c".repeat(64), evidence_root: "d".repeat(64), prev_hash: "e".repeat(64),
    created_at: 1760000000, is_public: false, visibility: "private" },
  cache: { hit: false, scope: "", age_seconds: 0, age_label: "", expires_in_s: 0 },
  model_legs: ["leg-a"], created_at: 1760000000, latency_ms: 120,
};

test("AnswerCard renders only what the card carries", async () => {
  await withMount("routes/ask/AnswerCard.svelte", { card: CARD }, async (el) => {
    await settle();
    const text = el.textContent;
    assert.match(text, /The recorded answer\./);
    assert.match(text, /First claim\./);
    assert.match(text, /Second claim\./);
    assert.ok(!/\bNaN\b|\bundefined\b|\[object Object\]/.test(text), "no raw placeholders");
  });
});

test("AnswerCard's action rail is present and survives a press", async () => {
  await withMount("routes/ask/AnswerCard.svelte", { card: CARD }, async (el) => {
    await settle();
    const acts = el.querySelectorAll("button.act");
    assert.ok(acts.length >= 4, "evidence, repair, share and copy must all be reachable");
    acts[0].click(); flushSync();
    await settle();
    assert.match(el.textContent, /The recorded answer\./, "the card must survive the press");
  });
});

test("RepairBlock collapsed states the issue and asks to expand", async () => {
  const toggles = [];
  await withMount("routes/ask/RepairBlock.svelte",
    { repair: REPAIR, queryId: "q-test-1", expanded: false, onToggle: () => toggles.push(1) },
    async (el) => {
      await settle();
      assert.match(el.textContent, /no bound source/);
      assert.ok(!/A narrower answer that holds\./.test(el.textContent),
        "collapsed must not show the correction");
      el.querySelector(".repair-head").click(); flushSync();
      assert.equal(toggles.length, 1, "the head must ask the parent to expand");
    });
});

test("RepairBlock expanded shows the correction and its hash", async () => {
  await withMount("routes/ask/RepairBlock.svelte",
    { repair: REPAIR, queryId: "q-test-1", expanded: true, onToggle: () => {} },
    async (el) => {
      await settle();
      assert.match(el.textContent, /A narrower answer that holds\./);
      assert.match(el.textContent, /GUIDANCE TEMPLATE/, "the repair path must be named");
    });
});

test("RepairBlock with nothing offered invents no correction", async () => {
  const empty = { ...REPAIR, offered: false, path: "", corrected_answer: "", issue_line: "", repair_hash: "" };
  await withMount("routes/ask/RepairBlock.svelte",
    { repair: empty, queryId: "q-test-1", expanded: true, onToggle: () => {} },
    async (el) => {
      await settle();
      const text = el.textContent;
      assert.ok(!/A narrower answer that holds\./.test(text), "no correction may appear");
      assert.ok(!/\bNaN\b|\bundefined\b|\[object Object\]/.test(text), "no raw placeholders");
    });
});
test("the tree view hides receipt ids on arrival and reveals them only on request", async () => {
  await withMount("routes/TreesView.svelte", {}, async (el) => {
    await settle();
    const b = el.querySelector(".tr-reveal");
    assert.ok(b, "the reveal control must exist");
    assert.equal(b.getAttribute("aria-pressed"), "false", "ids must be hidden on arrival");
    assert.match(el.textContent, /public tree carries hashes only/);
    b.click(); flushSync(); await settle();
    assert.equal(b.getAttribute("aria-pressed"), "true", "the toggle must report its state");
    assert.match(el.textContent, /enumerate/, "the cost of revealing must be stated");
    b.click(); flushSync(); await settle();
    assert.equal(b.getAttribute("aria-pressed"), "false", "it must hide again");
  });
});

test("the passkey panel degrades honestly and gates its action on a principal", async () => {
  await withMount("components/PasskeySignIn.svelte", {}, async (el) => {
    await settle();
    const block = el.querySelector(".pk-block");
    if (block) {
      assert.match(block.textContent, /WebAuthn|HTTPS|localhost/, "the refusal must name its cause");
      assert.match(block.textContent, /Token sign-in remains available/, "an alternative must be offered");
      assert.ok(!el.querySelector(".pk-go"), "no dead button when the ceremony cannot run");
      return;
    }
    const go = el.querySelector(".pk-go");
    const input = el.querySelector(".pk-input");
    assert.ok(go && input, "the ceremony controls must exist");
    assert.equal(go.disabled, true, "nothing can be signed without a principal");
    input.value = "HRM-01";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    flushSync(); await settle();
    assert.equal(go.disabled, false, "a principal enables the action");
  });
});

test("the news feed shows its mode and refuses to invent items", async () => {
  await withMount("components/NewsFeed.svelte", {}, async (el) => {
    await settle();
    const badge = el.querySelector(".nf-badge");
    assert.ok(badge, "the feed mode must always be visible");
    assert.ok(!/^LIVE$/.test(badge.textContent.trim()), "a sample feed must never claim to be live");
    assert.match(el.textContent, /NO ITEMS|ORACLE/, "the feed renders a real state, not a blank");
    assert.ok(!el.querySelector(".nf-go"), "no correction form without an open item");
  });
});

test("hardware attestation refuses to present a sample as silicon", async () => {
  await withMount("components/HardwareAttestation.svelte", {}, async (el) => {
    await settle();
    assert.match(el.textContent, /ROOT OF TRUST/, "the panel identifies itself");
    const why = el.querySelector(".ha-why");
    if (why) {
      assert.ok(why.textContent.trim().length > 0, "an unavailable attestation says why");
      assert.ok(!el.querySelector(".ha-regs"), "no PCR bank is drawn without live data");
    } else {
      const sim = el.querySelector(".ha-sim");
      if (sim) assert.match(sim.textContent, /No hardware TPM active/, "a software PCR log is named as such");
    }
  });
});

test("consensus states its real fault tolerance rather than implying safety", async () => {
  await withMount("components/ConsensusMesh.svelte", {}, async (el) => {
    await settle();
    assert.match(el.textContent, /CONSENSUS/, "the panel identifies itself");
    const why = el.querySelector(".cm-why");
    if (why) {
      assert.ok(why.textContent.trim().length > 0, "an unavailable consensus says why");
      assert.ok(!el.querySelector(".cm-claim"), "no tolerance claim without live validators");
    } else {
      const claim = el.querySelector(".cm-claim");
      assert.ok(claim, "a live consensus must state its tolerance");
      assert.match(claim.textContent, /tolerates|No validators/, "the claim is arithmetic, not reassurance");
    }
  });
});

test("a seal event card states its meaning and its evidence source", async () => {
  await withMount("components/SealEvent.svelte", {
    event: { event_type: "CREDENTIAL_USED", principal_id: "HRM-01",
             credential_id: "a".repeat(64), source: "ceremony" },
  }, async (el) => {
    await settle();
    assert.match(el.textContent, /CREDENTIAL USED/, "the event type is shown");
    assert.match(el.textContent, /counter advanced/, "its meaning is explained");
    assert.match(el.textContent, /Observed at the ceremony/, "the evidence source is stated");
    assert.match(el.textContent, /HRM-01/, "the principal is identified");
    assert.ok(el.querySelector(".se-id"), "identifiers are copyable");
  });
});

test("the receipt proof panel refuses to claim verification it has not done", async () => {
  await withMount("components/ReceiptProof.svelte", { receiptId: "rcp_test" }, async (el) => {
    await settle();
    assert.match(el.textContent, /INCLUSION PROOF/, "the panel identifies itself");
    assert.ok(!el.querySelector(".rp-pill"), "no verdict before the operator asks for one");
    const run = el.querySelector(".rp-run");
    assert.ok(run, "verification is an explicit action");
    run.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
    await settle(); await settle();
    const pill = el.querySelector(".rp-pill");
    assert.ok(pill, "a verdict appears after running");
    assert.ok(!/VERIFIED HERE/.test(pill.textContent),
      "a dead gateway must never yield VERIFIED HERE");
  });
});

test("the news feed never shows a proof verdict it has not computed", async () => {
  await withMount("components/NewsFeed.svelte", {}, async (el) => {
    await settle();
    assert.ok(!el.querySelector(".nf-vpill"), "no verdict pill before a proof is checked");
    assert.ok(!el.querySelector(".nf-vrun"), "no check action without an open item");
  });
});
