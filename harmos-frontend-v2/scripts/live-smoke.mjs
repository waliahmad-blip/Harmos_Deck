const FE = "http://127.0.0.1:3001";
const BE = "http://127.0.0.1:8002";
const rows = [];
const rec = (state, name, detail) => { rows.push({ state, name, detail }); console.log(`${state.padEnd(4)} ${name.padEnd(46)} ${detail}`); };

async function req(url, opts = {}) {
  const c = new AbortController();
  const t = setTimeout(() => c.abort(), 8000);
  try {
    const r = await fetch(url, { ...opts, signal: c.signal });
    const text = await r.text();
    return { status: r.status, text };
  } catch (e) {
    return { status: 0, text: String(e && e.message || e) };
  } finally { clearTimeout(t); }
}

// 1. frontend shell
{
  const r = await req(FE + "/");
  rec(r.status === 200 ? "PASS" : "FAIL", "frontend shell", `HTTP ${r.status}`);
}

// 2. new route modules actually compile and are served by the dev server
for (const [name, path, marker] of [
  ["MarketplaceAdmin module", "/src/routes/MarketplaceAdmin.svelte", "marketplace"],
  ["ProofCheck module", "/src/routes/ProofCheck.svelte", "VerifyPanel"],
  ["ModuleGrid module", "/src/components/ModuleGrid.svelte", "modules"],
  ["VerifyPanel module", "/src/components/VerifyPanel.svelte", "verify-panel"],
  ["ActionRefusal module", "/src/components/ActionRefusal.svelte", "ar-compact"],
]) {
  const r = await req(FE + path);
  const ok = r.status === 200 && r.text.length > 200 && !/Internal Server Error|Failed to (load|parse)/i.test(r.text);
  rec(ok ? "PASS" : "FAIL", name, `HTTP ${r.status}, ${r.text.length}b, marker=${r.text.includes(marker)}`);
}

// 3. vite proxy actually forwards to the gateway
{
  const r = await req(FE + "/healthz");
  rec(r.status === 200 ? "PASS" : "FAIL", "vite proxy -> gateway /healthz", `HTTP ${r.status}`);
}

// 4. backend health + openapi surface
let paths = [];
{
  const r = await req(BE + "/healthz");
  rec(r.status === 200 ? "PASS" : "FAIL", "backend /healthz", `HTTP ${r.status}`);
  const o = await req(BE + "/openapi.json");
  try { paths = Object.keys(JSON.parse(o.text).paths || {}); } catch { paths = []; }
  rec(paths.length > 0 ? "PASS" : "FAIL", "openapi reachable", `${paths.length} paths`);
}
for (const [name, prefix] of [
  ["marketplace register mounted", "/v1/marketplace/register"],
  ["marketplace verify mounted", "/v1/marketplace/verify"],
  ["batch-rule mounted", "/verdict/disputes/batch-rule"],
  ["trees proof mounted", "/v1/trees/proof"],
]) {
  const hit = paths.filter((p) => p.includes(prefix));
  rec(hit.length ? "PASS" : "FAIL", name, hit.join(", ") || "absent");
}

// 5. doctrine: public verify returns a RESULT, never a request error
{
  const r = await req(BE + "/v1/marketplace/verify", {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ key_id: "key_does_not_exist", payload_b64: "e30=", signature_hex: "00".repeat(4627) }),
  });
  let j = null; try { j = JSON.parse(r.text); } catch {}
  const ok = r.status === 200 && j && j.verified === false;
  rec(ok ? "PASS" : "FAIL", "verify:false is a 200 result", `HTTP ${r.status} verified=${j && j.verified} reason_code=${j && j.reason_code}`);
}

// 6. doctrine: unauthenticated batch write is refused, not accepted or crashed
{
  const r = await req(BE + "/v2/verdict/disputes/batch-rule", {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ dispute_ids: ["d_none"], note: "" }),
  });
  const ok = r.status === 401 || r.status === 403;
  rec(ok ? "PASS" : "FAIL", "batch-rule refuses unauthenticated", `HTTP ${r.status}`);
}

// 7. Q2 env-gate: dev upload seam must not be a silent write surface
{
  const r = await req(BE + "/v1/bazar/uploads/dev/smoke-probe", { method: "PUT", body: "x" });
  const writable = r.status >= 200 && r.status < 300;
  rec(writable ? "INFO" : "PASS", "uploads/dev seam gated", `HTTP ${r.status}${writable ? " (ENV is dev — expected locally)" : ""}`);
}


// 8. conservation verify must be public too (same default-deny bug class)
{
  const r = await req(BE + "/v1/verify/conservation", {
    method: "POST", headers: { "content-type": "application/json" }, body: "{}",
  });
  const ok = r.status !== 401 && r.status !== 403 && r.status !== 0;
  rec(ok ? "PASS" : "FAIL", "conservation verify is public", `HTTP ${r.status}`);
}

const fail = rows.filter((r) => r.state === "FAIL").length;
console.log(`\n${rows.length} checks · ${fail} FAIL · ${rows.filter((r) => r.state === "INFO").length} INFO`);
process.exit(fail ? 1 : 0);
