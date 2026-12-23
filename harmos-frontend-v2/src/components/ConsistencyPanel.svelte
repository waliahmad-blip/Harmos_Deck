<script lang="ts">
  import { api } from "../lib/api";
  import { verifyConsistency } from "../lib/consistency";

  type Status =
    | "idle"
    | "fetching_size"
    | "loading"
    | "consistent"
    | "refused"
    | "mismatch"
    | "empty_log"
    | "out_of_range"
    | "invalid_sizes"
    | "error"
    | "auth"
    | "nowebcrypto"
    | "scheme_drift";

  let maxSize = $state(0);
  let fromSize = $state(1);
  let toSize = $state(2);
  let status = $state<Status>("idle");
  let detail = $state("");
  let serverClaim = $state<boolean | null>(null);
  let localVerdict = $state<boolean | null>(null);
  let oldRoot = $state("");
  let newRoot = $state("");
  let pathLen = $state(0);
  let wireVersion = $state("");
  let wireHash = $state("");

  const short = (hex: string) => (hex ? hex.slice(0, 16) + "\u2026" + hex.slice(-8) : "\u2014");

  async function fetchMaxSize() {
    status = "fetching_size";
    detail = "";
    try {
      const res = await api.raw("/v1/trees");
      if (res.status === 404) {
        status = "empty_log";
        detail = "Log is empty (no receipts yet). Cannot prove consistency.";
        return;
      }
      if (!res.ok) {
        status = "error";
        detail = "Failed to fetch log size: HTTP " + res.status;
        return;
      }
      const data: any = await res.json();
      maxSize = data.checkpoint?.size ?? 0;
      if (maxSize > 0) {
        toSize = maxSize;
        fromSize = Math.max(1, maxSize - 1);
        status = "idle";
      } else {
        status = "empty_log";
        detail = "Log size reported as 0.";
      }
    } catch {
      status = "error";
      detail = "Network failure fetching log size.";
    }
  }

  async function run() {
    if (fromSize < 1 || toSize < 1 || fromSize > toSize) {
      status = "invalid_sizes";
      detail = "Client-side validation: from_size must be >= 1 and <= to_size.";
      return;
    }
    if (maxSize > 0 && toSize > maxSize) {
      status = "out_of_range";
      detail = "to_size (" + toSize + ") exceeds current log size (" + maxSize + ").";
      return;
    }

    status = "loading";
    detail = "";
    serverClaim = null;
    localVerdict = null;
    oldRoot = "";
    newRoot = "";
    pathLen = 0;
    wireVersion = "";
    wireHash = "";

    const url =
      "/v1/trees/consistency?from_size=" +
      encodeURIComponent(String(fromSize)) +
      "&to_size=" +
      encodeURIComponent(String(toSize));
    let res: Response;
    try {
      res = await api.raw(url);
    } catch {
      status = "error";
      detail = "network failure: gateway unreachable";
      return;
    }

    if (res.status === 401 || res.status === 403) {
      status = "auth";
      detail = "HTTP " + res.status + ": endpoint denied this session.";
      return;
    }
    if (res.status === 422) {
      status = "invalid_sizes";
      detail = "Server rejected sizes (422): " + (await res.text()).slice(0, 120);
      return;
    }
    if (res.status === 404) {
      const body = await res.json();
      const msg = String(body.detail ?? "");
      if (msg.includes("no receipts yet") || msg.includes("log is empty")) {
        status = "empty_log";
        detail = msg;
      } else if (msg.includes("exceeds the")) {
        status = "out_of_range";
        detail = msg;
      } else {
        status = "error";
        detail = "HTTP 404: " + msg;
      }
      return;
    }
    if (!res.ok) {
      status = "error";
      detail = "HTTP " + res.status + ": " + (await res.text()).slice(0, 180);
      return;
    }

    const payload: any = await res.json();
    if (payload.from !== fromSize || payload.to !== toSize) {
      status = "refused";
      detail = "server echoed different sizes than requested";
      return;
    }

    // FIX: Read wire as an object, assert scheme, fail closed on drift
    const w = payload.wire ?? {};
    if (w.hash !== "sha512" || w.leaf_prefix_hex !== "00" || w.node_prefix_hex !== "01") {
      status = "scheme_drift";
      detail = "wire advertises unexpected scheme: " + JSON.stringify(w);
      return;
    }
    wireVersion = String(w.version ?? "");
    wireHash = String(w.hash ?? "");

    oldRoot = String(payload.old_root ?? "");
    newRoot = String(payload.new_root ?? "");
    pathLen = Array.isArray(payload.path) ? payload.path.length : -1;
    serverClaim = payload.verified === true;

    if (pathLen < 0) {
      status = "refused";
      detail = "path missing or not an array";
      return;
    }

    const verdict = await verifyConsistency(fromSize, toSize, oldRoot, newRoot, payload.path);
    localVerdict = verdict;
    if (verdict === null) {
      status = "nowebcrypto";
      return;
    }
    if (verdict === false) {
      status = "refused";
      detail = "local SHA-512 recomputation rejects this proof";
      return;
    }
    if (verdict === true && serverClaim === true) {
      status = "consistent";
      return;
    }
    status = "mismatch";
    detail = "local verdict and server claim disagree";
  }

  // Fetch max size on mount
  fetchMaxSize();
</script>

<section class="cpanel">
  <header>
    <h3>EPOCH-LOG CONSISTENCY</h3>
    <span class="sub">append-only recomputation · SHA-512 · not a signature · no PQ evidence claimed</span>
  </header>
  
  <div class="row">
    <label>from <input type="number" min="1" bind:value={fromSize} /></label>
    <label>to <input type="number" min="1" bind:value={toSize} /></label>
    <button type="button" onclick={run} disabled={status === "loading" || status === "fetching_size"}>
      {status === "loading" ? "folding\u2026" : "fetch & verify"}
    </button>
    {#if maxSize > 0}<span class="max">log size: {maxSize}</span>{/if}
  </div>

  {#if status === "idle"}
    <p class="empty">Ready. Sizes seed from current log size. Click fetch & verify.</p>
  {:else if status === "fetching_size"}
    <p class="empty">Fetching current log size\u2026</p>
  {:else if status === "loading"}
    <p class="empty">Fetching proof and recomputing both roots in-browser\u2026</p>
  {:else if status === "consistent"}
    <p class="ok">CONSISTENT \u2014 log only appended between {fromSize} and {toSize}. Local fold agrees with server claim.</p>
  {:else if status === "nowebcrypto"}
    <p class="warn">No WebCrypto in this browser: local recomputation impossible. Server claim shown UNTRUSTED: verified={serverClaim}</p>
  {:else if status === "empty_log"}
    <p class="bad">EMPTY LOG \u2014 {detail}</p>
  {:else if status === "out_of_range"}
    <p class="bad">OUT OF RANGE \u2014 {detail}</p>
  {:else if status === "invalid_sizes"}
    <p class="bad">INVALID SIZES \u2014 {detail}</p>
  {:else if status === "auth"}
    <p class="bad">REFUSED \u2014 {detail}</p>
  {:else if status === "refused"}
    <p class="bad">REFUSED \u2014 {detail}</p>
  {:else if status === "scheme_drift"}
    <p class="bad">SCHEME DRIFT \u2014 {detail}</p>
  {:else if status === "mismatch"}
    <p class="bad">DRIFT \u2014 {detail} (local={localVerdict}, server={serverClaim})</p>
  {:else}
    <p class="bad">ERROR \u2014 {detail}</p>
  {/if}

  {#if oldRoot || newRoot}
    <dl>
      <dt>old root</dt><dd title={oldRoot}>{short(oldRoot)}</dd>
      <dt>new root</dt><dd title={newRoot}>{short(newRoot)}</dd>
      <dt>path nodes</dt><dd>{pathLen}</dd>
      <dt>wire version</dt><dd>{wireVersion}</dd>
      <dt>wire hash</dt><dd>{wireHash}</dd>
      <dt>server claim</dt><dd>{serverClaim === null ? "\u2014" : String(serverClaim)}</dd>
      <dt>local verdict</dt><dd>{localVerdict === null ? "\u2014" : String(localVerdict)}</dd>
    </dl>
  {/if}
</section>


<p class="a11y-status" role="status" aria-live="polite">{#if detail}{detail}{/if}</p>
<style>
  .cpanel { margin: 18px 20px; padding: 16px 18px; background: rgba(2, 3, 4, 0.85); border: 1px solid rgba(171, 93, 247, 0.34); border-radius: 2px; color: var(--sc-violet-93); font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }
  .cpanel header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 10px; margin-bottom: 12px; }
  .cpanel h3 { margin: 0; font-size: 11px; letter-spacing: 0.24em; color: rgba(171, 93, 247, 0.9); }
  .cpanel .sub { font-size: 9px; letter-spacing: 0.12em; color: rgba(233, 229, 243, 0.4); }
  .row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 12px; }
  .row label { font-size: 10px; letter-spacing: 0.1em; color: rgba(233, 229, 243, 0.55); display: inline-flex; gap: 6px; align-items: center; }
  .row input { width: 84px; padding: 5px 7px; font: inherit; font-size: 11px; color: var(--sc-violet-96-2); background: rgba(255, 255, 255, 0.04); border: 1px solid rgba(133, 132, 131, 0.4); border-radius: 1px; }
  .row button { padding: 6px 12px; font: inherit; font-size: 9px; letter-spacing: 0.2em; text-transform: uppercase; color: rgba(171, 93, 247, 0.95); background: rgba(171, 93, 247, 0.08); border: 1px solid rgba(171, 93, 247, 0.4); border-radius: 1px; cursor: pointer; }
  .row button:disabled { opacity: 0.5; cursor: wait; }
  .row .max { font-size: 9px; color: rgba(233, 229, 243, 0.4); }
  .cpanel p { margin: 0 0 10px; font-size: 10px; letter-spacing: 0.08em; line-height: 1.6; }
  .empty { color: rgba(233, 229, 243, 0.45); }
  .ok { color: var(--sc-mint-67); }
  .warn { color: var(--sc-tone-66); }
  .bad { color: var(--sc-tone-68); }
  .cpanel dl { display: grid; grid-template-columns: 96px 1fr; gap: 4px 10px; margin: 0; font-size: 10px; }
  .cpanel dt { color: rgba(233, 229, 243, 0.38); letter-spacing: 0.1em; text-transform: uppercase; }
  .cpanel dd { margin: 0; color: rgba(233, 229, 243, 0.82); word-break: break-all; }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  button:hover:not(:disabled) { filter: brightness(1.09); }
  button:active:not(:disabled) { filter: brightness(.96); }

  input:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
