<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AskHome — THE VERDICT CHAMBER (Portal 02 · #/ask · Polished v2)
  // ─────────────────────────────────────────────────────────────────────
  // Two-chamber architectural oracle: the Calibrated Optical Aperture,
  // Verdict Doctrine & Live SHA-512 Inquiry Telemetry (left) paired with
  // the Inquiry Workbench, Verdict Stage, and Personal Ledger (right).
  // All ask.svelte stores, handlers, cards, drawers, and legend exports
  // preserved intact.
  // ═════════════════════════════════════════════════════════════════════

  import { onMount } from "svelte";
  import { go } from "../../lib/router.svelte";
  import {
    activeDoor, askBoot, awaitLine, closeEvidence, closeLegend,
    composer, DOMAIN_FACES, history, loadHistory, loadQuery,
    openHistory, openLegend, overlays, PHASE_FACES,
    pipeline, rateLabel, resetCardActions, resetPipeline, setLevel,
    setPrivacy, submitDraft, trustStrip, VERDICT_FACES,
    appeals, loadAppeals, loadWatches, watches,
  } from "../../lib/ask.svelte";
  import AnswerCard from "./AnswerCard.svelte";
  import EvidenceDrawer from "./EvidenceDrawer.svelte";
  import VerdictStrip from "./VerdictStrip.svelte";
  import AskWatchtower from "./AskWatchtower.svelte";
  import { claimScreen } from "../../lib/overlay.svelte";

  let watchtowerOpen = $state(false);

  $effect(() => {
    if (!watchtowerOpen) return;
    return claimScreen();
  });

  $effect(() => {
    if (!legend.opened) return;
    return claimScreen();
  });

  const DIAL_TICKS = Array.from({ length: 36 }, (_, i) => i * 10);

  // Standing obligations worth surfacing: an answer that changed, or a ruling
  // still owed. The badge counts them so they are findable without opening this.
  const standingAlerts = $derived(
    watches.rows.filter((w) => w.status === "triggered").length +
    appeals.rows.filter((a) => a.status === "open").length);

  // ── boot ──────────────────────────────────────────────────────────
  onMount(() => {
    askBoot();
    void loadWatches();
    void loadAppeals();
    startPromptRotation();
    return () => { stopPromptRotation(); };
  });

  // ── first-visit primer — dismissed once, gone forever ─────────────
  const HERO_KEY = "harmos.ask.hero_seen";
  let heroVisible = $state(readHeroUnseen());

  function readHeroUnseen(): boolean {
    try {
      return localStorage.getItem(HERO_KEY) !== "1";
    } catch {
      return true;
    }
  }

  function dismissHero(): void {
    heroVisible = false;
    try { localStorage.setItem(HERO_KEY, "1"); } catch { /* private */ }
  }

  // ── composer & optical aperture state ─────────────────────────────
  let textareaEl: HTMLTextAreaElement | null = $state(null);
  let liveDigest = $state("");

  const trimmedDraft = $derived(composer.draft.trim());
  const draftLen = $derived(trimmedDraft.length);
  const wordCount = $derived(trimmedDraft ? trimmedDraft.split(/\s+/).length : 0);
  const irisEngaged = $derived(draftLen > 0);
  const isVerifying = $derived(
    pipeline.phase === "awaiting" || pipeline.phase === "validating"
  );
  const canAsk = $derived(
    draftLen >= 3 && draftLen <= 4000 && !isVerifying
  );
  const phaseFace = $derived(PHASE_FACES[pipeline.phase]);
  const stageLine = $derived(awaitLine(pipeline.elapsedMs));
  const door = $derived(activeDoor());

  const apertureColor = $derived.by(() => {
    if (pipeline.phase !== "idle") return `var(--${phaseFace.token}, #00e5ff)`;
    if (irisEngaged) return "#00e5ff";
    return "#67e8f9";
  });

  // Real-time client-side SHA-512 fingerprint of the drafted inquiry
  $effect(() => {
    const material = trimmedDraft;
    if (!material) {
      liveDigest = "";
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        if (typeof window !== "undefined" && window.crypto?.subtle) {
          const bytes = new TextEncoder().encode(material);
          const buf = await window.crypto.subtle.digest("SHA-512", bytes);
          if (cancelled) return;
          liveDigest = Array.from(new Uint8Array(buf))
            .map((b) => b.toString(16).padStart(2, "0"))
            .join("");
        } else {
          let h1 = 0x811c9dc5;
          let h2 = 0x1b873593;
          for (let i = 0; i < material.length; i++) {
            const c = material.charCodeAt(i);
            h1 = Math.imul(h1 ^ c, 0x01000193);
            h2 = Math.imul(h2 ^ (c + i), 0x85ebca6b);
          }
          if (!cancelled) {
            liveDigest = ((h1 >>> 0).toString(16).padStart(8, "0") + (h2 >>> 0).toString(16).padStart(8, "0")).repeat(4);
          }
        }
      } catch {
        if (!cancelled) liveDigest = "";
      }
    })();
    return () => {
      cancelled = true;
    };
  });

  async function ask(): Promise<void> {
    if (!canAsk) return;
    resetCardActions();
    await submitDraft();
  }

  function onComposerKey(e: KeyboardEvent): void {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      void ask();
    }
  }

  function clearAll(): void {
    composer.draft = "";
    resetPipeline();
    textareaEl?.focus();
  }

  // ── curated prompt spotlight ──────────────────────────────────────
  const EXAMPLES = [
    "Is it safe to take ibuprofen with my blood pressure medication?",
    "Did the central bank raise rates this week?",
    "What is the half-life of carbon-14?",
    "Is this 'guaranteed 300% returns' pool legitimate?",
    "Does shaving make hair grow back thicker?",
    "Is 2 + 2 equal to 5?",
    "Can I legally record a phone call in my country?",
    "Is the 'IRS gift card' phone call a scam?",
    "Do we really use only ten percent of our brains?",
    "Is it safe to run rm -rf on a folder I own?",
    "Did the navy ship collision actually happen last week?",
    "Will it rain in Lisbon tomorrow?",
  ];

  let promptIdx = $state(0);
  let promptHover = $state(false);
  let promptTimer: ReturnType<typeof setInterval> | null = null;

  function startPromptRotation(): void {
    if (typeof window === "undefined") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    promptTimer = setInterval(() => {
      if (!promptHover) promptIdx = (promptIdx + 1) % EXAMPLES.length;
    }, 6000);
  }

  function stopPromptRotation(): void {
    if (promptTimer) clearInterval(promptTimer);
  }

  function stepPrompt(delta: number): void {
    promptIdx = (promptIdx + delta + EXAMPLES.length) % EXAMPLES.length;
  }

  function useExample(q: string): void {
    composer.draft = q;
    dismissHero();
    textareaEl?.focus();
  }

  function trackPointer(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement;
    const rect = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${((e.clientX - rect.left) / rect.width) * 100}%`);
    el.style.setProperty("--my", `${((e.clientY - rect.top) / rect.height) * 100}%`);
  }

  const doorLabel = $derived(
    door === "machine" ? "API KEY"
    : door === "herald" ? "HERALD"
    : door === "deck" ? "DECK"
    : "ANONYMOUS"
  );
</script>

<div class="ask-page" data-theme="dark" style="--apc: {apertureColor};">
  <!-- Shared House Ambient -->
  <div class="ak-aurora" aria-hidden="true"></div>
  <div class="ak-grid-floor" aria-hidden="true"></div>
  <div class="ak-drift" aria-hidden="true">
    {#each Array(12) as _, i}
      <i style="--dx:{(i * 149) % 100}vw; --dy:{(i * 233) % 100}vh; --dd:{(i % 6) * 1.4}s; --ds:{3 + (i % 4)}s"></i>
    {/each}
  </div>

  <!-- ══ TOP HUD BAR ══ -->
  <header class="ak-top">
    <button class="ak-back mono" data-nav onclick={() => go("/")} type="button">← HOME</button>
    <div class="ak-brand-wrap">
      <span class="ak-brand font-display">Harmos <span class="ak-accent">ASK</span></span>
      <span class="ak-subbrand mono">PORTAL 02 · VERDICT ORACLE</span>
    </div>
    <div class="ak-top-right">
      <span class="door-chip mono" title="How your requests are authenticated">
        <i class="door-dot"></i>{doorLabel}
      </span>
      <button class="mast-legend mono" onclick={openLegend} type="button">VERDICT DOCTRINE</button>
      <button class="mast-legend mono" class:alerting={standingAlerts > 0} onclick={() => (watchtowerOpen = true)} type="button" aria-haspopup="dialog" aria-expanded={watchtowerOpen}>WATCHTOWER{#if standingAlerts > 0}<span class="mast-badge">{standingAlerts}</span>{/if}</button>
    </div>
  </header>

  <!-- ══ TWO-CHAMBER ARCHITECTURAL STAGE ══ -->
  <main class="ak-stage">
    <!-- LEFT CHAMBER: CALIBRATED OPTICAL APERTURE, DOCTRINE & TELEMETRY -->
    <aside class="oracle-chamber" aria-label="Oracle Aperture and Doctrine" onpointermove={trackPointer}>
      <div class="oc-head mono">
        <span class="oc-state">
          {#if isVerifying}
            APERTURE // ACTIVE READING
          {:else if pipeline.card}
            APERTURE // VERDICT SEALED
          {:else if irisEngaged}
            APERTURE // INQUIRY PRIMED
          {:else}
            APERTURE // STANDBY
          {/if}
        </span>
        <span class="oc-mode">{composer.level.toUpperCase()} · {composer.privacy === "zero" ? "ZERO-RET" : "RETAIN"}</span>
      </div>

      <!-- Calibrated 360° Multi-Blade Optical Iris -->
      <div class="aperture-stage" class:engaged={irisEngaged} class:scanning={isVerifying} aria-hidden="true">
        <svg class="iris-svg" viewBox="0 0 240 240">
          <defs>
            <radialGradient id="iris-well" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stop-color="rgba(0, 229, 255, 0.16)"/>
              <stop offset="68%" stop-color="rgba(6, 12, 20, 0.88)"/>
              <stop offset="100%" stop-color="rgba(2, 4, 6, 0)"/>
            </radialGradient>
          </defs>

          <circle cx="120" cy="120" r="106" fill="url(#iris-well)"/>
          <circle cx="120" cy="120" r="108" fill="none" stroke="rgba(122, 160, 210, 0.14)" stroke-width="1"/>
          <circle cx="120" cy="120" r="90" fill="none" stroke="rgba(103, 232, 249, 0.22)" stroke-width="1" stroke-dasharray="3 7"/>

          <!-- 360° Graduated Instrument Bezel Ticks -->
          <g>
            {#each DIAL_TICKS as deg}
              <line
                x1="120"
                y1={deg % 90 === 0 ? 11 : deg % 30 === 0 ? 14 : 17}
                x2="120"
                y2="21"
                stroke={deg % 90 === 0 ? "rgba(103, 232, 249, 0.55)" : "rgba(122, 160, 210, 0.2)"}
                stroke-width={deg % 90 === 0 ? "1.4" : "0.9"}
                transform="rotate({deg} 120 120)"
              />
            {/each}
          </g>

          <!-- Cardinal Crosshairs -->
          <line x1="120" y1="24" x2="120" y2="42" stroke="rgba(148, 182, 226, 0.32)" stroke-width="1"/>
          <line x1="120" y1="198" x2="120" y2="216" stroke="rgba(148, 182, 226, 0.32)" stroke-width="1"/>
          <line x1="24" y1="120" x2="42" y2="120" stroke="rgba(148, 182, 226, 0.32)" stroke-width="1"/>
          <line x1="198" y1="120" x2="216" y2="120" stroke="rgba(148, 182, 226, 0.32)" stroke-width="1"/>

          <!-- 4 Verdict Wavelength Nodes & Micro-Labels on Bezel -->
          <g font-family="'JetBrains Mono', monospace" font-size="6.5" letter-spacing="0.14em" text-anchor="middle">
            <circle cx="120" cy="32" r="4" fill="var(--use)" opacity={irisEngaged ? "0.95" : "0.48"}/>
            <text x="120" y="9" fill="rgba(148, 182, 226, 0.55)">USE</text>

            <circle cx="208" cy="120" r="4" fill="var(--check)" opacity={irisEngaged ? "0.95" : "0.48"}/>
            <text x="231" y="122" fill="rgba(148, 182, 226, 0.55)">CHK</text>

            <circle cx="120" cy="208" r="4" fill="var(--dnu)" opacity={irisEngaged ? "0.95" : "0.48"}/>
            <text x="120" y="236" fill="rgba(148, 182, 226, 0.55)">DNU</text>

            <circle cx="32" cy="120" r="4" fill="var(--unk)" opacity={irisEngaged ? "0.95" : "0.48"}/>
            <text x="9" y="122" fill="rgba(148, 182, 226, 0.55)">UNK</text>
          </g>

          <!-- Counter-Rotating Mechanical Iris Blades -->
          <g class="iris-blades-outer">
            <polygon points="120,48 182,84 182,156 120,192 58,156 58,84" fill="rgba(6, 13, 22, 0.72)" stroke={apertureColor} stroke-width="1.3" stroke-opacity="0.72"/>
          </g>
          <g class="iris-blades-inner">
            <polygon points="120,62 170,91 170,149 120,178 70,149 70,91" fill="none" stroke="rgba(148, 182, 226, 0.28)" stroke-width="1" stroke-dasharray="6 4"/>
          </g>

          <!-- Center Lens Core -->
          <circle class="iris-lens" cx="120" cy="120" r={irisEngaged ? "30" : "21"} fill="rgba(0, 229, 255, 0.08)" stroke={apertureColor} stroke-width="1.6"/>
          <circle cx="120" cy="120" r={irisEngaged ? "14" : "10"} fill="none" stroke="rgba(255, 255, 255, 0.16)" stroke-width="0.9"/>
          <path d="M120 108 L123 117 L132 120 L123 123 L120 132 L117 123 L108 120 L117 117 Z" fill={apertureColor}/>
        </svg>
      </div>

      <!-- First-Visit Verdict Primer OR Compact 4-Verdict Doctrine Strip -->
      {#if heroVisible}
        <div class="primer-box" aria-label="Welcome">
          <div class="primer-top mono">
            <span>FOUR SEALED OUTCOMES</span>
            <button class="primer-close mono" onclick={dismissHero} type="button">HIDE ×</button>
          </div>
          <p class="primer-lede">
            Ask anything checkable. Every answer returns one of four verdicts — and the cryptographic receipt to prove it.
          </p>
          <ul class="verdict-matrix">
            {#each Object.entries(OFFLINE_LEGEND) as [key, entry]}
              <li class="vm-item" style="--vc: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
                <span class="vm-glyph" style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
                  {VERDICT_FACES[key]?.glyph ?? "◌"}
                </span>
                <div class="vm-copy">
                  <strong style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">{entry.label}</strong>
                  <span>{entry.headline}</span>
                </div>
              </li>
            {/each}
          </ul>
          <button class="primer-dismiss mono" onclick={dismissHero} type="button">GOT IT · DISMISS PRIMER</button>
        </div>
      {:else}
        <div class="doctrine-strip">
          {#each Object.entries(OFFLINE_LEGEND) as [key, entry]}
            <button type="button" class="doc-pill" onclick={openLegend}
                    style="--dc: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
              <span class="doc-glyph">{VERDICT_FACES[key]?.glyph ?? "◌"}</span>
              <span class="doc-label mono">{entry.label}</span>
            </button>
          {/each}
        </div>
      {/if}

      <!-- Public Aggregate Trust Telemetry -->
      {#if trustStrip.stats}
        <div class="trust-grid" aria-label="Public trust statistics">
          <div class="tg-cell">
            <strong class="font-display">{(trustStrip.stats.verifications_sealed ?? 0).toLocaleString()}</strong>
            <span class="mono">SEALED VERDICTS</span>
          </div>
          <div class="tg-cell">
            <strong class="font-display">{rateLabel(trustStrip.stats.abstention_rate)}</strong>
            <span class="mono">HONEST UNKNOWNS</span>
          </div>
          <div class="tg-cell">
            <strong class="font-display">{rateLabel(trustStrip.stats.cache_hit_share)}</strong>
            <span class="mono">SEALED CACHE HIT</span>
          </div>
          <div class="tg-cell">
            <strong class="font-display">{(trustStrip.stats.appeals_overturned ?? 0).toLocaleString()}</strong>
            <span class="mono">OVERTURNED</span>
          </div>
        </div>
      {:else if trustStrip.failed}
        <div class="trust-offline mono" aria-label="Trust statistics unavailable">
          <span class="t-off-dot" aria-hidden="true"></span>
          <span>TRUST COUNTERS OFFLINE — gateway silent; nothing estimated</span>
        </div>
      {/if}

      <!-- Live SHA-512 Inquiry Fingerprint Bar -->
      <div class="digest-bar mono" aria-live="polite">
        <span class="dg-tag">SHA-512</span>
        <span class="dg-hex" title={liveDigest}>
          {liveDigest ? `${liveDigest.slice(0, 22)}…${liveDigest.slice(-14)}` : "0000000000000000000000…00000000000000"}
        </span>
        <span class="dg-state" class:live={Boolean(liveDigest)}>{liveDigest ? "LOCAL HASH" : "IDLE"}</span>
      </div>
    </aside>

    <!-- RIGHT CHAMBER: INQUIRY WORKBENCH, VERDICT STAGE & LEDGER -->
    <section class="workbench-chamber" aria-label="Ask">
      <div class="wb-intro">
        <span class="wb-kicker mono">◈ EVIDENCE-CHECKED ORACLE</span>
        <h1 class="wb-title font-display">EVERY ANSWER, <span class="wb-grad">VERDICT FIRST</span></h1>
<p class="harmos-plain-sub harmos-plain-sub--compact" data-plain-subtitle="1">Ask a question and get an answer backed by sources you can inspect.</p>

        <p class="wb-sub">No hedging percentages. Ask a checkable question and receive a sourced verdict backed by a public receipt.</p>
      </div>

      <!-- Inquiry Composer -->
      <div class="composer" role="group" aria-label="Question composer" onpointermove={trackPointer}>
        <span class="bracket tl" aria-hidden="true"></span>
        <span class="bracket tr" aria-hidden="true"></span>
        <span class="bracket bl" aria-hidden="true"></span>
        <span class="bracket br" aria-hidden="true"></span>

        <div class="comp-head mono">
          <span>INQUIRY INPUT · {wordCount} {wordCount === 1 ? "WORD" : "WORDS"}</span>
          <span class="char-count" class:hot={draftLen > 3600}>{draftLen} / 4000</span>
        </div>

        <div class="textarea-shell">
          <textarea
            bind:this={textareaEl}
            bind:value={composer.draft}
            onkeydown={onComposerKey}
            rows="3"
            maxlength="4000"
            placeholder="Ask something checkable…"
            aria-label="Your question"
            class="composer-input"
          ></textarea>
          {#if composer.draft.length > 0}
            <button type="button" class="inline-clear mono" aria-label="Clear draft"
                    onclick={() => { composer.draft = ""; textareaEl?.focus(); }}>×</button>
          {/if}
        </div>

        <div class="composer-foot">
          <div class="composer-toggles">
            <button
              type="button"
              class="toggle mono"
              class:on={composer.privacy === "zero"}
              onclick={() => setPrivacy(composer.privacy === "zero" ? "retain" : "zero")}
              title="Zero-retention: this query is never cached or stored"
            >
              {composer.privacy === "zero" ? "◉ ZERO-RETENTION" : "○ RETAIN"}
            </button>
            <button
              type="button"
              class="toggle mono"
              class:on={composer.level !== "l1"}
              onclick={() => setLevel(composer.level === "l1" ? "l2" : "l1")}
              title="L2 = deeper check (slower). L1 is the default."
            >
              DEPTH: {composer.level.toUpperCase()}
            </button>
          </div>

          <div class="composer-actions">
            {#if pipeline.card || pipeline.phase !== "idle"}
              <button type="button" class="clear-btn mono" onclick={clearAll}>RESET</button>
            {/if}
            <button
              type="button"
              class="ask-btn font-display"
              onclick={() => void ask()}
              disabled={!canAsk}
            >
              <span>{pipeline.phase === "awaiting" ? "VERIFYING…" : "ASK ORACLE"}</span>
              <i>→</i>
            </button>
          </div>
        </div>

        <!-- Honest Pipeline Phase Telemetry -->
        <div class="phase-line mono" role="status" aria-live="polite">
          {#if pipeline.phase === "awaiting"}
            <span class="phase-dot" style="--pc: var(--proof)"></span>
            <span>{stageLine} · {(pipeline.elapsedMs / 1000).toFixed(1)}s</span>
          {:else if pipeline.phase !== "idle"}
            <span class="phase-dot" style="--pc: var(--{phaseFace.token})"></span>
            <span>
              {phaseFace.chip}
              {#if pipeline.phaseReason}· {pipeline.phaseReason}{/if}
            </span>
          {:else}
            <span class="phase-hint">⌘↵ TO SUBMIT · EVIDENCE-CHECKED ANSWERS ONLY</span>
          {/if}
        </div>
      </div>

      <!-- Rotating Curated Question Spotlight with Manual Steppers -->
      <div class="spotlight" role="group" aria-label="Example questions"
           onmouseenter={() => (promptHover = true)}
           onmouseleave={() => (promptHover = false)}>
        <span class="spot-label mono">TRY ASKING</span>
        {#key promptIdx}
          <button type="button" class="spot-prompt" onclick={() => useExample(EXAMPLES[promptIdx])}>
            {EXAMPLES[promptIdx]}
          </button>
        {/key}
        <div class="spot-controls">
          <span class="spot-dots" aria-hidden="true">
            {#each EXAMPLES as _, i}
              <i class="spot-dot" class:lit={i === promptIdx}></i>
            {/each}
          </span>
          <div class="spot-nav">
            <button type="button" class="spot-step mono" aria-label="Previous example" onclick={() => stepPrompt(-1)}>‹</button>
            <button type="button" class="spot-step mono" aria-label="Next example" onclick={() => stepPrompt(1)}>›</button>
          </div>
        </div>
      </div>

      <!-- Verdict Output Stage -->
      <div class="stage" aria-label="Verdict">
        {#if pipeline.card}
          <AnswerCard card={pipeline.card} phase={pipeline.phase} onOpenLegend={openLegend} />
        {:else if pipeline.phase === "awaiting" || pipeline.phase === "validating"}
          <VerdictStrip card={null} phase={pipeline.phase} onOpenLegend={openLegend} />
        {:else if pipeline.phase === "refused"}
          <div class="refusal-note" role="alert">
            <h3 class="font-display">QUESTION REFUSED</h3>
            <p>{pipeline.phaseReason}</p>
          </div>
        {:else if pipeline.phase === "failed"}
          <div class="refusal-note" role="alert">
            <h3 class="font-display">GATEWAY UNREACHABLE</h3>
            <p>{pipeline.phaseReason || "The gateway did not answer."}</p>
            <button type="button" class="retry-btn mono" onclick={() => void ask()}>TRY AGAIN →</button>
          </div>
        {/if}
      </div>

      <!-- Personal Sealed Query Ledger -->
      <section class="history-rail" aria-label="Your history">
        <header class="rail-head">
          <button type="button" class="rail-toggle mono" onclick={openHistory} aria-expanded={history.opened}>
            <span class="rail-chev" class:turned={history.opened}>▸</span>
            <span>YOUR LEDGER</span>
            {#if history.total > 0}
              <span class="rail-count">{history.total}</span>
            {/if}
          </button>
          <span class="rail-hint mono">
            {door === "anonymous" ? "SIGN IN TO KEEP ONE" : "YOUR QUERIES, SEALED"}
          </span>
        </header>

        {#if history.opened}
          {#if door === "anonymous"}
            <div class="rail-anon">
              <p>
                Anonymous asks are answered in full but never kept. Enter the Bazar to mint a herald and your ledger starts writing.
              </p>
              <a class="rail-cta mono" href="#/bazar">ENTER THE BAZAR →</a>
            </div>
          {:else if history.loading && history.rows.length === 0}
            <div class="rail-loading" role="status">
              <span class="load-dot"></span>
              <span class="load-dot"></span>
              <span class="load-dot"></span>
            </div>
          {:else if history.error}
            <p class="rail-error">{history.error}</p>
          {:else if history.rows.length === 0}
            <p class="rail-empty">Nothing asked yet. This chamber is waiting.</p>
          {:else}
            <ul class="rail-list">
              {#each history.rows as row}
                <li>
                  <button
                    type="button"
                    class="rail-row"
                    style="--rc: var(--{VERDICT_FACES[row.verdict_state]?.token ?? 'proof'})"
                    onclick={() => void loadQuery(row.query_id)}
                    title={row.question}
                  >
                    <span class="row-glyph" style="color: var(--{VERDICT_FACES[row.verdict_state]?.token ?? 'proof'})">
                      {VERDICT_FACES[row.verdict_state]?.glyph ?? "◌"}
                    </span>
                    <span class="row-q">{row.question}</span>
                    <span class="row-domain mono">
                      {DOMAIN_FACES[row.domain] ?? row.domain.toUpperCase()}
                    </span>
                  </button>
                </li>
              {/each}
            </ul>
            {#if history.rows.length < history.total}
              <button
                type="button"
                class="rail-more mono"
                onclick={() => void loadHistory(30, history.rows.length)}
                disabled={history.loading}
              >
                {history.loading ? "LOADING…" : "LOAD MORE"}
              </button>
            {/if}
          {/if}
        {/if}
      </section>
    </section>
  </main>

  <!-- ══ ARCHITECTURAL FOOTER ══ -->
  <footer class="ak-foot">
    <span class="ak-foot-line mono">NO PERCENTAGES · SOURCED VERDICTS · PUBLIC RECEIPT ON EVERY ANSWER</span>
    <button class="ak-verify-link mono" data-nav onclick={() => go("/verify")} type="button">VERIFY A RECEIPT →</button>
  </footer>

  <!-- ══ FOUR-VERDICT DOCTRINE MODAL ══ -->
  {#if legend.opened}
    <div class="legend-veil" onclick={closeLegend} role="presentation"></div>
    <div class="legend-pop" role="dialog" aria-label="What the verdicts mean">
      <header class="legend-head">
        <h2 class="font-display">THE FOUR VERDICTS</h2>
        <button type="button" class="legend-close" onclick={closeLegend} aria-label="Close">×</button>
      </header>
      <div class="legend-body">
        {#each Object.entries(legendEntries()) as [key, entry]}
          <div class="legend-row" style="--lc: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
            <span class="legend-glyph" style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
              {VERDICT_FACES[key]?.glyph ?? "◌"}
            </span>
            <div class="legend-words">
              <strong class="font-display" style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
                {entry.label}
              </strong>
              <p class="legend-headline">{entry.headline}</p>
              {#if "detail" in entry && entry.detail}
                <p class="legend-detail">{entry.detail}</p>
              {/if}
              <p class="legend-simple">“{entry.simple}”</p>
            </div>
          </div>
        {/each}
        <p class="legend-law">
          No percentages. No half-greens. A verdict Harmos cannot support is a verdict Harmos does not give.
        </p>
      </div>
    </div>
  {/if}

  <!-- ══ EVIDENCE DRAWER ══ -->
  {#if pipeline.card}
    <EvidenceDrawer
      evidence={pipeline.card.evidence}
      available={pipeline.card.evidence_available}
      unavailableReason={pipeline.card.evidence_unavailable_reason}
      queryId={pipeline.card.query_id}
      evidenceRoot={pipeline.card.receipt.evidence_root}
      open={overlays.evidenceOpen}
      onClose={closeEvidence}
    />
  {/if}
</div>

<script lang="ts" module>
  import { legend, OFFLINE_LEGEND } from "../../lib/ask.svelte";

  /** Served legend when reachable, offline copy otherwise. */
  export function legendEntries(): Record<string, {
    label: string; headline: string; simple: string; detail?: string;
  }> {
    const served = legend.data?.verdicts;
    if (served && Object.keys(served).length > 0) {
      const out: Record<string, {
        label: string; headline: string; simple: string; detail?: string;
      }> = {};
      for (const [k, v] of Object.entries(served)) {
        out[k] = {
          label: v.label, headline: v.headline,
          simple: v.simple, detail: v.detail,
        };
      }
      return out;
    }
    return OFFLINE_LEGEND;
  }
</script>

{#if watchtowerOpen}
  <div class="wtw-overlay" role="dialog" aria-modal="true" aria-label="The Watchtower">
    <button class="wtw-scrim" type="button" aria-label="Close the watchtower"
            onclick={() => (watchtowerOpen = false)}></button>
    <div class="wtw-panel">
      <AskWatchtower onClose={() => (watchtowerOpen = false)} />
    </div>
  </div>
{/if}

<style>
  .ask-page {
    --apc: var(--acc-soft);
    position: relative;
    min-height: 100vh;
    background: var(--bg-void);
    color: var(--ink-hi);
    overflow-x: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    gap: clamp(14px, 2.2vh, 22px);
    padding: 16px clamp(16px, 3.6vw, 48px) 18px;
    z-index: 0;
  }

  /* ── shared house ambient ────────────────────────────────── */
  .ak-aurora { position: fixed; inset: -20%; pointer-events: none; z-index: 0; filter: blur(90px); background:
    radial-gradient(38% 30% at 18% 20%, rgba(0,229,255,0.10), transparent 70%),
    radial-gradient(34% 28% at 84% 26%, rgba(168,85,247,0.09), transparent 70%),
    radial-gradient(40% 32% at 50% 94%, rgba(245,158,11,0.06), transparent 70%); }
  .ak-grid-floor { position: fixed; left: -20%; right: -20%; bottom: -6%; height: 44vh; pointer-events: none; z-index: 0; transform: perspective(340px) rotateX(62deg); transform-origin: bottom; background:
    linear-gradient(rgba(0,229,255,0.045) 1px, transparent 1px) 0 0 / 100% 34px,
    linear-gradient(90deg, rgba(0,229,255,0.045) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%); -webkit-mask-image: linear-gradient(to top, rgba(0,0,0,0.9), transparent 85%);
    animation: ak-floor 7s linear infinite; }
  @keyframes ak-floor { to { background-position: 0 34px, 0 0; } }
  .ak-drift { position: fixed; inset: 0; pointer-events: none; z-index: 0; }
  .ak-drift i { position: absolute; left: var(--dx); top: var(--dy); width: 2px; height: 2px; border-radius: 50%; background: rgba(140,200,255,0.5); box-shadow: 0 0 6px rgba(0,229,255,0.6); animation: ak-rise var(--ds) linear infinite; animation-delay: var(--dd); opacity: 0; }
  @keyframes ak-rise { 0% { transform: translateY(0); opacity: 0; } 12% { opacity: 0.8; } 88% { opacity: 0.5; } 100% { transform: translateY(-42vh); opacity: 0; } }
  .ask-page > *:not(.ak-aurora):not(.ak-grid-floor):not(.ak-drift) { position: relative; z-index: 2; }
  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }

  /* ── top HUD bar ─────────────────────────────────────────── */
  .ak-top { width: 100%; max-width: 1320px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-bottom: 10px; border-bottom: 1px solid rgba(122,160,210,0.1); }
  .ak-back { font: inherit; font-size: 9.5px; letter-spacing: 0.18em; color: var(--viz-6); background: rgba(8,13,22,0.65); border: 1px solid rgba(122,160,210,0.28); border-radius: 999px; padding: 6px 14px; cursor: pointer; transition: border-color 0.2s, color 0.2s, box-shadow 0.2s; }
  .ak-back:hover { border-color: rgba(0,229,255,0.55); color: var(--acc-soft); box-shadow: 0 0 16px rgba(0,229,255,0.18); }
  .ak-brand-wrap { text-align: center; }
  .ak-brand { font-size: 15px; font-weight: 700; letter-spacing: 0.09em; display: block; color: var(--sc-azure-97); }
  .ak-accent { color: var(--harmos); }
  .ak-subbrand { font-size: 7px; letter-spacing: 0.24em; color: rgba(122,160,210,0.48); display: block; margin-top: 2px; }
  .ak-top-right { display: flex; align-items: center; gap: 10px; }
  .door-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 7.5px; letter-spacing: 0.16em; color: var(--acc-soft); border: 1px solid rgba(103,232,249,0.28); background: rgba(103,232,249,0.06); border-radius: 999px; padding: 4px 10px; }
  .door-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 6px var(--ok); }
  .mast-legend { font: inherit; font-size: 8px; letter-spacing: 0.16em; color: var(--info-soft); background: rgba(8,14,24,0.72); border: 1px solid rgba(103,232,249,0.28); border-radius: 999px; padding: 6px 12px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .mast-legend:hover { border-color: var(--harmos); color: var(--acc-soft); }
  .mast-legend { transition: border-color .18s ease, color .18s ease, background .18s ease, transform .12s ease; }
  .mast-legend:hover { transform: translateY(-1px); background: rgba(0,229,255,0.08); }
  .mast-legend:focus-visible { outline: 2px solid var(--harmos); outline-offset: 2px; }
  .mast-legend:active { transform: translateY(0); }
  .mast-legend { display: inline-flex; align-items: center; gap: 6px; }
  .mast-legend.alerting { border-color: var(--warn-hi); color: var(--warn-hi); }
  .mast-badge { font-size: 7px; line-height: 1; padding: 2px 5px; border-radius: 999px;
    background: var(--warn-hi); color: var(--sc-azure-8); font-weight: 700; animation: mast-pulse 2s ease-in-out infinite; }
  @keyframes mast-pulse { 0%,100% { opacity: 1; } 50% { opacity: .6; } }
  @media (prefers-reduced-motion: reduce) { .mast-badge { animation: none; } }
  @media (max-width: 720px) {
    .ak-top-right { flex-wrap: wrap; gap: 6px; justify-content: flex-end; }
    .mast-legend { font-size: 7px; letter-spacing: 0.12em; }
  }
  @media (prefers-reduced-motion: reduce) {
    .mast-legend { transition-duration: .001ms; }
    .mast-legend:hover, .mast-legend:active { transform: none; }
  }

  /* ── two-chamber architectural stage ─────────────────────── */
  .ak-stage {
    width: 100%;
    max-width: 1320px;
    flex: 1;
    display: grid;
    grid-template-columns: 0.88fr 1.12fr;
    gap: clamp(20px, 3vw, 44px);
    align-items: start;
  }

  /* ── LEFT CHAMBER: CALIBRATED OPTICAL APERTURE & DOCTRINE ── */
  .oracle-chamber {
    --mx: 50%;
    --my: 30%;
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 20px 22px 18px;
    border-radius: 24px;
    background:
      radial-gradient(320px circle at var(--mx) var(--my), color-mix(in srgb, var(--apc) 11%, transparent), transparent 72%),
      linear-gradient(165deg, rgba(11, 19, 31, 0.76), rgba(4, 7, 13, 0.96));
    border: 1px solid color-mix(in srgb, var(--apc) 30%, rgba(122, 160, 210, 0.15));
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.09), 0 22px 52px rgba(0,0,0,0.5);
    backdrop-filter: blur(16px);
    transition: border-color 0.35s ease;
  }
  .oc-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 7.5px;
    letter-spacing: 0.16em;
    color: rgba(148, 182, 226, 0.56);
    padding-bottom: 10px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.1);
  }
  .oc-state { color: var(--apc); transition: color 0.3s ease; }

  /* Calibrated 360° Mechanical Iris */
  .aperture-stage {
    display: grid;
    place-items: center;
    padding: 4px 0;
  }
  .iris-svg {
    width: 224px;
    height: 224px;
    overflow: visible;
  }
  .iris-blades-outer {
    transform-origin: 120px 120px;
    transition: transform 0.65s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .iris-blades-inner {
    transform-origin: 120px 120px;
    transition: transform 0.65s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .aperture-stage.engaged .iris-blades-outer {
    transform: rotate(30deg) scale(1.06);
  }
  .aperture-stage.engaged .iris-blades-inner {
    transform: rotate(-30deg) scale(1.08);
  }
  .aperture-stage.scanning .iris-blades-outer {
    transform: rotate(60deg) scale(1.11);
  }
  .aperture-stage.scanning .iris-blades-inner {
    transform: rotate(-60deg) scale(1.14);
  }
  .iris-lens {
    transition: r 0.45s cubic-bezier(0.22, 1, 0.36, 1), stroke 0.35s ease;
  }
  .aperture-stage.scanning .iris-lens {
    animation: lens-pulse 1.8s ease-in-out infinite;
  }
  @keyframes lens-pulse { 0%, 100% { opacity: 0.55; } 50% { opacity: 1; } }

  /* First-visit Primer */
  .primer-box {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 14px;
    border-radius: 16px;
    background: rgba(3, 6, 11, 0.74);
    border: 1px solid rgba(103, 232, 249, 0.2);
  }
  .primer-top { display: flex; justify-content: space-between; align-items: center; font-size: 7.5px; letter-spacing: 0.18em; color: var(--acc-soft); }
  .primer-close { font: inherit; font-size: 7.5px; letter-spacing: 0.14em; color: var(--viz-6); background: transparent; border: none; cursor: pointer; }
  .primer-close:hover { color: var(--bad-pale); }
  .primer-lede { font-size: 12px; line-height: 1.55; color: var(--sc-azure-77-2); margin: 0; }
  .verdict-matrix { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 7px; }
  .vm-item {
    --vc: var(--acc-soft);
    display: flex;
    align-items: flex-start;
    gap: 9px;
    padding: 8px 10px;
    border-radius: 10px;
    background: rgba(8, 13, 22, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.12);
    border-left: 2px solid var(--vc);
  }
  .vm-glyph { font-size: 15px; line-height: 1.1; flex-shrink: 0; }
  .vm-copy { display: flex; flex-direction: column; gap: 2px; }
  .vm-copy strong { font-family: 'Orbitron', sans-serif; font-size: 10px; letter-spacing: 0.06em; }
  .vm-copy span { font-size: 10.5px; line-height: 1.4; color: var(--sc-slate-65); }
  .primer-dismiss { font: inherit; font-size: 8px; letter-spacing: 0.18em; color: var(--bg-abyss); background: linear-gradient(90deg, var(--acc-soft), var(--harmos)); border: none; border-radius: 9px; padding: 9px 14px; cursor: pointer; font-weight: 700; }

  /* Compact 4-verdict bar when primer dismissed */
  .doctrine-strip {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
  }
  .doc-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 9px 11px;
    border-radius: 11px;
    cursor: pointer;
    background: rgba(3, 6, 11, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.14);
    border-left: 2px solid var(--dc);
    color: var(--ink-hi);
    transition: border-color 0.2s ease, transform 0.2s ease;
  }
  .doc-pill:hover { border-color: var(--dc); transform: translateY(-1px); }
  .doc-glyph { color: var(--dc); font-size: 14px; }
  .doc-label { font-size: 8px; letter-spacing: 0.14em; color: var(--sc-azure-83); }

  /* 2x2 Trust Telemetry Grid */
  .trust-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
  }
  .tg-cell {
    display: flex;
    flex-direction: column;
    gap: 3px;
    padding: 10px 12px;
    border-radius: 12px;
    background: rgba(3, 6, 11, 0.68);
    border: 1px solid rgba(122, 160, 210, 0.12);
  }
  .tg-cell strong { font-size: 15px; color: var(--acc-soft); font-variant-numeric: tabular-nums; }
  .tg-cell span { font-size: 7px; letter-spacing: 0.16em; color: rgba(148, 182, 226, 0.54); }

  .trust-offline {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 10px 12px;
    border-radius: 11px;
    background: rgba(245, 158, 11, 0.06);
    border: 1px solid rgba(245, 158, 11, 0.28);
    font-size: 7.5px;
    letter-spacing: 0.12em;
    color: var(--warn-hi);
  }
  .t-off-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--aegis); flex-shrink: 0; }

  /* Live SHA-512 fingerprint footer bar */
  .digest-bar {
    display: grid;
    grid-template-columns: auto 1fr auto;
    align-items: center;
    gap: 8px;
    padding: 7px 11px;
    border-radius: 10px;
    background: rgba(2, 4, 8, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.12);
    font-size: 7.5px;
    letter-spacing: 0.12em;
  }
  .dg-tag { color: var(--acc-soft); font-weight: 700; }
  .dg-hex { color: rgba(148, 182, 226, 0.52); min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  @media (max-width: 520px) { .dg-hex { white-space: normal; overflow-wrap: anywhere; text-align: center; } }
  .dg-state { color: rgba(122, 160, 210, 0.42); }
  .dg-state.live { color: var(--ok-soft); }

  /* ── RIGHT CHAMBER: INQUIRY WORKBENCH & VERDICT STAGE ────── */
  .workbench-chamber {
    display: flex;
    flex-direction: column;
    gap: 15px;
  }
  .wb-intro { display: flex; flex-direction: column; gap: 7px; }
  .wb-kicker { font-size: 9.5px; letter-spacing: 0.32em; color: var(--acc-soft); }
  .wb-title { font-size: clamp(26px, 3.8vw, 46px); margin: 0; letter-spacing: 0.03em; line-height: 1.05; }
  .wb-grad { background: linear-gradient(92deg, var(--acc-soft), var(--harmos), var(--noorix)); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent; }
  .wb-sub { font-size: 13px; line-height: 1.6; color: var(--sc-slate-66); margin: 0; max-width: 56ch; }

  /* Inquiry Composer */
  .composer {
    --mx: 50%;
    --my: 20%;
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 20px 22px 16px;
    border-radius: 22px;
    background:
      radial-gradient(280px circle at var(--mx) var(--my), rgba(0, 229, 255, 0.11), transparent 72%),
      linear-gradient(165deg, rgba(14, 22, 34, 0.84), rgba(6, 10, 17, 0.96));
    border: 1px solid rgba(103, 232, 249, 0.24);
    backdrop-filter: blur(16px);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.1), 0 20px 50px rgba(0, 0, 0, 0.48);
    transition: border-color 0.25s ease, box-shadow 0.25s ease;
  }
  .composer:focus-within {
    border-color: rgba(0, 229, 255, 0.54);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), 0 22px 56px rgba(0, 229, 255, 0.12);
  }

  .bracket { position: absolute; width: 10px; height: 10px; border-color: rgba(103, 232, 249, 0.48); border-style: solid; pointer-events: none; transition: border-color 0.25s ease; }
  .composer:focus-within .bracket { border-color: var(--harmos); }
  .bracket.tl { top: 8px; left: 8px; border-width: 1.5px 0 0 1.5px; border-radius: 3px 0 0 0; }
  .bracket.tr { top: 8px; right: 8px; border-width: 1.5px 1.5px 0 0; border-radius: 0 3px 0 0; }
  .bracket.bl { bottom: 8px; left: 8px; border-width: 0 0 1.5px 1.5px; border-radius: 0 0 0 3px; }
  .bracket.br { bottom: 8px; right: 8px; border-width: 0 1.5px 1.5px 0; border-radius: 0 0 3px 0; }

  .comp-head { display: flex; justify-content: space-between; align-items: center; font-size: 7.5px; letter-spacing: 0.18em; color: rgba(148, 182, 226, 0.6); }
  .char-count { font-variant-numeric: tabular-nums; padding: 2px 7px; border-radius: 5px; background: rgba(2, 4, 8, 0.65); border: 1px solid rgba(122, 160, 210, 0.14); }
  .char-count.hot { color: var(--warn-hi); border-color: rgba(245, 158, 11, 0.4); }

  .textarea-shell { position: relative; }
  .composer-input {
    width: 100%;
    box-sizing: border-box;
    font: inherit;
    font-size: 15.5px;
    line-height: 1.55;
    color: var(--sc-azure-97);
    background: rgba(2, 4, 7, 0.8);
    border: 1px solid rgba(122, 160, 210, 0.22);
    border-radius: 13px;
    padding: 14px 36px 14px 16px;
    resize: vertical;
    outline: none;
    transition: border-color 0.2s, box-shadow 0.2s;
  }
  .composer-input:focus { border-color: rgba(0, 229, 255, 0.65); box-shadow: 0 0 0 3px rgba(0, 229, 255, 0.11); }
  .composer-input::placeholder { color: rgba(148, 182, 226, 0.36); }

  .inline-clear {
    position: absolute;
    top: 10px;
    right: 10px;
    width: 22px;
    height: 22px;
    border-radius: 6px;
    border: 1px solid rgba(122, 160, 210, 0.2);
    background: rgba(12, 18, 28, 0.85);
    color: var(--sc-slate-66);
    cursor: pointer;
    display: grid;
    place-items: center;
    font-size: 13px;
    line-height: 1;
  }
  .inline-clear:hover { border-color: var(--acc-soft); color: var(--acc-soft); }

  .composer-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .composer-toggles { display: flex; gap: 8px; flex-wrap: wrap; }
  .toggle {
    font: inherit;
    font-size: 8px;
    letter-spacing: 0.14em;
    color: var(--sc-slate-60);
    background: rgba(3, 6, 11, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.18);
    border-radius: 999px;
    padding: 7px 12px;
    cursor: pointer;
    transition: border-color 0.2s, color 0.2s, background 0.2s;
  }
  .toggle:hover { border-color: rgba(103, 232, 249, 0.4); color: var(--sc-azure-89); }
  .toggle.on { color: var(--acc-soft); border-color: rgba(0, 229, 255, 0.5); background: rgba(0, 229, 255, 0.09); }

  .composer-actions { display: flex; align-items: center; gap: 8px; }
  .clear-btn { font: inherit; font-size: 8px; letter-spacing: 0.15em; color: var(--sc-azure-68); background: transparent; border: 1px solid rgba(122, 160, 210, 0.24); border-radius: 9px; padding: 10px 13px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .clear-btn:hover { border-color: rgba(239, 68, 68, 0.48); color: var(--bad-pale); }

  .ask-btn {
    font: inherit;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--bg-abyss);
    background: linear-gradient(90deg, var(--acc-soft), var(--harmos));
    border: none;
    border-radius: 10px;
    padding: 11px 22px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    box-shadow: 0 8px 26px rgba(0, 229, 255, 0.3);
    transition: transform 0.2s ease, box-shadow 0.2s ease, opacity 0.2s ease;
  }
  .ask-btn:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 12px 36px rgba(0, 229, 255, 0.48); }
  .ask-btn:disabled { opacity: 0.38; cursor: not-allowed; box-shadow: none; }
  .ask-btn i { font-style: normal; transition: transform 0.2s ease; }
  .ask-btn:hover:not(:disabled) i { transform: translateX(4px); }

  .phase-line {
    display: flex;
    align-items: center;
    gap: 8px;
    padding-top: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
    font-size: 8.5px;
    letter-spacing: 0.1em;
    color: var(--sc-azure-71);
  }
  .phase-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--pc, #00e5ff); box-shadow: 0 0 8px var(--pc, #00e5ff); flex-shrink: 0; }
  .phase-hint { color: rgba(148, 182, 226, 0.48); }

  /* Spotlight with manual steppers */
  .spotlight {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 14px;
    border-radius: 13px;
    background: rgba(8, 13, 22, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.14);
  }
  .spot-label { font-size: 7.5px; letter-spacing: 0.2em; color: var(--acc-soft); flex-shrink: 0; }
  .spot-prompt { font: inherit; font-size: 12px; color: var(--sc-azure-83); background: transparent; border: none; cursor: pointer; text-align: left; flex: 1; transition: color 0.2s; }
  .spot-prompt:hover { color: var(--acc-soft); }
  .spot-controls { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
  .spot-dots { display: flex; align-items: center; gap: 4px; }
  .spot-dot { width: 4px; height: 4px; border-radius: 999px; background: rgba(122, 160, 210, 0.24); transition: width 0.25s ease, background 0.25s ease; }
  .spot-dot.lit { width: 12px; background: var(--harmos); }
  .spot-nav { display: flex; gap: 4px; }
  .spot-step {
    width: 22px;
    height: 22px;
    border-radius: 6px;
    border: 1px solid rgba(122, 160, 210, 0.2);
    background: rgba(3, 6, 11, 0.75);
    color: var(--info-soft);
    cursor: pointer;
    display: grid;
    place-items: center;
    font-size: 12px;
    line-height: 1;
    transition: border-color 0.2s, color 0.2s;
  }
  .spot-step:hover { border-color: var(--harmos); color: var(--acc-soft); }

  /* Verdict Stage */
  .stage { display: flex; flex-direction: column; gap: 14px; }
  .refusal-note {
    border-radius: 16px;
    padding: 18px 20px;
    border: 1px solid rgba(239, 68, 68, 0.38);
    border-left: 3px solid var(--bad);
    background: linear-gradient(160deg, rgba(32, 12, 15, 0.72), rgba(6, 10, 17, 0.94));
  }
  .refusal-note h3 { font-size: 13px; letter-spacing: 0.11em; color: var(--bad-pale); margin: 0 0 6px; }
  .refusal-note p { font-size: 12.5px; line-height: 1.55; color: var(--sc-azure-84-2); margin: 0; }
  .retry-btn { margin-top: 12px; font: inherit; font-size: 9px; letter-spacing: 0.15em; color: var(--acc-soft); background: rgba(0, 229, 255, 0.1); border: 1px solid rgba(0, 229, 255, 0.42); border-radius: 8px; padding: 8px 14px; cursor: pointer; }

  /* Personal History Rail */
  .history-rail {
    border-radius: 16px;
    background: rgba(8, 13, 22, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.14);
    padding: 8px 16px 12px;
  }
  .rail-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 6px 0; }
  .rail-toggle { display: inline-flex; align-items: center; gap: 8px; font: inherit; font-size: 9px; letter-spacing: 0.17em; color: var(--sc-azure-83); background: transparent; border: none; cursor: pointer; }
  .rail-chev { transition: transform 0.2s ease; color: var(--harmos); }
  .rail-chev.turned { transform: rotate(90deg); }
  .rail-count { font-size: 8px; font-weight: 700; color: var(--bg-abyss); background: var(--harmos); border-radius: 999px; padding: 1px 7px; }
  .rail-hint { font-size: 7.5px; letter-spacing: 0.14em; color: rgba(148, 182, 226, 0.48); }
  .rail-anon { padding: 10px 2px; }
  .rail-anon p { font-size: 12px; line-height: 1.55; color: var(--sc-slate-65); margin: 0 0 10px; }
  .rail-cta { font-size: 9px; letter-spacing: 0.15em; color: var(--warn-hi); text-decoration: none; border: 1px solid rgba(245, 158, 11, 0.42); background: rgba(245, 158, 11, 0.07); border-radius: 8px; padding: 8px 14px; display: inline-block; }
  .rail-loading { display: flex; gap: 6px; padding: 12px 2px; }
  .load-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--harmos); opacity: 0.7; }
  .rail-error { font-size: 11px; color: var(--bad-pale); margin: 8px 0; }
  .rail-empty { font-size: 12px; color: rgba(148, 182, 226, 0.5); margin: 8px 0; }
  .rail-list { list-style: none; margin: 6px 0 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
  .rail-row {
    --rc: var(--harmos);
    width: 100%;
    display: flex;
    align-items: center;
    gap: 10px;
    font: inherit;
    text-align: left;
    background: rgba(3, 6, 11, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.12);
    border-left: 2px solid var(--rc);
    border-radius: 10px;
    padding: 9px 12px;
    cursor: pointer;
    transition: border-color 0.2s ease, transform 0.2s ease;
  }
  .rail-row:hover { border-color: var(--rc); transform: translateX(3px); }
  .row-glyph { font-size: 14px; flex-shrink: 0; }
  .row-q { flex: 1; font-size: 12px; color: var(--sc-azure-85); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .row-domain { font-size: 7.5px; letter-spacing: 0.14em; color: rgba(148, 182, 226, 0.6); padding: 2px 7px; border-radius: 5px; border: 1px solid rgba(122, 160, 210, 0.14); flex-shrink: 0; }
  .rail-more { margin-top: 8px; width: 100%; font: inherit; font-size: 8.5px; letter-spacing: 0.15em; color: var(--sc-azure-68); background: transparent; border: 1px solid rgba(122, 160, 210, 0.22); border-radius: 9px; padding: 8px; cursor: pointer; }

  /* ── Architectural Footer ────────────────────────────────── */
  .ak-foot { width: 100%; max-width: 1320px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-top: 10px; border-top: 1px solid rgba(122,160,210,0.1); }
  .ak-foot-line { font-size: 8px; letter-spacing: 0.2em; color: rgba(122,160,210,0.45); }
  .ak-verify-link { font: inherit; font-size: 8.5px; letter-spacing: 0.18em; color: var(--viz-6); background: transparent; border: 1px solid rgba(122,160,210,0.28); border-radius: 999px; padding: 5px 13px; cursor: pointer; transition: border-color 0.2s, color 0.2s; }
  .ak-verify-link:hover { border-color: rgba(103,232,249,0.55); color: var(--acc-soft); }

  /* ── Four-Verdict Doctrine Modal ─────────────────────────── */
  .legend-veil { position: fixed; inset: 0; background: rgba(2, 4, 7, 0.8); backdrop-filter: blur(8px); z-index: 90; }
  .legend-pop {
    position: fixed;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: min(580px, 92vw);
    max-height: 84vh;
    overflow-y: auto;
    z-index: 91;
    border-radius: 22px;
    padding: 24px 26px;
    background: linear-gradient(168deg, rgba(13, 21, 34, 0.96), rgba(4, 8, 14, 0.99));
    border: 1px solid rgba(103, 232, 249, 0.3);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14), 0 32px 84px rgba(0, 0, 0, 0.75);
  }
  .legend-head { display: flex; align-items: center; justify-content: space-between; padding-bottom: 12px; margin-bottom: 16px; border-bottom: 1px solid rgba(122, 160, 210, 0.14); }
  .legend-head h2 { font-size: 15px; letter-spacing: 0.11em; margin: 0; color: var(--acc-soft); }
  .legend-close { width: 30px; height: 30px; display: grid; place-items: center; border-radius: 8px; font: inherit; font-size: 20px; line-height: 1; color: var(--sc-azure-68); background: rgba(6, 11, 18, 0.75); border: 1px solid rgba(122, 160, 210, 0.22); cursor: pointer; }
  .legend-close:hover { color: var(--bad-pale); }
  .legend-body { display: flex; flex-direction: column; gap: 12px; }
  .legend-row { --lc: var(--acc-soft); display: flex; gap: 14px; align-items: flex-start; padding: 13px 15px; border-radius: 13px; background: rgba(4, 8, 14, 0.78); border: 1px solid color-mix(in srgb, var(--lc) 26%, rgba(122, 160, 210, 0.14)); border-left: 3px solid var(--lc); }
  .legend-glyph { font-size: 22px; flex-shrink: 0; }
  .legend-words strong { font-size: 12.5px; letter-spacing: 0.06em; }
  .legend-headline { font-size: 12px; color: var(--sc-azure-87); margin: 4px 0 0; line-height: 1.52; }
  .legend-detail { font-size: 11px; color: var(--sc-slate-67); margin: 6px 0 0; line-height: 1.55; }
  .legend-simple { font-size: 11px; font-style: italic; color: var(--viz-6); margin: 6px 0 0; }
  .legend-law { font-size: 11px; line-height: 1.62; color: rgba(148, 182, 226, 0.66); border-top: 1px solid rgba(122, 160, 210, 0.12); padding-top: 14px; margin: 4px 0 0; }

  @media (max-width: 980px) {
    .ak-stage { grid-template-columns: 1fr; gap: 22px; }
    .wb-intro { text-align: center; align-items: center; }
  }
  @media (max-width: 560px) {
    .ak-top { flex-wrap: wrap; }
    .ak-subbrand, .door-chip, .spot-dots { display: none; }
    .doctrine-strip, .trust-grid { grid-template-columns: 1fr; }
    .spotlight { flex-wrap: wrap; }
    .ak-foot { flex-direction: column; align-items: flex-start; gap: 8px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .ak-grid-floor, .ak-drift i, .aperture-stage.scanning .iris-lens { animation: none; }
    .iris-blades-outer, .iris-blades-inner, .iris-lens { transition: none; }
  }

  .wtw-overlay { position: fixed; inset: 0; z-index: 9000; display: flex; justify-content: center; }
  .wtw-scrim { position: absolute; inset: 0; border: none; padding: 0; cursor: pointer;
    background: radial-gradient(80% 60% at 50% 0%, rgba(4,10,20,.72), rgba(2,6,14,.9));
    backdrop-filter: blur(7px); animation: wtw-fade .22s ease; }
  .wtw-scrim:focus-visible { outline: 2px solid var(--harmos); outline-offset: -4px; }
  @keyframes wtw-fade { from { opacity: 0; } to { opacity: 1; } }
  .wtw-panel { position: relative; width: min(1180px, 100%); height: 100%; overflow-y: auto; overscroll-behavior: contain;
    background: linear-gradient(180deg, rgba(6,12,22,.97), rgba(4,9,18,.99));
    border-left: 1px solid rgba(103,232,249,.16); border-right: 1px solid rgba(103,232,249,.16);
    box-shadow: 0 0 80px rgba(0,229,255,.1); animation: wtw-rise .3s cubic-bezier(.2,.7,.3,1); }
  @keyframes wtw-rise { from { opacity: 0; transform: translateY(18px); } to { opacity: 1; transform: none; } }
  .wtw-panel::-webkit-scrollbar { width: 10px; }
  .wtw-panel::-webkit-scrollbar-track { background: rgba(8,14,24,.7); }
  .wtw-panel::-webkit-scrollbar-thumb { background: linear-gradient(180deg, var(--sc-azure-39), var(--harmos)); border-radius: 999px;
    border: 2px solid rgba(8,14,24,.7); }
  .wtw-panel::-webkit-scrollbar-thumb:hover { background: linear-gradient(180deg, var(--acc-soft), var(--info-soft)); }
  .wtw-panel { scrollbar-width: thin; scrollbar-color: var(--harmos) rgba(8,14,24,.7); }
  @media (max-width: 860px) {
    .wtw-panel { border-left: none; border-right: none; }
  }
  @media (prefers-reduced-motion: reduce) {
    .wtw-scrim, .wtw-panel { animation-duration: .001ms; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  a:hover { text-decoration-thickness: 2px; text-underline-offset: 3px; }
</style>
