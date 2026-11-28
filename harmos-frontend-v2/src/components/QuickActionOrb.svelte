<script lang="ts">
  // COMMAND ORB — the Q-Deck's quick-action speed dial.
  // One glass orb, bottom-center. Opens UPWARD as a labeled command stack
  // (never clipped by the viewport — the old radial fan sent two buttons
  // below the fold). All animation is CSS keyframes per the sacred system.
  //   EVAL — run the 5-agent conclave pipeline   (proof cyan)
  //   RFSH — refresh every live feed              (intel green)
  //   FULL — immersive fullscreen command mode    (harmos cyan)
  //   VETO — emergency halt, routes to synod      (alert red)
  let {
    onEvaluate,
    onRefresh,
    onVeto,
    onFullscreen,
  }: {
    onEvaluate?: () => void;
    onRefresh?: () => void;
    onVeto?: () => void;
    onFullscreen?: () => void;
  } = $props();

  let open = $state(false);

  const COMMANDS = [
    { code: "EVAL", label: "RUN EVALUATE",    sub: "review vote · 5-agent pipeline", cls: "c-eval", fn: () => act(onEvaluate) },
    { code: "RFSH", label: "REFRESH FEEDS",   sub: "reload live telemetry",       cls: "c-ref",  fn: () => act(onRefresh) },
    { code: "FULL", label: "FULLSCREEN",      sub: "immersive command mode",      cls: "c-full", fn: () => act(onFullscreen) },
    { code: "VETO", label: "EMERGENCY VETO",  sub: "halt · route to synod",       cls: "c-veto", fn: () => act(onVeto) },
  ];

  function toggle() { open = !open; }
  function close() { open = false; }
  function act(fn?: () => void) { fn?.(); close(); }
  function onKey(e: KeyboardEvent) {
    if (open && e.key === "Escape") { e.stopPropagation(); close(); }
  }
</script>

<svelte:window onkeydown={onKey} />

{#if open}
  <div class="orb-backdrop" onclick={close} aria-hidden="true"></div>
{/if}

<div class="quick-orb" class:open>
  {#if open}
    <div class="orb-menu" role="menu" aria-label="Quick commands">
      {#each COMMANDS as c, i (c.code)}
        <button
          class="orb-cmd {c.cls}"
          style="--i:{i}"
          role="menuitem"
          onclick={c.fn}
          aria-label="{c.label} — {c.sub}"
        >
          <span class="cmd-code">{c.code}</span>
          <span class="cmd-text">
            <span class="cmd-label">{c.label}</span>
            <span class="cmd-sub">{c.sub}</span>
          </span>
          <span class="cmd-arrow">›</span>
        </button>
      {/each}
    </div>
  {/if}

  <button
    class="orb-trigger"
    onclick={toggle}
    aria-label="Command orb — quick actions"
    aria-expanded={open}
    aria-haspopup="menu"
  >
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.5">
      <circle cx="12" cy="12" r="3"/>
      <path d="M12 2v3m0 14v3m10-10h-3M5 12H2m15.07-7.07l-2.12 2.12M8.05 15.95l-2.12 2.12m11.14 0l-2.12-2.12M8.05 8.05L5.93 5.93"/>
    </svg>
  </button>
</div>

<style>
  .quick-orb {
    position: fixed;
    bottom: 26px;
    left: 50%;
    z-index: 100;
    transform: translateX(-50%);
    display: grid;
    place-items: center;
    width: 56px;
    height: 56px;
  }
  .orb-trigger {
    grid-area: 1 / 1;
    width: 50px;
    height: 50px;
    border-radius: 50%;
    border: 1px solid var(--line);
    background: var(--glass-bg);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    color: var(--ink);
    display: grid;
    place-items: center;
    cursor: pointer;
    box-shadow: var(--shadow-2);
    transition: transform 0.2s var(--ease-spring), border-color 0.2s, box-shadow 0.2s;
  }
  .orb-trigger:hover {
    transform: scale(1.08);
    border-color: var(--line-strong);
    box-shadow: 0 0 18px rgba(74, 239, 247, 0.25);
  }

  /* ── Command stack — opens upward, always fully in viewport ────────── */
  .orb-menu {
    position: absolute;
    bottom: 64px;               /* 14px gap above the 50px trigger */
    left: 50%;
    transform: translateX(-50%);
    display: flex;
    flex-direction: column;
    gap: 8px;
    width: 224px;
    z-index: 101;
  }
  .orb-cmd {
    display: grid;
    grid-template-columns: 44px 1fr 12px;
    align-items: center;
    gap: 10px;
    width: 100%;
    padding: 8px 12px 8px 8px;
    border-radius: 6px;
    border: 1px solid var(--line);
    background: var(--glass-bg);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    color: var(--ink);
    cursor: pointer;
    text-align: left;
    opacity: 0;
    transform: translateY(14px) scale(0.96);
    animation: cmd-rise 0.3s cubic-bezier(0.34, 1.4, 0.64, 1) forwards;
    animation-delay: calc(var(--i) * 55ms);
    transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
  }
  @keyframes cmd-rise {
    to { opacity: 1; transform: translateY(0) scale(1); }
  }
  .orb-cmd:hover {
    transform: translateY(-2px);
    border-color: var(--line-strong);
  }
  .cmd-code {
    display: grid;
    place-items: center;
    width: 44px;
    height: 28px;
    border-radius: 4px;
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.12em;
    border: 1px solid currentColor;
  }
  .cmd-text { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
  .cmd-label {
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.14em;
    color: var(--ink);
  }
  .cmd-sub {
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.05em;
    color: var(--ink-faint);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .cmd-arrow { color: var(--ink-faint); font-size: 12px; }

  /* Triad identity per command */
  .c-eval { color: var(--proof); }  .c-eval:hover { box-shadow: 0 0 16px rgba(74, 239, 247, 0.28); }
  .c-ref  { color: var(--intel); }  .c-ref:hover  { box-shadow: 0 0 16px rgba(61, 240, 138, 0.28); }
  .c-full { color: var(--harmos); } .c-full:hover { box-shadow: 0 0 16px rgba(0, 229, 255, 0.28); }
  .c-veto { color: var(--alert); }  .c-veto:hover { box-shadow: 0 0 16px rgba(255, 77, 94, 0.32); }
  .c-eval .cmd-label, .c-ref .cmd-label, .c-full .cmd-label, .c-veto .cmd-label { color: var(--ink); }

  .orb-backdrop {
    position: fixed;
    inset: 0;
    z-index: 99;
    background: rgba(5, 7, 12, 0.35);
  }

  @media (prefers-reduced-motion: reduce) {
    .orb-cmd { animation: none; opacity: 1; transform: none; }
  }
  @media (max-width: 767px) {
    .quick-orb { bottom: 16px; }
    .orb-menu { width: 200px; bottom: 58px; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }
</style>
