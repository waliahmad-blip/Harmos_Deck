import { readFileSync, readdirSync, statSync, existsSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join, relative, dirname, resolve } from "node:path";

const ROOT = fileURLToPath(new URL("..", import.meta.url));
const SRC = join(ROOT, "src");
const read = (p) => readFileSync(p, "utf8");
const rel = (p) => relative(ROOT, p);
function walk(dir, ext, out = []) {
  if (!existsSync(dir)) return out;
  for (const e of readdirSync(dir)) {
    const p = join(dir, e);
    if (statSync(p).isDirectory()) walk(p, ext, out);
    else if (ext.some((x) => p.endsWith(x))) out.push(p);
  }
  return out;
}
const SV = walk(SRC, [".svelte"]);
const TS = walk(SRC, [".ts", ".js"]);
const ALL = [...SV, ...TS];

function resolveSpec(from, spec) {
  let base;
  if (spec.startsWith("$lib/")) base = join(SRC, "lib", spec.slice(5));
  else if (spec.startsWith(".")) base = resolve(dirname(from), spec);
  else return null;
  const cands = [base, base + ".svelte", base + ".ts", base + ".js",
    join(base, "index.ts"), join(base, "index.js"), join(base, "index.svelte")];
  for (const c of cands) if (existsSync(c) && statSync(c).isFile()) return c;
  return null;
}
const IMPORTS = [/\bfrom\s*["']([^"']+)["']/g, /\bimport\s*\(\s*["']([^"']+)["']/g, /\bimport\s+["']([^"']+)["']/g];
const reachable = new Set();
const queue = [join(SRC, "App.svelte")];
while (queue.length) {
  const f = queue.pop();
  if (!f || reachable.has(f) || !existsSync(f)) continue;
  reachable.add(f);
  const t = read(f);
  for (const re of IMPORTS) {
    for (const m of t.matchAll(re)) {
      const r = resolveSpec(f, m[1]);
      if (r && !reachable.has(r)) queue.push(r);
    }
  }
}

const findings = [];
const add = (sev, area, file, msg) => findings.push({ sev, area, file: file ? rel(file) : "-", msg });

const DOC_FILES = /glossary\.ts|codex-ref\.ts|Codex\.svelte/;
const FORBIDDEN = [["Ed25519", /\bed25519\b/i], ["RSA", /\bRSA\b/], ["ECDSA", /\becdsa\b/i],
  ["SHA-1", /\bsha-?1\b/i], ["MD5", /\bmd5\b/i], ["BN254", /\bbn254\b/i], ["KZG", /\bkzg\b/i], ["zkml", /\bzkml\b/i]];
const REFUSAL = /ActionRefusal|FeedStale|LocalFallback|actionError|refusal\s*=|ruleErr|sealRetry|staleFeeds|\berr\b|\berror\b|Err\s*=|error\s*=|problem|refus|unreachable|unavailable/i;
const FABRICATE = [["invented SIM record", /"(?:SET-SIM|SIM-)[^"]*"/],
  ["fabricated ruling", /ruling:\s*"SPLIT",\s*confidence:\s*0\.5/], ["hardcoded telemetry", /p50:\s*3\.1/]];

const zkmlLines = [];
for (const f of ALL) {
  const t = read(f);
  const lines = t.split("\n");
  for (const [name, re] of FORBIDDEN) {
    lines.forEach((ln, i) => {
      if (!re.test(ln)) return;
      const trimmed = ln.trim();
      if (trimmed.startsWith("//") || trimmed.startsWith("*") || trimmed.startsWith("<!--")) return;
      const ctx = lines.slice(Math.max(0, i - 3), i + 4).join(" ");
      if (name === "SHA-1" && /totp|hotp|hmac|otp|authenticator/i.test(ctx)) { add("INFO", "doctrine-keep", f, `L${i + 1} SHA-1 in TOTP context`); return; }
      if (name === "SHA-1" && /totp|hotp|hmac|otp/i.test(ln)) return;
      if (DOC_FILES.test(f)) { add("INFO", "doctrine-doc", f, `L${i + 1} names ${name} in reference copy`); return; }
      if (name === "zkml") zkmlLines.push(`${rel(f)}:${i + 1}  ${ln.trim().slice(0, 110)}`);
      add("MED", "doctrine", f, `L${i + 1} references ${name}`);
    });
  }
}
for (const f of SV) {
  const t = read(f);
  const calls =
    (t.match(/(?:gateway|api|askApi|trees|proof|forge)\.\w+\.\w+\s*\(/g) || []).length +
    (t.match(/\bapi\.request\s*[<(]/g) || []).length +
    (t.match(/\b(?:loadProof|loadReceiptProof|fetchTrees|verifyReceipt|verifyMerklePath)\s*\(/g) || []).length;
  if (calls === 0) continue;
  const catches = (t.match(/\bcatch\b/g) || []).length;
  const PROPAGATES = { "ProofCheck.svelte": ["components/VerifyPanel.svelte", "loadProof"] };
  const base = rel(f).split("/").pop();
  const prop = PROPAGATES[base];
  let handledUpstream = false;
  if (prop) {
    const hp = join(SRC, prop[0]);
    if (existsSync(hp)) {
      const ht = read(hp);
      handledUpstream = new RegExp("await\\s+" + prop[1] + "\\s*\\(").test(ht)
        && /catch[\s\S]{0,200}unreachable/.test(ht);
    }
  }
  if (catches === 0 && handledUpstream) add("INFO", "propagates", f, `refusal owned by ${prop[0]} (verified)`);
  else if (catches === 0) add("HIGH", "failure", f, `${calls} calls, zero catch`);
  else if (!REFUSAL.test(t)) add("MED", "failure", f, `${calls} calls, no refusal surface`);
  for (const [name, re] of FABRICATE) if (re.test(t)) add("HIGH", "fabrication", f, name);
  if (/setInterval/.test(t) && !/clearInterval/.test(t)) add("MED", "leak", f, "interval never cleared");
  if (/@keyframes/.test(t) && !/prefers-reduced-motion/.test(t)) add("MED", "motion", f, "no reduced-motion guard");
}
const INTENTIONAL = {
  "ReferenceChip.svelte": "reference-feed primitive; no feed carries as-of/cadence yet, so no host is fabricated",
};
for (const f of SV) {
  if (reachable.has(f)) continue;
  const base = rel(f).split("/").pop();
  if (INTENTIONAL[base]) add("INFO", "primitive", f, INTENTIONAL[base]);
  else add("MED", "unreachable", f, "not reachable from App.svelte import graph");
}
for (const p of walk(SRC, [".backup", ".bak", ".orig"])) add("MED", "hygiene", p, "stray backup file in src");

const order = { HIGH: 0, MED: 1, LOW: 2, INFO: 3 };
findings.sort((a, b) => order[a.sev] - order[b.sev] || a.area.localeCompare(b.area));
const counts = findings.reduce((m, f) => (m[f.sev] = (m[f.sev] || 0) + 1, m), {});
const areas = findings.reduce((m, f) => (m[f.area] = (m[f.area] || 0) + 1, m), {});
let report = `HARMOS DEEP AUDIT v2\nsvelte=${SV.length} ts/js=${TS.length} reachable=${reachable.size}\n`;
report += `severity ${JSON.stringify(counts)}\nareas ${JSON.stringify(areas)}\n\nZKML REFERENCES\n${zkmlLines.join("\n")}\n\n`;
for (const f of findings) report += `${f.sev.padEnd(4)} ${f.area.padEnd(14)} ${f.file.padEnd(50)} ${f.msg}\n`;
writeFileSync("/tmp/harmos-deep-audit.txt", report);
console.log(`svelte=${SV.length} ts/js=${TS.length} reachable=${reachable.size}`);
console.log(`severity ${JSON.stringify(counts)}`);
console.log(`areas ${JSON.stringify(areas)}`);
console.log("--- ZKML REFERENCES ---");
zkmlLines.forEach((l) => console.log(l));
console.log("--- HIGH / MED ---");
findings.filter((x) => x.sev === "HIGH" || x.sev === "MED").forEach((f) =>
  console.log(`${f.sev.padEnd(4)} ${f.area.padEnd(14)} ${f.file.padEnd(48)} ${f.msg}`));
console.log("full report: /tmp/harmos-deep-audit.txt");
