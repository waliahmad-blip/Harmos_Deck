import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const badge = fs.readFileSync("src/components/EvidenceBadge.svelte", "utf8");
const chip = fs.readFileSync("src/components/ReferenceChip.svelte", "utf8");

test("EvidenceBadge requires all four evidence props with no defaults", () => {
  assert.match(badge, /label: EvidenceLabel;\s*recordClass: RecordClass;\s*keyClass: KeyClass;\s*verification: VerificationState;/);
  assert.match(badge, /let \{ label, recordClass, keyClass, verification \}: Props = \$props\(\);/);
  assert.doesNotMatch(badge, /let \{[^}]*=[^}]*\}: Props = \$props\(/);
});

test("EvidenceBadge refuses DEMONSTRATION without DEV", () => {
  assert.match(badge, /recordClass === "DEMONSTRATION" && keyClass !== "DEV"/);
});

test("ReferenceChip is a distinct reference component, never evidence", () => {
  assert.match(chip, /let \{ source, asOf, cadence, status \}: Props = \$props\(\);/);
  assert.doesNotMatch(chip, /EvidenceBadge/);
  assert.doesNotMatch(chip, /MLDSA87/);
  assert.doesNotMatch(chip, /let \{[^}]*=[^}]*\}: Props = \$props\(/);
});
