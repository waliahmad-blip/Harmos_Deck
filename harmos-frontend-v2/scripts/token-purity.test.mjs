import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
// 70-20-10 revenue model retired (RevenueSplitRing.svelte removed)
const MIGRATED = ["src/routes/ProofForge.svelte", "src/routes/ask/AskHome.svelte", "src/components/SdkExport.svelte", "src/routes/bazar/Join.svelte", "src/components/MerkleAscent.svelte", "src/routes/AgoraModule.svelte", "src/components/CapabilityConsole.svelte", "src/routes/OperatorProfile.svelte", "src/routes/ask/EvidenceDrawer.svelte", "src/routes/MachinaModule.svelte", "src/routes/SentinelModule.svelte", "src/routes/VerifyHome.svelte", "src/routes/Landing.svelte", "src/routes/ask/AnswerCard.svelte", "src/components/FeedHealth.svelte", "src/routes/VerdictModule.svelte", "src/routes/Waitlist.svelte", "src/routes/ask/VerdictStrip.svelte", "src/components/ActiveOperations.svelte", "src/components/ConsistencyPanel.svelte", "src/components/DeckDock.svelte", "src/components/HarmosAgent.svelte", "src/components/MerkleTutorial.svelte", "src/components/PasskeySignIn.svelte", "src/components/ReceiptStream.svelte", "src/components/SignInGate.svelte", "src/components/SovereignChamber.svelte", "src/components/ThreatRadar.svelte", "src/components/VerifyPanel.svelte", "src/routes/CitadelModule.svelte", "src/routes/Cockpit.svelte", "src/routes/Codex.svelte", "src/routes/ConduitModule.svelte", "src/routes/CustodianModule.svelte", "src/routes/Explorer.svelte", "src/routes/FleetModule.svelte", "src/routes/GenesisModule.svelte", "src/routes/HeraldModule.svelte", "src/routes/OracleModule.svelte", "src/routes/ask/AskWatchtower.svelte", "src/routes/ask/PublicReceipt.svelte", "src/routes/bazar/DelegationBundle.svelte"];
for (const rel of MIGRATED) {
  const s = readFileSync(new URL("../" + rel, import.meta.url), "utf8");
  const a = s.indexOf("<style>"), b = s.indexOf("</style>", a);
  const style = s.slice(a, b);
  test("RATCHET " + rel + ": no bare hex remains", () => {
    const bare = [...style.matchAll(/#([0-9a-fA-F]{6})\b/g)]
      .filter(m => !/var\(\s*--[a-zA-Z0-9-]+\s*,\s*$/.test(style.slice(Math.max(0, m.index - 40), m.index)));
    assert.deepEqual(bare.map(m => m[0]), []);
  });
  test("RATCHET " + rel + ": every scale token defined exactly once", () => {
    for (const m of style.matchAll(/var\((--sc-[a-z0-9-]+)\)/g)) {
      const defs = [...css.matchAll(new RegExp(m[1] + ":", "g"))].length;
      assert.equal(defs, 1, m[1] + " defined " + defs + " times");
    }
  });
}
test("scale values never drift from the originals", () => {
  for (const [hex, name] of [["f3e8ff","--sc-violet-95"],["e9d5ff","--sc-violet-92"],["86efac","--sc-mint-73"],["9aa7b8","--sc-slate-66"]])
    assert.ok(css.includes(name + ": #" + hex), name + " drifted");
});

test("RATCHET: no bare hex anywhere in src — every colour is a token", () => {
  const root = fileURLToPath(new URL("../src", import.meta.url));
  function walk(d) {
    return readdirSync(d, { withFileTypes: true }).flatMap(e =>
      e.isDirectory() ? walk(join(d, e.name)) : (e.name.endsWith(".svelte") ? [join(d, e.name)] : []));
  }
  const offenders = [];
  for (const f of walk(root)) {
    const s = readFileSync(f, "utf8");
    const a = s.indexOf("<style>"), b = s.indexOf("</style>", a);
    if (a < 0 || b < 0) continue;
    const st = s.slice(a, b);
    for (const m of st.matchAll(/#([0-9a-fA-F]{6})\b/g))
      if (!/var\(\s*--[a-zA-Z0-9-]+\s*,\s*$/.test(st.slice(Math.max(0, m.index - 40), m.index)))
        offenders.push(f.slice(root.length + 1) + " " + m[0]);
  }
  assert.deepEqual(offenders, [], "bare hex crept back into a style block");
});

test("the scale is substantial and every token is defined exactly once", () => {
  const names = [...css.matchAll(/(--sc-[a-z0-9-]+):/g)].map(m => m[1]);
  assert.ok(names.length > 50, "scale collapsed");
  assert.equal(new Set(names).size, names.length, "duplicate token definition");
});
