import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
const MIGRATED = ["src/routes/ProofForge.svelte", "src/routes/ask/AskHome.svelte", "src/components/SdkExport.svelte", "src/routes/bazar/Join.svelte", "src/components/MerkleAscent.svelte", "src/routes/AgoraModule.svelte", "src/components/CapabilityConsole.svelte", "src/routes/OperatorProfile.svelte", "src/routes/ask/EvidenceDrawer.svelte", "src/routes/MachinaModule.svelte", "src/routes/SentinelModule.svelte", "src/routes/VerifyHome.svelte", "src/routes/Landing.svelte", "src/routes/ask/AnswerCard.svelte", "src/components/FeedHealth.svelte", "src/routes/VerdictModule.svelte", "src/routes/Waitlist.svelte", "src/routes/ask/VerdictStrip.svelte", "src/components/ActiveOperations.svelte", "src/components/ConsistencyPanel.svelte", "src/components/DeckDock.svelte", "src/components/HarmosAgent.svelte", "src/components/MerkleTutorial.svelte", "src/components/PasskeySignIn.svelte", "src/components/ReceiptStream.svelte", "src/components/RevenueSplitRing.svelte", "src/components/SignInGate.svelte", "src/components/SovereignChamber.svelte", "src/components/ThreatRadar.svelte", "src/components/VerifyPanel.svelte", "src/routes/CitadelModule.svelte", "src/routes/Cockpit.svelte", "src/routes/Codex.svelte", "src/routes/ConduitModule.svelte", "src/routes/CustodianModule.svelte", "src/routes/Explorer.svelte", "src/routes/FleetModule.svelte", "src/routes/GenesisModule.svelte", "src/routes/HeraldModule.svelte", "src/routes/OracleModule.svelte", "src/routes/ask/AskWatchtower.svelte", "src/routes/ask/PublicReceipt.svelte", "src/routes/bazar/DelegationBundle.svelte"];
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
