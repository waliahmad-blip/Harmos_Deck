import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, relative } from "node:path";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
const read = (p) => readFileSync(p, "utf8");

function walk(dir, out = []) {
  for (const e of readdirSync(dir)) {
    const p = join(dir, e);
    if (statSync(p).isDirectory()) walk(p, out);
    else if (p.endsWith(".svelte")) out.push(p);
  }
  return out;
}
const SVELTES = walk(SRC);
const DECK = ["AgoraModule", "CustodianModule", "HeraldModule", "VerdictModule"].map((n) => join(SRC, "routes", n + ".svelte"));
const AUTHORED = ["ActionRefusal", "FeedStale", "ListEmpty", "LocalFallback"].map((n) => join(SRC, "components", n + ".svelte"));
const MARKET = join(SRC, "routes", "MarketplaceAdmin.svelte");

test("no failed write fabricates a success-shaped record", () => {
  const banned = [
    'ruling: "SPLIT", confidence: 0.5',
    '"SET-SIM"',
    "APPEAL FILED (SIM)",
    "APPEAL RULED (SIM)",
    "BATCH RULED ${open.length} (SIM)",
  ];
  for (const f of [...DECK, join(SRC, "routes", "bazar", "DealRoom.svelte")]) {
    const t = read(f);
    for (const b of banned) assert.ok(!t.includes(b), `${relative(ROOT, f)} still fabricates: ${b}`);
  }
});

test("latency feed never invents telemetry", () => {
  const t = read(join(SRC, "routes", "HeraldModule.svelte"));
  assert.ok(!t.includes("p50: 3.1"), "fabricated latency sample returned");
  assert.ok(t.includes("latencyDown"), "latency refusal is not flagged");
});

test("no stale-response guard discards an empty success", () => {
  for (const f of DECK) assert.ok(!read(f).includes("if (rows.length)"), `${relative(ROOT, f)} retains a stale-response guard`);
});

test("every SIM downgrade is guarded by real data absence", () => {
  for (const f of DECK) {
    const t = read(f);
    assert.equal((t.match(/catch \{ \w+Src = "SIM"/g) || []).length, 0, `${relative(ROOT, f)} downgrades provenance unguarded`);
  }
});

test("staleness is tracked and rendered in every deck module", () => {
  for (const f of DECK) {
    const t = read(f);
    for (const need of ["staleFeeds", "staleList", "<FeedStale"]) {
      assert.ok(t.includes(need), `${relative(ROOT, f)} missing ${need}`);
    }
  }
});

test("shared refusal components exist", () => {
  for (const f of [...AUTHORED, MARKET]) assert.ok(existsSync(f), `missing ${relative(ROOT, f)}`);
});

test("every component usage has a matching import", () => {
  const names = ["ActionRefusal", "FeedStale", "ListEmpty", "LocalFallback"];
  for (const f of SVELTES) {
    const t = read(f);
    for (const n of names) {
      if (t.includes("<" + n)) assert.ok(new RegExp(`import\\s+${n}\\s+from`).test(t), `${relative(ROOT, f)} uses ${n} without importing it`);
    }
  }
});

test("no Svelte block is opened inside an element tag", () => {
  for (const f of SVELTES) {
    const t = read(f);
    const s = t.indexOf("</script>");
    if (s < 0) continue;
    let markup = t.slice(s + 9);
    const st = markup.indexOf("<style>");
    if (st >= 0) markup = markup.slice(0, st);
    let inTag = false, quote = null, depth = 0;
    for (let i = 0; i < markup.length; i++) {
      const c = markup[i];
      if (quote) { if (c === "\\") { i++; continue; } if (c === quote) quote = null; continue; }
      if (c === '"' || c === "'" || c === "`") { quote = c; continue; }
      if (!inTag && markup.startsWith("<!--", i)) { const e = markup.indexOf("-->", i); i = e < 0 ? markup.length : e + 2; continue; }
      if (c === "{") { if (inTag && depth === 0 && markup[i + 1] === "#") assert.fail(`${relative(ROOT, f)} opens a block inside a tag at ${i}`); depth++; continue; }
      if (c === "}") { depth = Math.max(0, depth - 1); continue; }
      if (!inTag && c === "<" && depth === 0) { inTag = true; continue; }
      if (inTag && c === ">" && depth === 0) { inTag = false; }
    }
  }
});

test("no prop binding collides with the $state rune", () => {
  for (const f of SVELTES) {
    const t = read(f);
    if (!t.includes("$state(")) continue;
    const m = t.match(/let\s*\{([\s\S]*?)\}\s*=\s*\$props\(\)/);
    if (!m) continue;
    assert.ok(!/[{,]\s*state\s*[,}=]/.test(m[1]), `${relative(ROOT, f)} binds a prop named state alongside $state`);
  }
});

test("every authored interval is cleared on destroy", () => {
  for (const f of [...AUTHORED, MARKET]) {
    const t = read(f);
    if (t.includes("setInterval")) assert.ok(t.includes("clearInterval") && t.includes("onDestroy"), `${relative(ROOT, f)} leaks an interval`);
  }
});

test("authored components guard reduced motion", () => {
  for (const f of [...AUTHORED, MARKET]) {
    const t = read(f);
    if (t.includes("@keyframes")) assert.ok(t.includes("prefers-reduced-motion"), `${relative(ROOT, f)} animates without a reduced-motion guard`);
  }
});

test("marketplace route and lazy loader are wired", () => {
  const t = read(join(SRC, "App.svelte"));
  assert.ok(t.includes('case "/marketplace": return "marketplace";'), "marketplace path case missing");
  assert.ok(t.includes('marketplace: () => import("./routes/MarketplaceAdmin.svelte")'), "marketplace loader missing");
});

test("every recorded refusal rethrows instead of swallowing", () => {
  for (const f of SVELTES) {
    const t = read(f);
    const opened = (t.match(/\.catch\(\(e\) => \{ refusal =/g) || []).length;
    const closed = (t.match(/\.catch\(\(e\) => \{ refusal = \{[^}]*\}; throw e; \}\)/g) || []).length;
    assert.equal(opened, closed, `${relative(ROOT, f)} records a refusal without rethrowing`);
  }
});

test("client-side dry-run fallback is labeled", () => {
  const t = read(join(SRC, "routes", "VerdictModule.svelte"));
  assert.ok(t.includes("simLocal"), "dry-run fallback is unflagged");
  assert.ok(t.includes("<LocalFallback"), "dry-run fallback is unlabeled");
});

test("frontend commits are scoped so foreign staged work cannot be swept in", () => {
  const helper = join(ROOT, "scripts", "scoped-commit.sh");
  assert.ok(existsSync(helper), "scoped-commit.sh missing");
  const t = read(helper);
  assert.ok(t.includes("--only"), "helper must commit with --only");
  assert.ok(t.includes("harmos-frontend-v2"), "helper must restrict to frontend paths");
});

test("every lazy route import resolves to a real file", () => {
  const app = read(join(SRC, "App.svelte"));
  const loaders = [...app.matchAll(/(\w+):\s*\(\)\s*=>\s*import\("([^"]+)"\)/g)];
  assert.ok(loaders.length > 10, "route loader map not found");
  for (const [, key, spec] of loaders) {
    const abs = join(SRC, spec.replace(/^\.\//, ""));
    assert.ok(existsSync(abs), `route "${key}" imports missing file ${spec}`);
  }
});

test("every path case targets a declared route key", () => {
  const app = read(join(SRC, "App.svelte"));
  const keys = new Set([...app.matchAll(/(\w+):\s*\(\)\s*=>\s*import\(/g)].map((m) => m[1]));
  const cases = [...app.matchAll(/case\s+"\/[^"]*":\s*return\s+"(\w+)";/g)].map((m) => m[1]);
  assert.ok(cases.length > 10, "path switch not found");
  for (const target of cases) assert.ok(keys.has(target), `path returns "${target}" with no loader entry`);
});

test("dispute prefix defaults to a mounted router", () => {
  const api = read(join(SRC, "lib", "api.ts"));
  const m = api.match(/DISPUTE_API_PREFIX[\s\S]{0,160}?\?\?\s*"(\/v\d)"/);
  assert.ok(m, "DISPUTE_API_PREFIX default not found");
  assert.ok(["/v1", "/v2"].includes(m[1]), `prefix ${m[1]} is not a mounted router`);
  for (const env of [".env", ".env.local", ".env.production"]) {
    const p = join(ROOT, env);
    if (!existsSync(p)) continue;
    const line = read(p).split("\n").find((l) => l.trim().startsWith("VITE_DISPUTE_API_PREFIX="));
    if (!line) continue;
    const val = line.split("=")[1].trim().replace(/["']/g, "");
    assert.ok(["/v1", "/v2"].includes(val), `${env} sets unmounted prefix ${val}`);
  }
});

test("an unavailable proof is never reported as an absent receipt", () => {
  const t = read(join(SRC, "routes", "ProofCheck.svelte"));
  assert.ok(!t.includes("hasReceipt: false"), "ProofCheck asserts absence from a failed fetch");
  assert.ok(/if \(!p[^)]*\)[\s\S]{0,300}throw new Error/.test(t), "unavailable proof must throw, not return a verdict");
});

test("VerifyPanel owns the refusal for an injected proof loader", () => {
  const t = read(join(SRC, "components", "VerifyPanel.svelte"));
  assert.ok(/await\s+loadProof\s*\(/.test(t), "VerifyPanel no longer calls the injected loader");
  assert.ok(/catch[\s\S]{0,220}unreachable/.test(t), "a failed loader must render unreachable, not a verdict");
});

test("no module footer asserts a sealing status the deployment does not have", () => {
  const banned = ["ML-DSA-87 SEALED RECEIPTS", "SEALED BY CHRONICLE", "quorum-sealed",
    "tier-sealed", "EPISTEMICALLY SEALED", "ML-KEM SEALED"];
  for (const f of SVELTES) {
    const t = read(f);
    for (const b of banned) assert.ok(!t.includes(b), `${relative(ROOT, f)} asserts "${b}"`);
  }
});

test("a positive glyph is never unconditional beside a conditional result class", () => {
  for (const f of SVELTES) {
    const t = read(f);
    const bad = t.match(/class:ok=\{[^}]+\}>✓/g);
    assert.ok(!bad, `${relative(ROOT, f)} renders ✓ regardless of the result: ${bad}`);
  }
});

test("every API prefix the client uses is proxied to the gateway", () => {
  const cfg = read(join(ROOT, "vite.config.ts"));
  const proxied = new Set([...cfg.matchAll(/^\s*"(\/[^"]*)":\s*\{\s*target:/gm)].map((m) => m[1]));
  assert.ok(proxied.has("/v1"), "/v1 must be proxied");
  assert.ok(proxied.has("/healthz"), "/healthz must be proxied");
  const api = read(join(SRC, "lib", "api.ts"));
  const m = api.match(/DISPUTE_API_PREFIX[\s\S]{0,160}?\?\?\s*"(\/v\d)"/);
  assert.ok(m, "dispute prefix default not found");
  assert.ok(proxied.has(m[1]), `client uses ${m[1]} but vite does not proxy it`);
});

test("ProofCheck refuses sample-substituted proof data", () => {
  const t = read(join(SRC, "routes", "ProofCheck.svelte"));
  assert.ok(/prov\.source !== "live"/.test(t), "a non-live proof must never reach the chain");
});

test("the WebGL renderer is created inside a guarded block", () => {
  const t = read(join(SRC, "components", "MerkleAscent.svelte"));
  assert.ok(
    /try\s*\{\s*renderer = new THREE\.WebGLRenderer/.test(t),
    "WebGL context creation must be guarded so a device without it degrades instead of crashing the page",
  );
});

test("live surfaces poll and stop when hidden", () => {
  for (const rel of ["routes/TreesView.svelte", "routes/bazar/DealRoom.svelte"]) {
    const t = read(join(SRC, rel));
    assert.ok(/setInterval\(/.test(t), `${rel} must poll: its data is not static`);
    assert.ok(/clearInterval\(/.test(t), `${rel} must clear its interval`);
    assert.ok(/onDestroy\(/.test(t), `${rel} must clean up on destroy`);
    assert.ok(/document\.hidden/.test(t), `${rel} must not poll while hidden`);
    assert.ok(/visibilitychange/.test(t), `${rel} must re-read when the tab returns`);
  }
});

test("the Merkle tutorial is complete and self-contained", () => {
  const t = read(join(SRC, "components", "MerkleTutorial.svelte"));
  assert.equal((t.match(/\{ tag: "/g) || []).length, 7, "seven steps");
  assert.ok(!/<img|url\(\s*http/i.test(t), "no external assets");
  assert.ok(/prefers-reduced-motion/.test(t), "must honour reduced motion");
  assert.ok(/role="dialog"/.test(t) && /aria-modal="true"/.test(t), "must be a labelled modal");
  assert.ok(/localStorage/.test(t), "must remember the dismissal");
  assert.ok(/Bitcoin-anchored/.test(t), "anchors are Bitcoin-anchored, never sealed");
});

test("anchors are labelled as Bitcoin evidence, never a seal", () => {
  const t = read(join(SRC, "lib", "trees.ts"));
  const m = t.match(/export function anchorLabel[\s\S]{0,400}?\n}/);
  assert.ok(m, "anchorLabel must exist");
  assert.ok(/Bitcoin-anchored/.test(m[0]), "must name Bitcoin");
  assert.ok(!/sealed/i.test(m[0]), "an anchor is never a seal");
  assert.ok(/block_height/.test(m[0]), "confirmation requires a block height");
  const v = read(join(SRC, "routes", "TreesView.svelte"));
  assert.ok(/anchorLabel\(p\.anchor\)/.test(v), "TreesView must use the contract label");
});

test("a consistency proof is never substituted with sample data", () => {
  const t = read(join(SRC, "lib", "trees.ts"));
  const m = t.match(/export async function loadConsistency[\s\S]{0,700}?\n}/);
  assert.ok(m, "loadConsistency must exist");
  assert.ok(!/SAMPLE/.test(m[0]), "a consistency proof cannot be fabricated");
  assert.ok(/unavailable/.test(m[0]), "failure must be unavailable");
});

test("consistency query params match the names the API requires", () => {
  const t = read(join(SRC, "lib", "trees.ts"));
  assert.ok(/consistency\?from_size=\$\{from\}&to_size=\$\{to\}/.test(t),
    "the API rejects from/to with 422; it requires from_size/to_size");
  const p = read(join(SRC, "components", "ConsistencyPanel.svelte"));
  assert.ok(/from_size=/.test(p), "the panel must use the same param names");
});

test("only routes the API actually serves are called", () => {
  const t = read(join(SRC, "lib", "trees.ts"));
  assert.ok(!/\/v1\/conclave\/receipts/.test(t),
    "OpenAPI publishes /v1/receipts/{id}/merkle-proof; the conclave-prefixed path is not served");
});

test("v2 is gone: no proxy entry and no hardcoded client path", () => {
  const cfg = read(join(ROOT, "vite.config.ts"));
  assert.ok(!cfg.includes('"/v2"'), "backend deleted v2_router (fbc1a49); the proxy must not keep it alive");
  for (const f of walk(SRC)) {
    if (!/\.(svelte|ts)$/.test(f) || /api-contract/.test(f)) continue;
    const src = read(f);
    assert.ok(!src.includes('"/v2/') && !src.includes("`/v2/"), `${f} still hardcodes a /v2 path`);
  }
});

test("the proof verdict is the browser's own, and unreachable is not tampered", () => {
  const t = read(join(SRC, "routes", "TreesView.svelte"));
  assert.ok(/label: "VERIFIED"/.test(t) && /label: "TAMPERED"/.test(t), "the verdict must be stated plainly");
  assert.ok(/label: "COULD NOT CHECK"/.test(t), "an unreachable proof is not evidence of tampering");
  assert.ok(/proof\.source !== "live"/.test(t), "a non-live proof must never yield a verdict");
  assert.ok(/walks\.day\.ok && walks\.checkpoint\.ok/.test(t), "VERIFIED requires both local walks");
});

test("a leaf click verifies the leaf hash, and never claims inclusion", () => {
  const t = read(join(SRC, "routes", "TreesView.svelte"));
  assert.ok(/async function checkLeaf/.test(t), "leaves must be verifiable by click");
  assert.ok(/await leafHash\(l\.digest\)/.test(t), "the hash must be recomputed locally");
  assert.ok(/LEAF HASH VERIFIED/.test(t) && /LEAF HASH MISMATCH/.test(t), "the result must be stated");
  assert.ok(!/leafCheck[\s\S]{0,200}inclusion proof/i.test(t), "a leaf hash check is not an inclusion proof");
});

test("component listeners are removable: no inline arrow handlers in components", () => {
  for (const f of walk(SRC)) {
    if (!/\.svelte$/.test(f)) continue;
    const src = read(f);
    const inline = src.match(/addEventListener\([^,]+,\s*\(/g) || [];
    assert.equal(inline.length, 0,
      `${f} attaches an inline arrow listener, which can never be removed`);
  }
});

test("no listener removal passes a fresh arrow, which matches nothing", () => {
  for (const f of walk(SRC)) {
    if (!/\.(svelte|ts)$/.test(f)) continue;
    const src = read(f);
    const bad = src.match(/removeEventListener\([^,]+,\s*\(/g) || [];
    assert.equal(bad.length, 0, `${f} removes a listener with a new arrow — the removal is a no-op`);
  }
});

test("the chamber's arc, clock and anchor claim are all evidence-bound", () => {
  const t = read(join(SRC, "components", "SovereignChamber.svelte"));
  assert.ok(!/550 \+ i \* 420/.test(t), "the arc must not light on a fixed timer");
  assert.ok(/WARD_TRACE_KEY/.test(t), "each ward must map to a trace key");
  assert.ok(/traceKeys/.test(t), "wards light only from the served trace");
  assert.ok(!/edictTime = new Date\(\)\.toISOString\(\)/.test(t),
    "the seal card must not stamp the browser's clock");
  assert.ok(/receipt\.sealed_at \?\? receipt\.created_at/.test(t), "issuer timestamp required");
  assert.ok(!/anchored to Merkle ledger/.test(t), "commitment is not Bitcoin anchoring");
  assert.ok(/Bitcoin anchor pending/.test(t), "pending anchoring must be stated");
});

test("every component honours reduced motion and shows keyboard focus", () => {
  for (const f of walk(SRC)) {
    if (!/\.svelte$/.test(f)) continue;
    const src = read(f);
    if (!/<style/.test(src)) continue;
    if (/animation|transition|@keyframes/.test(src)) {
      assert.ok(/prefers-reduced-motion/.test(src), `${f} animates without honouring reduced motion`);
    }
    if (/<button/.test(src)) {
      assert.ok(/:focus-visible/.test(src), `${f} has buttons with no visible keyboard focus`);
    }
  }
});

test("global polish: hashes wrap, scroll rails are themed, receipts print", () => {
  const css = read(join(SRC, "app.css"));
  assert.ok(/scrollbar-color/.test(css), "scroll rails must be drawn from the palette");
  assert.ok(/overflow-wrap: anywhere/.test(css), "a 128-hex digest must never clip its container");
  assert.ok(/text-wrap: balance/.test(css), "headings break on sense");
  assert.ok(/@media print/.test(css), "a receipt must survive paper");
  assert.ok(/prefers-reduced-transparency/.test(css), "glass must be optional");
});

test("receipt ids stay opt-in: never the default, never persisted", () => {
  const lib = read(join(SRC, "lib", "trees.ts"));
  assert.ok(/includeReceiptIds = false/.test(lib), "the client must default to the id-free public tree");
  assert.ok(/if \(includeReceiptIds\) params\.set\("include_receipt_ids", "true"\)/.test(lib),
    "ids may only be requested on an explicit opt-in");
  const view = read(join(SRC, "routes", "TreesView.svelte"));
  assert.ok(/let revealIds = \$state\(false\)/.test(view), "every visit must start with ids hidden");
  assert.ok(!/(localStorage|sessionStorage)[^\n]*revealIds/.test(view), "the opt-in must never be persisted");
  assert.ok(!/revealIds[^\n]*(localStorage|sessionStorage)/.test(view), "the opt-in must never be persisted");
  assert.ok(/proveLeaf/.test(view), "a revealed leaf must be able to walk its inclusion proof");
});

test("the passkey ceremony converts representations correctly and never fakes a session", () => {
  const lib = read(join(SRC, "lib", "passkey.ts"));
  assert.ok(/credential_id: bytesToHex\(cred\.rawId\)/.test(lib),
    "the backend looks credentials up by hex; base64url would fail opaquely");
  assert.ok(/decodeRequestOptions/.test(lib) && /encodeAssertion/.test(lib), "both wire directions must be converted");
  assert.ok(/originIsUsable/.test(lib), "an insecure origin must be named before the prompt fails");
  assert.ok(/NotAllowedError/.test(lib) && /cancelled/.test(lib), "a dismissed prompt is not a silent failure");
  assert.ok(/no live credential/i.test(lib), "the server's own refusal must be surfaced");
  assert.ok(!/localStorage|sessionStorage/.test(lib), "a failed ceremony must leave no session behind");
  const ui = read(join(SRC, "components", "PasskeySignIn.svelte"));
  assert.ok(/Nothing is signed until you do/.test(ui), "the waiting state must say what it waits for");
  assert.ok(/Classical, not post-quantum/.test(ui), "the passkey must not be sold as a PQC primitive");
});

test("the news feed states its mode and renders corrections as hash transitions", () => {
  const lib = read(join(SRC, "lib", "newsFormat.ts"));
  assert.ok(/if \(m === "live"\)/.test(lib), "only a live feed may be called live");
  assert.ok(/return \{ label: \(m \|\| "unknown"\)\.toUpperCase\(\), tier: "warn" \}/.test(lib),
    "an unrecognised mode must never be presented as live");
  const apiLib = read(join(SRC, "lib", "news.ts"));
  assert.ok(/an identical hash is rejected/i.test(apiLib), "the server's identical-hash refusal must reach the operator");
  const ui = read(join(SRC, "components", "NewsFeed.svelte"));
  assert.ok(/Seed items are fixtures, not reported events/.test(ui), "seed data must be named as fixture");
  assert.ok(/Nothing is invented to fill this space/.test(ui), "an empty feed stays empty");
  assert.ok(/original_content_hash/.test(ui) && /new_content_hash/.test(ui),
    "a correction is shown as a hash transition, not a silent edit");
  assert.ok(/CORRECTED/.test(ui), "a corrected item is flagged in the list");
});

test("a live region announces records, never DOM refs or sample buffers", () => {
  const banned = ["railEls", "samples", "latencyHist", "blips"];
  for (const dir of ["components", "routes"]) {
    const walk = (d) => {
      for (const e of readdirSync(d, { withFileTypes: true })) {
        const p = join(d, e.name);
        if (e.isDirectory()) { walk(p); continue; }
        if (!p.endsWith(".svelte")) continue;
        const s = read(p);
        const m = s.match(/<p class="a11y-status"[^>]*>([\s\S]*?)<\/p>/);
        if (!m) continue;
        const v = m[1].match(/\{(\w+)\.length\}/);
        assert.ok(!v || !banned.includes(v[1]),
          `${p} announces ${v && v[1]}, which is not a record collection`);
      }
    };
    walk(join(SRC, dir));
  }
});

test("attestation and consensus never overstate what backs them", () => {
  const ha = read(join(SRC, "components", "HardwareAttestation.svelte"));
  assert.ok(/hardware_tpm_active === true/.test(ha), "hardware presence must be read, not assumed");
  assert.ok(/No hardware TPM active/.test(ha), "a software PCR log must be labelled software");
  assert.ok(/nothing in silicon vouches for it/.test(ha), "the consequence must be spelled out");
  const mf = read(join(SRC, "lib", "meshFormat.ts"));
  assert.ok(/Math\.floor\(\(n - 1\) \/ 3\)/.test(mf), "PBFT tolerance is floor((n-1)/3)");
  assert.ok(/tolerates no Byzantine faults/.test(mf), "a lone validator must not be sold as fault tolerant");
  const cm = read(join(SRC, "components", "ConsensusMesh.svelte"));
  assert.ok(/routing table is empty, not hidden/.test(cm), "an empty Kademlia table is stated plainly");
});

test("CREDENTIAL_USED is rendered, sourced honestly, and never browser-stamped", () => {
  const pk = read(join(SRC, "components", "PasskeySignIn.svelte"));
  assert.ok(/event_type: "CREDENTIAL_USED"/.test(pk), "the seal event must actually be rendered");
  assert.ok(/source: "ceremony"/.test(pk), "an event seen at the ceremony is not a ledger read");
  assert.ok(!/occurred_at: Date\.now\(\)/.test(pk), "the browser clock is not the issuer's timestamp");
  assert.ok(/result\.detail\?\.credential_id/.test(pk), "the credential comes from the finish response");
  const se = read(join(SRC, "components", "SealEvent.svelte"));
  assert.ok(/no read endpoint/.test(se), "the missing ledger read must be stated, not hidden");
  assert.ok(/counter advanced/.test(read(join(SRC, "lib", "sealEvents.ts"))),
    "CREDENTIAL_USED must be explained as a counter advance");
});

test("data-source levels are announced, never left visual-only", () => {
  for (const [f, v] of [["components/RailTelemetry.svelte", "level"],
                        ["components/EconomyFlow.svelte", "level"],
                        ["components/DeckWidgets.svelte", "radarLevel"]]) {
    const s = read(join(SRC, f));
    const m = s.match(/<p class="a11y-status"[^>]*>([\s\S]*?)<\/p>/);
    assert.ok(m, `${f} must announce its state`);
    assert.ok(m[1].includes(`{${v}}`), `${f} must announce ${v}, not just colour it`);
  }
});

test("inclusion is recomputed locally or called incomplete, never asserted", () => {
  const v = read(join(SRC, "lib", "proofVerdict.ts"));
  assert.ok(/INCOMPLETE/.test(v) && /cannot be recomputed/.test(v),
    "a proof without its audit path must be called incomplete");
  assert.ok(/VERIFIED HERE/.test(v), "the only success label claims local recomputation");
  const rp = read(join(SRC, "lib", "receiptProof.ts"));
  assert.ok(/walkPath/.test(rp), "the audit path must actually be walked");
  assert.ok(/leafHash/.test(rp), "the leaf hash must be recomputed");
  assert.ok(/conclave\/receipts/.test(rp), "the conclave alias is wired as a fallback");
  const ex = read(join(SRC, "routes", "Explorer.svelte"));
  assert.ok(/<ReceiptProof receiptId=\{selected\.receipt_id\}/.test(ex),
    "the proof must be reachable from the receipt itself");
});

test("the news proof states what it cannot do instead of implying a check", () => {
  const np = read(join(SRC, "lib", "newsProof.ts"));
  assert.ok(/cannot be recomputed in this browser/.test(np),
    "a proof without an audit path must say inclusion is not recomputable");
  assert.ok(/NEWS_LEAF_DOMAIN/.test(np), "the leaf domain must be named, not implied");
  assert.ok(/inclusionPossible/.test(np), "possibility is computed from the served legs");
  const ui = read(join(SRC, "components", "NewsFeed.svelte"));
  assert.ok(/Nothing has been recomputed yet/.test(ui),
    "an un-run proof must not look like a passed one");
  assert.ok(/CHECK PROOF/.test(ui), "recomputation is an explicit action");
  assert.ok(!/Inclusion proof served — \{proofKeys\}/.test(ui),
    "the old field-count line must be gone");
});

test("a dynamic list explains its own emptiness rather than rendering a hole", () => {
  const cases = [
    ["components/RailTelemetry.svelte", "shown", "No telemetry matches"],
    ["components/VerifyPanel.svelte", "chain", "No verification chain yet"],
    ["components/FeedStale.svelte", "feeds", "No feed is being watched"],
    ["components/popups/PopupSection.svelte", "rows", "Nothing to show"],
    ["routes/ask/PublicReceipt.svelte", "checks", "No check has run"],
    ["routes/bazar/RealmDashboard.svelte", "stakes", "No stake is recorded"],
  ];
  for (const [f, coll, copy] of cases) {
    const s = read(join(SRC, f));
    const i = s.search(new RegExp("\\{#each\\s+" + coll.replace(".", "\\.") + "\\b"));
    assert.ok(i >= 0, `${f} must still iterate ${coll}`);
    const tail = s.slice(i, i + 6000);
    assert.ok(tail.includes("{:else}"), `${f}:${coll} needs an else branch`);
    assert.ok(s.includes(copy), `${f} must explain the empty state in words`);
  }
});
