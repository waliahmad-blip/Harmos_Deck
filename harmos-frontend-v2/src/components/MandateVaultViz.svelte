<script lang="ts">
  import type { AuthorityStateResponse } from "../lib/api";
  import { SECTOR_PROFILES } from "../lib/consoleRoutes";
  import { consoleState } from "../lib/suiteState.svelte";

  let {
    authority = null,
    policy = null,
  }: {
    authority?: AuthorityStateResponse | null;
    policy?: Record<string, unknown> | null;
  } = $props();

  const unlocked = $derived(authority?.status === "AVAILABLE");
  const activeSector = $derived(
    SECTOR_PROFILES.find((s) => s.id === consoleState.sector) ?? SECTOR_PROFILES[0]
  );
  const policyKeyCount = $derived(policy ? Object.keys(policy).length : 0);
</script>

<section class="mvv-card hud-panel holo-card glass-2 edge-hl" class:proof={unlocked} class:amber={!unlocked} aria-label="Institutional custody vault visualization">
  <span class="eh-t" aria-hidden="true"></span>
  <span class="eh-b" aria-hidden="true"></span>

  <div class="mvv-layout">
    <div class="mvv-vault">
      <svg viewBox="0 0 180 180" class="mvv-svg" role="img" aria-label="Concentric institutional custody posture rings">
        <circle cx="90" cy="90" r="76" fill="none" stroke="rgb(var(--pal-223048))" stroke-width="1.2" />
        <circle
          cx="90"
          cy="90"
          r="66"
          fill="none"
          stroke={unlocked ? "rgb(var(--pal-3df08a) / 0.75)" : "rgb(var(--pal-f59e0b) / 0.75)"}
          stroke-width="2.2"
          stroke-dasharray="28 14 10 14"
          class="mvv-ring-cw"
        />
        <circle
          cx="90"
          cy="90"
          r="48"
          fill="none"
          stroke={unlocked ? "rgb(var(--pal-00e5ff) / 0.75)" : "rgb(var(--pal-4aeff7) / 0.45)"}
          stroke-width="1.8"
          stroke-dasharray="16 10"
          class="mvv-ring-ccw"
        />
        <circle
          cx="90"
          cy="90"
          r="30"
          fill="rgb(var(--pal-05070c))"
          stroke={unlocked ? "rgb(var(--pal-3df08a))" : "rgb(var(--pal-f59e0b))"}
          stroke-width="1.6"
        />
        <text x="90" y="88" text-anchor="middle" fill="rgb(var(--pal-e8ecf1))" font-size="9.5" font-weight="800" font-family="monospace">
          {unlocked ? "UNLOCKED" : "SEALED"}
        </text>
        <text x="90" y="101" text-anchor="middle" fill={unlocked ? "rgb(var(--pal-3df08a))" : "rgb(var(--pal-f59e0b))"} font-size="7" font-family="monospace">
          {unlocked ? "AUTHORITY LIVE" : "FAIL-CLOSED"}
        </text>
      </svg>
    </div>

    <div class="mvv-info">
      <div class="micro">ACTIVE CUSTODY & GOVERNANCE TOPOLOGY</div>
      <h2 class="hud-title font-display">{activeSector.label.toUpperCase()}</h2>
      <p class="mvv-scope">{activeSector.scope}</p>

      <div class="mvv-stats mono">
        <div class="mvv-stat glass">
          <span>AUTHORITY GATE</span>
          <strong class:text-intel={unlocked} class:text-amber={!unlocked}>{authority?.status || "FAIL-CLOSED (401)"}</strong>
        </div>
        <div class="mvv-stat glass">
          <span>ENFORCEMENT</span>
          <strong>{authority?.enforcement_mode || "BEARER REQUIRED"}</strong>
        </div>
        <div class="mvv-stat glass">
          <span>CUSTODY BACKEND</span>
          <strong>{authority?.custody_backend || "LOCKED"}</strong>
        </div>
        <div class="mvv-stat glass">
          <span>POLICY FIELDS</span>
          <strong class="text-proof">{policyKeyCount > 0 ? `${policyKeyCount} LIVE KEYS` : "PENDING"}</strong>
        </div>
      </div>
    </div>
  </div>
</section>

<style>
  .mvv-card {
    padding: 1.15rem 1.3rem;
  }
  .mvv-layout {
    display: grid;
    grid-template-columns: 180px minmax(0, 1fr);
    gap: 1.25rem;
    align-items: center;
  }
  .mvv-svg {
    width: 170px;
    height: 170px;
    display: block;
    margin: 0 auto;
  }
  .mvv-ring-cw {
    transform-origin: 90px 90px;
    animation: hv-vault-cw 18s linear infinite;
  }
  .mvv-ring-ccw {
    transform-origin: 90px 90px;
    animation: hv-vault-ccw 12s linear infinite;
  }
  .mvv-info {
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
  }
  .mvv-scope {
    font-size: 0.82rem;
    color: var(--ink-dim);
  }
  .mvv-stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 0.55rem;
  }
  .mvv-stat {
    padding: 0.55rem 0.7rem;
    border-radius: 6px;
    border: 1px solid rgb(var(--pal-223048));
    display: flex;
    flex-direction: column;
    gap: 0.16rem;
  }
  .mvv-stat span {
    font-size: 0.6rem;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
  }
  .mvv-stat strong {
    font-size: 0.76rem;
    color: var(--ink);
  }
  @keyframes hv-vault-cw {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }
  @keyframes hv-vault-ccw {
    from { transform: rotate(360deg); }
    to { transform: rotate(0deg); }
  }
  @media (max-width: 760px) {
    .mvv-layout { grid-template-columns: 1fr; }
  }
  @media (prefers-reduced-motion: reduce) {
    .mvv-ring-cw, .mvv-ring-ccw { animation: none !important; }
  }
</style>
