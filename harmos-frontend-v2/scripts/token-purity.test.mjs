import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
const css = readFileSync(new URL("../src/app.css", import.meta.url), "utf8");
// 70-20-10 revenue model retired (RevenueSplitRing.svelte removed)
const MIGRATED = ["src/App.svelte","src/components/ActionRefusal.svelte","src/components/BackendSyncBanner.svelte","src/components/ClearanceGate.svelte","src/components/ConfirmDialog.svelte","src/components/CopyChip.svelte","src/components/DidKey.svelte","src/components/EvidenceBadge.svelte","src/components/FeedHealth.svelte","src/components/FeedStale.svelte","src/components/IdentityEventLedger.svelte","src/components/KunSpecPanel.svelte","src/components/ListEmpty.svelte","src/components/LocalFallback.svelte","src/components/MerkleAscent.svelte","src/components/PasskeySignIn.svelte","src/components/ProfileScreen.svelte","src/components/ProfileSparkline.svelte","src/components/ProvChip.svelte","src/components/QuantumAchievementHero.svelte","src/components/ReferenceChip.svelte","src/components/RevocationGate.svelte","src/components/SignInGate.svelte","src/components/ThemeToggle.svelte","src/components/TopBar.svelte","src/routes/Bastion.svelte","src/routes/Intercept.svelte","src/routes/Mandate.svelte","src/routes/Notary.svelte","src/routes/Witness.svelte","src/routes/ask/AnswerCard.svelte","src/routes/ask/EvidenceDrawer.svelte","src/routes/ask/RepairBlock.svelte","src/routes/ask/VerdictStrip.svelte"];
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
