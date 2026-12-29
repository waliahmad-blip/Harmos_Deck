import fs from "node:fs";
import path from "node:path";

const cacheDir = path.resolve("public/kun-cache");
const manifestPath = path.join(cacheDir, "manifest.json");

if (!fs.existsSync(manifestPath)) {
  console.log("[NOT_BUILT] public/kun-cache/manifest.json missing. Run: bash scripts/sync-kun-readonly.sh");
  process.exit(0);
}

const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
console.log(`[ok] Synced at: ${manifest.synced_at}`);
for (const [name, info] of Object.entries(manifest.files)) {
  const status = info.present ? `OK (${info.bytes} bytes)` : "NOT_BUILT";
  console.log(`  - ${name}: ${status}`);
}

const friPath = path.join(cacheDir, "q20000_fri_sourced_soundness_table.json");
if (fs.existsSync(friPath)) {
  const fri = JSON.parse(fs.readFileSync(friPath, "utf8"));
  console.log(`[ok] FRI table keys: ${Object.keys(fri).join(", ")}`);
  console.log(JSON.stringify(fri, null, 2).slice(0, 1200));
}

const katPath = path.join(cacheDir, "wide_digest60160_kat.json");
if (fs.existsSync(katPath)) {
  const kat = JSON.parse(fs.readFileSync(katPath, "utf8"));
  const keys = Object.keys(kat);
  console.log(`[ok] KAT keys: ${keys.join(", ")}`);
  for (const k of keys) {
    if (typeof kat[k] === "string") {
      console.log(`  - ${k}: ${kat[k].length} hex chars (${kat[k].length / 2} bytes)`);
    }
  }
}
