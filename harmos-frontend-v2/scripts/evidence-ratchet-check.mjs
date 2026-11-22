import fs from "node:fs";
import path from "node:path";

const SRC = path.join(process.cwd(), "src");
const LEDGER = path.join(process.cwd(), "scripts", "evidence-ratchet-ledger.json");

const RULES = [
  { id: "falcon", re: /FALCON/g, reason: "Forbidden non-final FALCON/FN-DSA label on a PQ-labelled surface", wave: "A-fake-purge" },
  { id: "simulated", re: /SIMULATED/g, reason: "Banned launch-voice scaffolding word; replace with honest live/offline wording", wave: "B-launch-voice" },
  { id: "anchored_positive", re: /(?:anchored:\s*true|status:\s*["']anchored["']|status === ["']anchored["']|ANCHORED ✓)/g, reason: "Positive anchor claim while anchored=false doctrine holds", wave: "A-fake-purge" },
  { id: "random_hex", re: /Math\.random\(\)\.toString\(16\)/g, reason: "Fabricated hex identifier/hash; must be computed from real input or removed", wave: "A-fake-purge" },
  { id: "hex_generator", re: /function hex\(/g, reason: "Legacy fake hex generator in the fabricated Stamp flow", wave: "A-fake-purge" },
  { id: "fake_hash", re: /fakeHash/g, reason: "Fabricated hash/signature/attestation simulator output; must be real backend crypto or an honest empty state", wave: "A-fake-purge" },
  { id: "evidence_badge_usage", re: /<EvidenceBadge\b/g, reason: "EvidenceBadge usage must be reviewed and contract-bound", wave: "D-evidence-ui" },
  { id: "invented_positive_default", re: /\?\?\s*(?:true|"GREEN"|"OK"|"CLOSED"|"closed"|"online"|"HEALTHY"|"3\/3")/g, reason: "Absent measurement defaulted to a healthy value; must refuse or read NOT REPORTED", wave: "E-fabricated-state" },
  { id: "synthetic_series", re: /Array\.from\(\{[^}]*\}[^)]*Math\.sin/g, reason: "Synthetic waveform posed as a measured series", wave: "E-fabricated-state" },
  { id: "default_pq_label", re: /\?\?\s*["']ML-DSA-87["']/g, reason: "Absent algorithm field defaulted to a PQ label; missing digest_algorithm must refuse", wave: "E-fabricated-state" },
  { id: "attestation_claim", re: /attestation re-verified/g, reason: "Attestation success claimed without a backend record", wave: "E-fabricated-state" },
  { id: "keys_shredded_claim", re: /keys shredded/g, reason: "Key destruction claimed without attestation", wave: "E-fabricated-state" },
  { id: "pulse_live_claim", re: /PULSE LIVE/g, reason: "A pulse proves the sender ran, never that the switch will act", wave: "E-fabricated-state" },
  { id: "invented_privilege_default", re: /\?\?\s*["'](?:FOUNDER|ADMIN|Operator Tier|Executive Administrator|sovereign|LEVEL 5)["']/g, reason: "Absent role/plan defaulted to a privilege tier; the gateway issues tiers, the client never assumes them", wave: "E-fabricated-state" },
];

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full));
    else if (/\.(svelte|ts|js|css)$/.test(entry.name)) out.push(full);
  }
  return out;
}

function collect() {
  const entries = [];
  for (const file of walk(SRC).sort()) {
    const rel = path.relative(process.cwd(), file).split(path.sep).join("/");
    const text = fs.readFileSync(file, "utf8");
    for (const rule of RULES) {
      const matches = text.match(rule.re);
      const count = matches ? matches.length : 0;
      if (count > 0) entries.push({ rule: rule.id, path: rel, count, reason: rule.reason, wave: rule.wave });
    }
  }
  return entries;
}

function totals(entries) {
  const out = {};
  for (const rule of RULES) out[rule.id] = 0;
  for (const entry of entries) out[entry.rule] += entry.count;
  return out;
}

function regen() {
  const entries = collect();
  const ledger = { version: 1, scope: "src", rules: RULES.map(({ id, reason, wave }) => ({ id, reason, wave })), entries, totals: totals(entries) };
  fs.writeFileSync(LEDGER, JSON.stringify(ledger, null, 2) + "\n", "utf8");
  console.log(`Evidence ratchet regenerated: ${entries.length} entries`, totals(entries));
}

function check() {
  if (!fs.existsSync(LEDGER)) {
    console.error("Evidence ratchet ledger missing. Run: npm run ratchet:evidence:regen");
    process.exit(1);
  }
  const ledger = JSON.parse(fs.readFileSync(LEDGER, "utf8"));
  const allowed = new Map(ledger.entries.map((entry) => [`${entry.rule}|${entry.path}`, entry]));
  const actual = collect();
  const actualKeys = new Set(actual.map((entry) => `${entry.rule}|${entry.path}`));
  const errors = [];
  for (const entry of actual) {
    const key = `${entry.rule}|${entry.path}`;
    const prior = allowed.get(key);
    if (!prior) errors.push(`UNREVIEWED ${entry.rule} ${entry.path} count=${entry.count}`);
    else if (entry.count > prior.count) errors.push(`INCREASE ${entry.rule} ${entry.path} ${prior.count} -> ${entry.count}`);
    else if (entry.count < prior.count) errors.push(`TIGHTEN ${entry.rule} ${entry.path} ${prior.count} -> ${entry.count}; run ratchet:evidence:regen in the same commit`);
  }
  for (const [key, prior] of allowed) {
    if (!actualKeys.has(key)) errors.push(`MISSING ${prior.rule} ${prior.path}; run ratchet:evidence:regen in the same commit`);
  }
  if (errors.length) {
    console.error("Evidence ratchet FAILED:\n" + errors.join("\n"));
    process.exit(1);
  }
  console.log(`Evidence ratchet OK: ${actual.length} entries`, totals(actual));
}

if (process.argv.includes("--regen")) regen();
else check();
