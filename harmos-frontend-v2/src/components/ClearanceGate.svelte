<script lang="ts">
  import { onMount } from "svelte";
  import { api, contractV1 } from "../lib/api";
  import {
    fingerprintToken,
    gate,
    touchOperatorActivity,
    zeroizeOperatorSession,
  } from "../lib/gateState.svelte";
  import { go } from "../lib/router.svelte";
  import { KUN_SPEC_PROVENANCE } from "../lib/kunNumbers";
  import PasskeySignIn from "./PasskeySignIn.svelte";

  let tokenInput = $state("");
  let statusMsg = $state("");
  let statusTone = $state<"idle" | "err" | "ok">("idle");
  let verifying = $state(false);
  let motionPaused = $state(false);
  let gatewayLive = $state(false);
  let activePlanes = $state<string[]>(["KUN", "ASK", "VIGIL", "AUTHORITY", "NOTARY"]);

  const hasDraft = $derived(tokenInput.trim().length > 0);
  const irisTicks = Array.from({ length: 36 }, (_, i) => i);

  function closeGate(): void {
    tokenInput = "";
    gate.lockOpen = false;
    gate.phase = "bastion";
  }

  function onKeydown(e: KeyboardEvent): void {
    if (e.key === "Escape" && !verifying) closeGate();
  }

  async function applyBearer(e: SubmitEvent): Promise<void> {
    e.preventDefault();
    const cleaned = tokenInput.trim();
    if (!cleaned) {
      statusTone = "err";
      statusMsg = "Enter a valid operator bearer credential issued by the Harmos gateway.";
      return;
    }
    verifying = true;
    statusTone = "idle";
    statusMsg = "Verifying credential live against GET /v1/authority/state...";
    try {
      api.setToken(cleaned);
      const res = await contractV1.authorityState();
      if (!res || res.ok === false) {
        zeroizeOperatorSession();
        statusTone = "err";
        statusMsg = "Gateway rejected credential (fail-closed). Token zeroized from memory.";
        return;
      }
      const fp = await fingerprintToken(cleaned);
      tokenInput = "";
      gate.unlocked = true;
      gate.sessionFingerprint = fp;
      gate.verifiedAtUtc = new Date().toISOString().slice(11, 19) + "Z";
      touchOperatorActivity();
      statusTone = "ok";
      statusMsg = "";
      gate.lockOpen = false;
      gate.stage = "console";
      gate.phase = "bastion";
    } catch (err) {
      zeroizeOperatorSession();
      statusTone = "err";
      const detail = err instanceof Error ? err.message : "401 Unauthorized";
      statusMsg = `Authentication refused (${detail}). Credential zeroized from RAM.`;
    } finally {
      verifying = false;
    }
  }

  function clearSession(): void {
    tokenInput = "";
    zeroizeOperatorSession();
    statusTone = "ok";
    statusMsg = "Operator token zeroized from RAM. Console returned to read-only observer mode.";
  }

  function openNotary(): void {
    tokenInput = "";
    gate.lockOpen = false;
    gate.stage = "console";
    go("/notary");
  }

  function toggleMotion(): void {
    motionPaused = !motionPaused;
  }

  onMount(() => {
    let alive = true;
    contractV1
      .systemHealth()
      .then((res) => {
        if (!alive) return;
        if (res && res.ok !== false) {
          gatewayLive = true;
          if (res.planes) {
            activePlanes = Object.keys(res.planes).map((k) => k.toUpperCase());
          }
        }
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  });
</script>

<svelte:window onkeydown={onKeydown} />

<div
  class="cg-backdrop"
  class:motion-paused={motionPaused}
  role="dialog"
  aria-modal="true"
  aria-label="Harmos AI ClearanceGate"
>
  <div class="cg-fullscreen hud-panel proof glass-3 edge-hl">
    <span class="eh-t" aria-hidden="true"></span>
    <span class="eh-b" aria-hidden="true"></span>
    <span class="cg-corner tl" aria-hidden="true"></span>
    <span class="cg-corner tr" aria-hidden="true"></span>
    <span class="cg-corner bl" aria-hidden="true"></span>
    <span class="cg-corner br" aria-hidden="true"></span>
    <div class="cg-ambient" aria-hidden="true"></div>

    <!-- Top Command Bar -->
    <header class="cg-head">
      <div class="cg-id">
        <div class="cg-emblem-shell">
          <svg class="cg-crest-ring" viewBox="0 0 100 100" aria-hidden="true">
            <circle cx="50" cy="50" r="46" class="cg-outer-rim" />
            <g class="cg-iris-blades" class:unlocked={gate.unlocked}>
              {#each irisTicks as tick}
                <line
                  x1="50"
                  y1="4"
                  x2="50"
                  y2={tick % 6 === 0 ? 10 : 7}
                  transform={"rotate(" + tick * 10 + " 50 50)"}
                  class="cg-tick"
                  class:major={tick % 6 === 0}
                />
              {/each}
            </g>
            <circle cx="50" cy="50" r="34" class="cg-core" class:unlocked={gate.unlocked} />
          </svg>
          <div class="cg-logo-center">
            <img src="/harmos-logo-clean.png" alt="Harmos AI Emblem" class="cg-logo-img" />
          </div>
        </div>
        <div>
          <div class="micro">{KUN_SPEC_PROVENANCE.projectName} · {KUN_SPEC_PROVENANCE.companyName} · ZERO-PERSISTENCE VAULT</div>
          <h2 class="cg-title font-display spectral-text">SOVEREIGN CLEARANCE GATE</h2>
          <div class="cg-subline mono">
            <span class="pulse-dot q-sync" class:proof={gatewayLive} class:amber={!gatewayLive}></span>
            <span>{gatewayLive ? "GATEWAY LIVE · FAIL-CLOSED ENFORCEMENT" : "GATEWAY STANDBY · READ-ONLY OBSERVER READY"}</span>
          </div>
        </div>
      </div>

      <div class="cg-head-actions">
        <button type="button" class="cg-motion mono" onclick={toggleMotion} aria-pressed={motionPaused}>
          {motionPaused ? "RESUME MOTION" : "PAUSE MOTION"}
        </button>
        <button type="button" class="btn-ghost btn-sm mono" data-nav onclick={closeGate}>CONTINUE READ-ONLY</button>
      </div>
    </header>

    <!-- Live Vault Telemetry Strip -->
    <div class="cg-telemetry-strip mono" aria-label="Vault security telemetry">
      <div class="cg-tel-cell"><span>CUSTODY STORAGE</span><strong class="text-intel">RAM-ONLY CLOSURE</strong></div>
      <div class="cg-tel-cell"><span>CHALLENGE ENDPOINT</span><strong class="text-proof">GET /v1/authority/state</strong></div>
      <div class="cg-tel-cell"><span>IDLE AUTO-ZEROIZE</span><strong class="text-amber">15 MIN WATCHDOG</strong></div>
      <div class="cg-tel-cell"><span>GATEWAY PLANES</span><strong class:text-intel={gatewayLive} class:text-amber={!gatewayLive}>{gatewayLive ? `${activePlanes.length} / 5 LIVE` : "STANDBY"}</strong></div>
    </div>

    <!-- Full-Screen Two-Column Sovereign Vault Body -->
    <div class="cg-body">
      <!-- Left Column: Institutional Briefing, Plane Telemetry & Security Architecture -->
      <aside class="cg-brief-col">
        <div class="cg-brief-card">
          <div class="cg-card-kicker mono">INSTITUTIONAL PRE-SETTLEMENT SECURITY</div>
          <h3 class="font-display cg-brief-title">ONE FAIL-CLOSED BOUNDARY BEFORE EXECUTION</h3>
          <p class="cg-lead">
            Harmos AI sits directly in front of high-value banking rails, sovereign government workflows, defense command pipelines, and Fortune 500 AI agents. Unauthorised instructions are halted before settlement, approved actions are sealed with post-quantum receipts, and regulators verify offline with zero internal database access.
          </p>

          <div class="cg-domain-pills mono">
            <span>01 · BANKS & PAYMENTS</span>
            <span>02 · GOVERNMENTS</span>
            <span>03 · DEFENCE & INFRA</span>
            <span>04 · FORTUNE 500</span>
          </div>
        </div>

        <div class="cg-brief-card">
          <div class="cg-card-kicker mono">ZERO-PERSISTENCE OPERATOR CUSTODY GUARANTEES</div>
          <ul class="cg-guarantees mono">
            <li>
              <strong>RAM-ONLY CREDENTIAL ISOLATION</strong>
              <span>Bearer tokens live strictly inside a private JavaScript closure. Never written to localStorage, sessionStorage, cookies, URLs, or logs.</span>
            </li>
            <li>
              <strong>PRE-FLIGHT LIVE CHALLENGE</strong>
              <span>Every credential is verified against <code>GET /v1/authority/state</code> before unlocking. Invalid credentials are refused and zeroized immediately.</span>
            </li>
            <li>
              <strong>15-MINUTE IDLE AUTO-ZEROIZE</strong>
              <span>Inactive operator sessions lock automatically and wipe in-memory credentials. One-click <code>LOCK</code> in TopBar zeroizes on demand.</span>
            </li>
          </ul>
        </div>

        <div class="cg-planes-bar mono">
          <span class="cg-planes-label">PROTECTED GATEWAY PLANES</span>
          <div class="cg-planes-list">
            {#each activePlanes as plane}
              <span class="cg-plane-chip">
                <i class:up={gatewayLive}></i>{plane}
              </span>
            {/each}
          </div>
        </div>

        <div class="cg-facts mono">
          <span class="badge badge-proof">{KUN_SPEC_PROVENANCE.companyJurisdiction}</span>
          <span class="badge badge-intel">Code: {KUN_SPEC_PROVENANCE.codeLicence}</span>
          <span class="badge badge-amber">Whitepaper: {KUN_SPEC_PROVENANCE.whitepaperId} ({KUN_SPEC_PROVENANCE.whitepaperLicence})</span>
        </div>
      </aside>

      <!-- Right Column: Live Credential Handshake, Bearer Vault & Passkey Ceremony -->
      <section class="cg-auth-col" aria-label="Operator authentication controls">
        <div class="cg-handshake">
          <div class="cg-hs-rail mono">
            <span>RAM-ONLY CREDENTIAL HANDSHAKE · 15M AUTO-LOCK</span>
            <span class:text-intel={gate.unlocked} class:text-amber={!gate.unlocked}>
              {gate.unlocked
                ? `VERIFIED · FP ${gate.sessionFingerprint || "RAM"} (${gate.verifiedAtUtc || "LIVE"})`
                : verifying
                  ? "CHALLENGING GATEWAY..."
                  : hasDraft
                    ? "CREDENTIAL STAGED"
                    : "READ-ONLY OBSERVER"}
            </span>
          </div>
          <svg viewBox="0 0 680 74" class="cg-hs-svg" role="img" aria-label="Operator credential handshake flow">
            <defs>
              <marker id="cg-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">
                <path d="M 0 0 L 8 4 L 0 8 Z" fill="rgb(var(--pal-00e5ff))" />
              </marker>
            </defs>
            <line x1="172" y1="37" x2="262" y2="37" class="cg-hs-link" class:active={hasDraft || gate.unlocked || verifying} marker-end="url(#cg-arrow)" />
            <line x1="418" y1="37" x2="508" y2="37" class="cg-hs-link" class:active={gate.unlocked} marker-end="url(#cg-arrow)" />

            <g transform="translate(18 13)">
              <rect width="154" height="48" rx="6" class="cg-hs-box" class:active={hasDraft || gate.unlocked} />
              <text x="77" y="21" text-anchor="middle" class="cg-hs-k">01 RAM CUSTODY</text>
              <text x="77" y="37" text-anchor="middle" class="cg-hs-v">ZERO DISK STORAGE</text>
            </g>
            <g transform="translate(264 13)">
              <rect width="154" height="48" rx="6" class="cg-hs-box" class:active={verifying || gate.unlocked} />
              <text x="77" y="21" text-anchor="middle" class="cg-hs-k">02 LIVE CHALLENGE</text>
              <text x="77" y="37" text-anchor="middle" class="cg-hs-v">/v1/authority/state</text>
            </g>
            <g transform="translate(510 13)">
              <rect width="154" height="48" rx="6" class="cg-hs-box" class:active={gate.unlocked} />
              <text x="77" y="21" text-anchor="middle" class="cg-hs-k">03 CLEARANCE</text>
              <text x="77" y="37" text-anchor="middle" class="cg-hs-v">{gate.unlocked ? "UNLOCKED" : "FAIL-CLOSED"}</text>
            </g>
          </svg>
        </div>

        <form class="cg-form" onsubmit={applyBearer} autocomplete="off">
          <label class="cg-label mono" for="cg-token">OPERATOR BEARER CREDENTIAL (LIVE-VERIFIED · ZEROIZED FROM INPUT ON SUBMIT)</label>
          <div class="cg-row">
            <input
              id="cg-token"
              class="field mono"
              type="password"
              placeholder="Paste operator bearer token"
              bind:value={tokenInput}
              autocomplete="new-password"
              spellcheck="false"
              data-lpignore="true"
              disabled={verifying}
            />
            <button type="submit" class="btn-primary btn-sm mono" disabled={verifying}>
              {verifying ? "VERIFYING..." : "VERIFY & UNLOCK"}
            </button>
            {#if gate.unlocked}
              <button type="button" class="btn-ghost btn-sm mono" onclick={clearSession}>LOCK & ZEROIZE</button>
            {/if}
          </div>
          {#if statusMsg}
            <p class="cg-msg mono" class:is-ok={statusTone === "ok"} role="status">{statusMsg}</p>
          {/if}
        </form>

        <div class="cg-passkey">
          <PasskeySignIn />
        </div>

        <div class="cg-pillars mono" aria-label="Four sovereign security pillars">
          <div class="cg-pillar"><span>01</span><strong>PRE-SETTLEMENT</strong><small>Halt rogue instructions before finality</small></div>
          <div class="cg-pillar"><span>02</span><strong>POST-QUANTUM</strong><small>Tamper-evident sealed receipts</small></div>
          <div class="cg-pillar"><span>03</span><strong>ZERO-PERSISTENCE</strong><small>Zero disk, cookie, or log secrets</small></div>
          <div class="cg-pillar"><span>04</span><strong>ISOLATED NOTARY</strong><small>Offline regulator audit with zero DB</small></div>
        </div>

        <div class="cg-foot">
          <span class="mono">External regulator? Open the isolated verifier with zero internal telemetry.</span>
          <button type="button" class="btn-ghost proof btn-sm mono" data-nav onclick={openNotary}>OPEN NOTARY VERIFIER</button>
        </div>
      </section>
    </div>
  </div>
</div>

<style>
  .cg-backdrop {
    position: fixed;
    inset: 0;
    width: 100vw;
    height: 100vh;
    z-index: 320;
    display: flex;
    background: var(--bg-0, rgb(var(--pal-020406)));
    animation: hud-in 240ms ease-out both;
  }
  .cg-fullscreen {
    position: relative;
    width: 100vw;
    min-height: 100vh;
    max-width: none;
    overflow-y: auto;
    padding: 1.75rem 2.5rem 2.5rem;
    border-radius: 0;
    border: 0;
    display: flex;
    flex-direction: column;
    gap: 1.35rem;
    background-image:
      linear-gradient(90deg, rgb(var(--pal-4aeff7) / 0.028) 1px, transparent 1px),
      linear-gradient(0deg, rgb(var(--pal-4aeff7) / 0.028) 1px, transparent 1px);
    background-size: 48px 48px;
    isolation: isolate;
  }
  .cg-fullscreen > :not(.cg-ambient):not(.cg-corner) { position: relative; z-index: 1; }
  .cg-corner {
    position: fixed;
    width: 16px;
    height: 16px;
    pointer-events: none;
    border-color: rgb(var(--pal-00e5ff) / 0.65);
    z-index: 2;
  }
  .cg-corner.tl { top: 10px; left: 10px; border-top: 1.5px solid; border-left: 1.5px solid; }
  .cg-corner.tr { top: 10px; right: 10px; border-top: 1.5px solid; border-right: 1.5px solid; }
  .cg-corner.bl { bottom: 10px; left: 10px; border-bottom: 1.5px solid; border-left: 1.5px solid; }
  .cg-corner.br { bottom: 10px; right: 10px; border-bottom: 1.5px solid; border-right: 1.5px solid; }
  .cg-ambient {
    position: absolute;
    inset: -25% -10% auto;
    height: 45%;
    pointer-events: none;
    background: radial-gradient(ellipse, rgb(var(--pal-00e5ff) / 0.09), transparent 68%);
    animation: cg-ambient-breathe 6.8s ease-in-out infinite;
  }
  .cg-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    padding-bottom: 1rem;
    border-bottom: 1px solid rgb(var(--pal-223048));
  }
  .cg-id { display: flex; align-items: center; gap: 1rem; }
  .cg-emblem-shell {
    position: relative;
    width: 112px;
    height: 112px;
    flex-shrink: 0;
    display: grid;
    place-items: center;
  }
  .cg-crest-ring { position: absolute; inset: 0; width: 100%; height: 100%; }
  .cg-logo-center {
    position: relative;
    z-index: 1;
    width: 72px;
    height: 72px;
    display: grid;
    place-items: center;
  }
  .cg-logo-img {
    width: 68px;
    height: 68px;
    object-fit: contain;
    display: block;
  }
  .cg-logo-svg { color: var(--proof); display: block; }
  .cg-outer-rim { fill: rgb(var(--pal-05070c) / 0.88); stroke: rgb(var(--pal-4aeff7) / 0.45); stroke-width: 1.2; stroke-dasharray: 4 3; }
  .cg-iris-blades { transform-origin: 50px 50px; animation: cg-iris-rotate 22s linear infinite; }
  .cg-tick { stroke: rgb(var(--pal-4aeff7) / 0.4); stroke-width: 1; }
  .cg-tick.major { stroke: rgb(var(--pal-00e5ff)); stroke-width: 1.5; }
  .cg-iris-blades.unlocked .cg-tick.major { stroke: rgb(var(--pal-3df08a)); }
  .cg-core { fill: rgb(var(--pal-05070c) / 0.92); stroke: rgb(var(--pal-f59e0b) / 0.7); stroke-width: 1.4; }
  .cg-core.unlocked { stroke: rgb(var(--pal-3df08a)); }
  .cg-title { margin-top: 0.2rem; font-size: clamp(1.25rem, 2.2vw, 1.75rem); letter-spacing: 0.16em; }
  .cg-subline { display: inline-flex; align-items: center; gap: 0.45rem; margin-top: 0.22rem; font-size: 0.62rem; letter-spacing: 0.1em; color: var(--ink-dim); }
  .cg-head-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; }
  .cg-motion {
    min-height: 34px;
    padding: 0.36rem 0.65rem;
    color: var(--ink-dim);
    background: rgb(var(--pal-05070c) / 0.72);
    border: 1px solid rgb(var(--pal-223048));
    border-radius: 5px;
    cursor: pointer;
    font-size: 0.6rem;
    letter-spacing: 0.08em;
  }
  .cg-motion:hover { color: var(--ink); border-color: rgb(var(--pal-4aeff7) / 0.6); }

  .cg-body {
    flex: 1;
    width: 100%;
    max-width: none;
    display: grid;
    grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
    gap: 1.5rem;
    align-items: start;
  }
  .cg-brief-col, .cg-auth-col {
    display: flex;
    flex-direction: column;
    gap: 1rem;
    min-width: 0;
  }
  .cg-brief-card {
    padding: 1.15rem 1.25rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.68);
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
  }
  .cg-card-kicker { font-size: 0.6rem; letter-spacing: 0.12em; color: var(--proof); }
  .cg-brief-title { font-size: 1rem; letter-spacing: 0.09em; color: var(--ink); }
  .cg-lead { font-size: 0.84rem; line-height: 1.65; color: var(--ink-dim); }
  .cg-domain-pills { display: flex; flex-wrap: wrap; gap: 0.45rem; font-size: 0.6rem; letter-spacing: 0.08em; }
  .cg-domain-pills span {
    padding: 0.32rem 0.6rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    background: rgb(var(--pal-00e5ff) / 0.08);
    color: var(--proof);
  }
  .cg-guarantees { list-style: none; display: flex; flex-direction: column; gap: 0.55rem; font-size: 0.72rem; }
  .cg-guarantees li {
    display: flex;
    flex-direction: column;
    gap: 0.16rem;
    padding: 0.55rem 0.7rem;
    border-radius: 6px;
    background: rgb(var(--pal-080e16) / 0.8);
    border: 1px solid rgb(var(--pal-223048));
  }
  .cg-guarantees strong { color: var(--intel); letter-spacing: 0.06em; font-size: 0.66rem; }
  .cg-guarantees span { color: var(--ink-dim); line-height: 1.48; }
  .cg-guarantees code { color: var(--proof); }

  .cg-planes-bar {
    padding: 0.75rem 0.9rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.68);
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }
  .cg-planes-label { font-size: 0.58rem; letter-spacing: 0.12em; color: var(--ink-faint); }
  .cg-planes-list { display: flex; flex-wrap: wrap; gap: 0.45rem; }
  .cg-plane-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.38rem;
    padding: 0.28rem 0.56rem;
    border-radius: 5px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-080e16));
    font-size: 0.62rem;
    color: var(--ink);
  }
  .cg-plane-chip i { width: 6px; height: 6px; border-radius: 50%; background: rgb(var(--pal-f59e0b)); }
  .cg-plane-chip i.up { background: rgb(var(--pal-3df08a)); }

  .cg-facts { display: flex; flex-wrap: wrap; gap: 0.45rem; }
  .cg-handshake { border: 1px solid rgb(var(--pal-223048)); border-radius: 8px; background: rgb(var(--pal-05070c) / 0.8); overflow: hidden; }
  .cg-hs-rail { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.5rem; padding: 0.48rem 0.72rem; border-bottom: 1px solid rgb(var(--pal-223048)); font-size: 0.58rem; letter-spacing: 0.08em; color: var(--ink-faint); }
  .cg-hs-svg { width: 100%; height: auto; display: block; }
  .cg-hs-link { stroke: rgb(var(--pal-3a4a62)); stroke-width: 1.6; stroke-dasharray: 5 5; }
  .cg-hs-link.active { stroke: rgb(var(--pal-00e5ff)); animation: cg-handshake-flow 1.4s linear infinite; }
  .cg-hs-box { fill: rgb(var(--pal-080e16)); stroke: rgb(var(--pal-223048)); stroke-width: 1.2; }
  .cg-hs-box.active { stroke: rgb(var(--pal-3df08a) / 0.75); }
  .cg-hs-k { fill: rgb(var(--pal-94a3b8)); font-family: monospace; font-size: 7.5px; letter-spacing: 0.08em; }
  .cg-hs-v { fill: rgb(var(--pal-e8ecf1)); font-family: monospace; font-size: 8.8px; font-weight: 700; }
  .cg-form {
    padding: 1.1rem 1.2rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.72);
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
  }
  .cg-label { font-size: 0.64rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .cg-row { display: flex; flex-wrap: wrap; gap: 0.55rem; }
  .cg-row .field { flex: 1 1 260px; }
  .cg-msg { font-size: 0.74rem; color: var(--amber); }
  .cg-msg.is-ok { color: var(--intel); }
  .cg-foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.9rem 1.1rem;
    border-radius: 8px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.68);
    font-size: 0.72rem;
    color: var(--ink-dim);
  }
  .motion-paused *, .motion-paused *::before, .motion-paused *::after { animation-play-state: paused !important; }
  @keyframes cg-iris-rotate { to { transform: rotate(360deg); } }
  @keyframes cg-handshake-flow { to { stroke-dashoffset: -20; } }
  @keyframes cg-ambient-breathe { 0%, 100% { transform: translateX(-3%) scale(0.95); opacity: 0.5; } 50% { transform: translateX(3%) scale(1.06); opacity: 0.95; } }

  .cg-telemetry-strip {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.75rem;
  }
  .cg-tel-cell {
    padding: 0.7rem 0.9rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.72);
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }
  .cg-tel-cell span { font-size: 0.56rem; letter-spacing: 0.1em; color: var(--ink-faint); }
  .cg-tel-cell strong { font-size: 0.74rem; letter-spacing: 0.06em; color: var(--ink); }
  .cg-pillars {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.65rem;
  }
  .cg-pillar {
    padding: 0.68rem 0.8rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    background: rgb(var(--pal-05070c) / 0.68);
    display: flex;
    flex-direction: column;
    gap: 0.16rem;
  }
  .cg-pillar span { font-size: 0.58rem; color: var(--proof); font-weight: 700; }
  .cg-pillar strong { font-size: 0.68rem; letter-spacing: 0.08em; color: var(--ink); }
  .cg-pillar small { font-size: 0.62rem; color: var(--ink-dim); line-height: 1.4; }
  @media (max-width: 1020px) {
    .cg-telemetry-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .cg-pillars { grid-template-columns: 1fr; }
    .cg-body { grid-template-columns: 1fr; }
    .cg-fullscreen { padding: 1rem 1rem 2rem; }
  }
  @media (prefers-reduced-motion: reduce) {
    .cg-backdrop *, .cg-backdrop *::before, .cg-backdrop *::after { animation: none !important; transition-duration: 0.01ms !important; }
  }
</style>
