<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // AskHome — the Lane 2 front door (Ask screen 6/6 · #/ask)
  // ─────────────────────────────────────────────────────────────────────
  // The consumer's one page: a composer, the verdict card, the history
  // rail, and the legend overlay. Onboarding is merged INTO the page —
  // the first-visit hero explains the four verdicts in one breath and
  // then gets out of the way forever (dismissed flag in localStorage).
  //
  // PAGE MAP
  //   hero (first visit only)  — the four verdicts, one line each
  //   composer                 — textarea + privacy toggle + ASK button
  //   trust strip              — public aggregate stats, anonymous
  //   verdict stage            — VerdictStrip while awaiting; AnswerCard
  //                              when the card lands
  //   history rail             — the herald's own ledger, lazy-loaded
  //   legend overlay           — the served doctrine copy
  //
  // NEW MOTIF (deck-clean): THE SPECTRUM APERTURE — three concentric
  // rounded-rect rings behind the composer that sit closed at rest
  // and DILATE on submit (open outward, fade, reset), like a shutter
  // opening to take a reading. The deck has orbitals and radars; an
  // aperture is a camera's honesty — it opens, it captures, it closes.
  // Supporting ambience: TRUST DUST — a sparse canvas of slow-rising
  // proof-cyan motes behind everything, 18 particles max, paused when
  // the tab hides or the user prefers-reduced-motion.
  //
  // HONESTY CONTRACT: no mock layer. Awaiting shows the honest stage
  // line (awaitLine). A failure shows the phase reason. The history
  // rail for an anonymous visitor shows the sign-in nudge, not fake
  // rows.
  // ═════════════════════════════════════════════════════════════════════

  import { onMount } from "svelte";
  import {
    activeDoor, askBoot, awaitLine, closeEvidence, closeLegend,
    composer, DOMAIN_FACES, history, loadHistory, loadQuery,
    openHistory, openLegend, overlays, PHASE_FACES,
    pipeline, rateLabel, resetCardActions, resetPipeline, setLevel,
    setPrivacy, submitDraft, trustStrip, VERDICT_FACES,
  } from "../../lib/ask.svelte";
  import AnswerCard from "./AnswerCard.svelte";
  import EvidenceDrawer from "./EvidenceDrawer.svelte";
  import VerdictStrip from "./VerdictStrip.svelte";

  // ── boot ──────────────────────────────────────────────────────────
  onMount(() => {
    askBoot();
    startDust();
    startPromptRotation();
    return () => { stopDust(); stopPromptRotation(); };
  });

  // ── the first-visit hero — dismissed once, gone forever ───────────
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

  // ── THE PRISM GATE — the composer's instrument ────────────────────
  // The question enters as a single beam. While you type, the prism
  // splits it into four spectral shards — one per verdict color —
  // because every question is being decomposed before it is answered.
  // On submit the shards collapse into one white beam that fires
  // straight down into the verdict stage. (Replaces the spectrum
  // aperture; the deck has never had a prism.)
  let beamFire = $state(false);
  const shardsLive = $derived(composer.draft.trim().length > 0);

  function fireBeam(): void {
    beamFire = true;
    setTimeout(() => (beamFire = false), 1500);
  }

  // ── trust dust — the ambient canvas ───────────────────────────────
  let dustCanvas: HTMLCanvasElement | null = $state(null);
  let dustRaf = 0;
  let dustTimer: ReturnType<typeof setInterval> | null = null;

  interface Mote {
    x: number; y: number; r: number;
    vy: number; drift: number; phase: number;
  }

  const motes: Mote[] = [];

  function startDust(): void {
    if (typeof window === "undefined") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;   // the dust simply never starts — stillness is honest
    }
    const canvas = dustCanvas;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const resize = () => {
      canvas.width = canvas.clientWidth * devicePixelRatio;
      canvas.height = canvas.clientHeight * devicePixelRatio;
    };
    resize();
    window.addEventListener("resize", resize);

    if (motes.length === 0) {
      for (let i = 0; i < 18; i++) {
        motes.push({
          x: Math.random(), y: Math.random(),
          r: 0.7 + Math.random() * 1.6,
          vy: 0.00016 + Math.random() * 0.0004,
          drift: (Math.random() - 0.5) * 0.00012,
          phase: Math.random() * Math.PI * 2,
        });
      }
    }

    let t = 0;
    const tick = () => {
      if (document.hidden) {
        dustRaf = requestAnimationFrame(tick);
        return;   // paused while hidden — no wasted watts
      }
      t += 0.008;
      const w = canvas.width, h = canvas.height;
      ctx.clearRect(0, 0, w, h);
      for (const m of motes) {
        m.y -= m.vy;
        m.x += m.drift + Math.sin(t + m.phase) * 0.00018;
        if (m.y < -0.02) { m.y = 1.02; m.x = Math.random(); }
        if (m.x < -0.02) m.x = 1.02;
        if (m.x > 1.02) m.x = -0.02;
        const twinkle = 0.35 + 0.3 * Math.sin(t * 1.7 + m.phase);
        ctx.beginPath();
        ctx.arc(m.x * w, m.y * h, m.r * devicePixelRatio, 0,
          Math.PI * 2);
        ctx.fillStyle = `rgba(74, 239, 247, ${twinkle * 0.5})`;
        ctx.fill();
      }
      dustRaf = requestAnimationFrame(tick);
    };
    dustRaf = requestAnimationFrame(tick);

    dustTimer = null;
  }

  function stopDust(): void {
    if (dustRaf) cancelAnimationFrame(dustRaf);
    if (dustTimer) clearInterval(dustTimer);
  }

  // ── the composer ──────────────────────────────────────────────────
  let textareaEl: HTMLTextAreaElement | null = $state(null);

  const draftLen = $derived(composer.draft.trim().length);
  const canAsk = $derived(
    draftLen >= 3 && draftLen <= 4000 &&
    pipeline.phase !== "awaiting" && pipeline.phase !== "validating",
  );
  const phaseFace = $derived(PHASE_FACES[pipeline.phase]);
  const stageLine = $derived(awaitLine(pipeline.elapsedMs));
  const door = $derived(activeDoor());

  async function ask(): Promise<void> {
    if (!canAsk) return;
    resetCardActions();
    fireBeam();
    await submitDraft();
  }

  function onComposerKey(e: KeyboardEvent): void {
    // ⌘/Ctrl+Enter asks. Plain Enter makes a newline — a question is
    // prose, not a chat line.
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

  // ── example prompts — twelve, with a rotating spotlight ───────────
  // The grid shows them all; the spotlight under the composer cycles
  // one every 6 seconds (paused on hover and under reduced motion) so
  // the page teaches the breadth of checkable questions on its own.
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
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;   // the spotlight stays still — stillness is honest
    }
    promptTimer = setInterval(() => {
      if (!promptHover) promptIdx = (promptIdx + 1) % EXAMPLES.length;
    }, 6000);
  }

  function stopPromptRotation(): void {
    if (promptTimer) clearInterval(promptTimer);
  }

  function useExample(q: string): void {
    composer.draft = q;
    dismissHero();
    textareaEl?.focus();
  }

  // ── history rail ──────────────────────────────────────────────────
  const doorLabel = $derived(
    door === "machine" ? "API KEY"
    : door === "herald" ? "HERALD"
    : "ANONYMOUS",
  );
</script>

<div class="ask-home">
  <!-- ── trust dust — the ambient canvas, behind everything ────────── -->
  <canvas class="dust" bind:this={dustCanvas} aria-hidden="true"></canvas>

  <!-- ── the masthead ──────────────────────────────────────────────── -->
  <header class="masthead">
    <div class="mast-left">
      <span class="mast-mark" aria-hidden="true">◈</span>
      <div class="mast-words">
        <h1>ASK HARMOS</h1>
        <span class="mast-sub">every answer, verdict first</span>
      </div>
    </div>
    <div class="mast-right">
      <span class="door-chip" title="How your requests are authenticated">
        {doorLabel}
      </span>
      <button class="mast-legend" onclick={openLegend}>
        WHAT THE VERDICTS MEAN
      </button>
    </div>
  </header>

  <!-- ── the first-visit hero ──────────────────────────────────────── -->
  {#if heroVisible}
    <section class="hero glass-2" aria-label="Welcome">
      <p class="hero-lede">
        Ask anything. The answer comes back with one of four verdicts —
        and the receipt to prove it.
      </p>
      <ul class="hero-verdicts">
        {#each Object.entries(OFFLINE_LEGEND) as [key, entry]}
          <li class="hero-verdict">
            <span class="hv-glyph"
                  style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
              {VERDICT_FACES[key]?.glyph ?? "◌"}
            </span>
            <div class="hv-words">
              <strong style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
                {entry.label}
              </strong>
              <span>{entry.headline}</span>
            </div>
          </li>
        {/each}
      </ul>
      <div class="hero-examples">
        <span class="examples-label">TRY ONE</span>
        {#each EXAMPLES as q}
          <button class="example-chip" onclick={() => useExample(q)}>
            {q}
          </button>
        {/each}
      </div>
      <button class="hero-dismiss" onclick={dismissHero}>
        GOT IT
      </button>
    </section>
  {/if}

  <!-- ── the composer ──────────────────────────────────────────────── -->
  <section class="composer-shell" aria-label="Ask">
    <!-- the prism gate — decomposition made visible -->
    <div class="prism" class:shards={shardsLive} class:fire={beamFire}
         aria-hidden="true">
      <svg viewBox="0 0 200 128" class="prism-svg">
        <!-- the entering beam: your question, unexamined -->
        <line x1="100" y1="0" x2="100" y2="16" class="beam-in" />
        <!-- the crystal -->
        <path d="M100 16 L166 108 L34 108 Z" class="prism-face" />
        <path d="M100 16 L100 108 M100 16 L67 108 M100 16 L133 108"
              class="prism-facets" />
        <!-- the settled beam: fires on submit, straight into the stage -->
        <line x1="100" y1="108" x2="100" y2="128" class="beam-out" />
      </svg>
      <!-- the four spectral shards — one per verdict color -->
      <span class="shard sh-use"></span>
      <span class="shard sh-check"></span>
      <span class="shard sh-dnu"></span>
      <span class="shard sh-unk"></span>
    </div>

    <div class="composer glass-2">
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

      <div class="composer-foot">
        <div class="composer-toggles">
          <button
            class="toggle"
            class:on={composer.privacy === "zero"}
            onclick={() =>
              setPrivacy(composer.privacy === "zero" ? "retain" : "zero")}
            title="Zero-retention: this query is never cached or stored"
          >
            {composer.privacy === "zero" ? "◉ ZERO-RETENTION" : "○ RETAIN"}
          </button>
          <button
            class="toggle"
            class:on={composer.level !== "l1"}
            onclick={() => setLevel(composer.level === "l1" ? "l2" : "l1")}
            title="L2 = deeper check (slower). L1 is the default."
          >
            {composer.level.toUpperCase()}
          </button>
        </div>

        <span class="char-count" class:hot={draftLen > 3600}>
          {draftLen}/4000
        </span>

        <div class="composer-actions">
          {#if pipeline.card || pipeline.phase !== "idle"}
            <button class="clear-btn" onclick={clearAll}>CLEAR</button>
          {/if}
          <button
            class="ask-btn"
            onclick={() => void ask()}
            disabled={!canAsk}
          >
            {pipeline.phase === "awaiting" ? "VERIFYING…" : "ASK"}
          </button>
        </div>
      </div>

      <!-- the phase line — honest stage names, never a fake bar -->
      <div class="phase-line" role="status" aria-live="polite">
        {#if pipeline.phase === "awaiting"}
          <span class="phase-dot" style="--pc: var(--proof)"></span>
          <span>{stageLine} · {(pipeline.elapsedMs / 1000).toFixed(1)}s</span>
        {:else if pipeline.phase !== "idle"}
          <span class="phase-dot" style="--pc: var(--{phaseFace.token})">
          </span>
          <span>
            {phaseFace.chip}
            {#if pipeline.phaseReason}· {pipeline.phaseReason}{/if}
          </span>
        {:else}
          <span class="phase-hint">
            ⌘↵ to ask · evidence-checked answers only
          </span>
        {/if}
      </div>
    </div>

    <!-- the rotating spotlight — twelve teaching prompts, one at a time -->
    <div class="spotlight" role="group" aria-label="Example questions"
         onmouseenter={() => (promptHover = true)}
         onmouseleave={() => (promptHover = false)}>
      <span class="spot-label">TRY ASKING</span>
      {#key promptIdx}
        <button class="spot-prompt" onclick={() => useExample(EXAMPLES[promptIdx])}>
          {EXAMPLES[promptIdx]}
        </button>
      {/key}
      <span class="spot-dots" aria-hidden="true">
        {#each EXAMPLES as _, i}
          <i class="spot-dot" class:lit={i === promptIdx}></i>
        {/each}
      </span>
    </div>
  </section>

  <!-- ── the trust strip — public aggregate, impersonal ────────────── -->
  {#if trustStrip.stats}
    <section class="trust-strip" aria-label="Public trust statistics">
      <span class="t-stat">
        <strong>{(trustStrip.stats.verifications_sealed ?? 0).toLocaleString()}</strong>
        verifications sealed
      </span>
      <span class="t-stat">
        <strong>{rateLabel(trustStrip.stats.abstention_rate)}</strong>
        honest UNKNOWNs
      </span>
      <span class="t-stat">
        <strong>{rateLabel(trustStrip.stats.cache_hit_share)}</strong>
        served from sealed cache
      </span>
      <span class="t-stat">
        <strong>{(trustStrip.stats.appeals_overturned ?? 0).toLocaleString()}</strong>
        verdicts overturned
      </span>
    </section>
  {:else if trustStrip.failed}
    <!-- the honest chip: when the counters cannot be served, the page
         says so in the strip's own place — never an estimated number -->
    <section class="trust-strip trust-strip--offline" aria-label="Trust statistics unavailable">
      <span class="t-off">
        <span class="t-off-dot" aria-hidden="true"></span>
        TRUST COUNTERS OFFLINE — the gateway did not answer; nothing here is estimated
      </span>
    </section>
  {/if}

  <!-- ── the verdict stage ─────────────────────────────────────────── -->
  <section class="stage" aria-label="Verdict">
    {#if pipeline.card}
      <AnswerCard card={pipeline.card} phase={pipeline.phase}
                  onOpenLegend={openLegend} />
    {:else if pipeline.phase === "awaiting" || pipeline.phase === "validating"}
      <VerdictStrip card={null} phase={pipeline.phase}
                    onOpenLegend={openLegend} />
    {:else if pipeline.phase === "refused"}
      <div class="refusal-note glass-2" role="alert">
        <h3>QUESTION REFUSED</h3>
        <p>{pipeline.phaseReason}</p>
      </div>
    {:else if pipeline.phase === "failed"}
      <div class="refusal-note glass-2" role="alert">
        <h3>GATEWAY UNREACHABLE</h3>
        <p>{pipeline.phaseReason || "The gateway did not answer."}</p>
        <button class="retry-btn" onclick={() => void ask()}>
          TRY AGAIN
        </button>
      </div>
    {/if}
  </section>

  <!-- ── the history rail ──────────────────────────────────────────── -->
  <section class="history-rail" aria-label="Your history">
    <header class="rail-head">
      <button class="rail-toggle" onclick={openHistory}
              aria-expanded={history.opened}>
        <span class="rail-chev" class:turned={history.opened}>▸</span>
        YOUR LEDGER
        {#if history.total > 0}
          <span class="rail-count">{history.total}</span>
        {/if}
      </button>
      <span class="rail-hint">
        {door === "anonymous" ? "sign in to keep one" : "your queries, sealed"}
      </span>
    </header>

    {#if history.opened}
      {#if door === "anonymous"}
        <div class="rail-anon">
          <p>
            Anonymous asks are answered in full but never kept. Enter
            the Bazar to mint a herald and your ledger starts writing.
          </p>
          <a class="rail-cta" href="#/bazar">ENTER THE BAZAR →</a>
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
        <p class="rail-empty">Nothing asked yet. This page is waiting.</p>
      {:else}
        <ul class="rail-list">
          {#each history.rows as row}
            <li>
              <button
                class="rail-row"
                onclick={() => void loadQuery(row.query_id)}
                title={row.question}
              >
                <span class="row-glyph"
                      style="color: var(--{VERDICT_FACES[row.verdict_state]?.token ?? 'proof'})">
                  {VERDICT_FACES[row.verdict_state]?.glyph ?? "◌"}
                </span>
                <span class="row-q">{row.question}</span>
                <span class="row-domain">
                  {DOMAIN_FACES[row.domain] ?? row.domain.toUpperCase()}
                </span>
              </button>
            </li>
          {/each}
        </ul>
        {#if history.rows.length < history.total}
          <button class="rail-more"
                  onclick={() => void loadHistory(30, history.rows.length)}
                  disabled={history.loading}>
            {history.loading ? "LOADING…" : "LOAD MORE"}
          </button>
        {/if}
      {/if}
    {/if}
  </section>

  <!-- ── the legend overlay ────────────────────────────────────────── -->
  {#if legend.opened}
    <div class="legend-veil" onclick={closeLegend} role="presentation">
    </div>
    <div class="legend-pop glass-3" role="dialog"
         aria-label="What the verdicts mean">
      <header class="legend-head">
        <h2>THE FOUR VERDICTS</h2>
        <button class="legend-close" onclick={closeLegend}
                aria-label="Close">×</button>
      </header>
      <div class="legend-body">
        {#each Object.entries(legendEntries()) as [key, entry]}
          <div class="legend-row">
            <span class="legend-glyph"
                  style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
              {VERDICT_FACES[key]?.glyph ?? "◌"}
            </span>
            <div class="legend-words">
              <strong style="color: var(--{VERDICT_FACES[key]?.token ?? 'proof'})">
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
          No percentages. No half-greens. A verdict HARMOS cannot
          support is a verdict HARMOS does not give.
        </p>
      </div>
    </div>
  {/if}

  <!-- ── the evidence drawer ───────────────────────────────────────── -->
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
  import { legend } from "../../lib/ask.svelte";
  import { OFFLINE_LEGEND } from "../../lib/ask.svelte";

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

<style>
  /* ═══ THE VERDICT ORACLE — Flagship Optical Instrument Stylesheet ═══ */
  @property --oracle-angle {
    syntax: "<angle>";
    initial-value: 0deg;
    inherits: false;
  }

  .ask-home {
    position: relative;
    min-height: 100vh;
    width: 100%;
    max-width: 1060px;
    margin: 0 auto;
    padding: clamp(16px, 2.8vh, 28px) clamp(16px, 3.8vw, 44px) 64px;
    display: flex;
    flex-direction: column;
    gap: clamp(16px, 2.4vh, 24px);
    color: #e8ecf1;
    z-index: 0;
  }

  .dust {
    position: fixed;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: -1;
  }

  /* Deep void aurora field */
  .ask-home::before {
    content: "";
    position: fixed;
    inset: -20%;
    z-index: -3;
    pointer-events: none;
    filter: blur(95px);
    background:
      radial-gradient(38% 30% at 18% 18%, rgba(0, 229, 255, 0.12), transparent 70%),
      radial-gradient(34% 28% at 84% 24%, rgba(168, 85, 247, 0.10), transparent 70%),
      radial-gradient(42% 32% at 50% 94%, rgba(245, 158, 11, 0.06), transparent 70%);
  }

  /* Perspective cyber-grid substrate floor — continuous with Threshold */
  .ask-home::after {
    content: "";
    position: fixed;
    left: -20%;
    right: -20%;
    bottom: -6%;
    height: 44vh;
    pointer-events: none;
    z-index: -2;
    transform: perspective(340px) rotateX(62deg);
    transform-origin: bottom;
    background:
      linear-gradient(rgba(0, 229, 255, 0.048) 1px, transparent 1px) 0 0 / 100% 34px,
      linear-gradient(90deg, rgba(0, 229, 255, 0.048) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.92), transparent 85%);
    -webkit-mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.92), transparent 85%);
    animation: oracle-floor 7s linear infinite;
  }

  @keyframes oracle-floor { to { background-position: 0 34px, 0 0; } }
  @keyframes oracle-orbit { to { --oracle-angle: 360deg; } }
  @keyframes ghost-in { 0% { opacity: 0; filter: blur(13px); transform: translateY(9px); } 60% { opacity: .72; filter: blur(4px); } 100% { opacity: 1; filter: blur(0); transform: none; } }
  @keyframes sheen { to { background-position: 220% 0; } }
  @keyframes breathe { 0%, 100% { opacity: .55; } 50% { opacity: 1; } }

  /* ── optical HUD masthead ── */
  .masthead {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 12px 18px;
    border-radius: 16px;
    background: linear-gradient(165deg, rgba(13, 21, 34, 0.8), rgba(5, 9, 15, 0.95));
    border: 1px solid rgba(103, 232, 249, 0.2);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.1), 0 14px 36px rgba(0, 0, 0, 0.48);
    backdrop-filter: blur(16px);
    animation: ghost-in .85s cubic-bezier(.2, .7, .1, 1) both;
  }

  .mast-left {
    display: flex;
    align-items: center;
    gap: 13px;
    min-width: 0;
  }

  .mast-mark {
    width: 38px;
    height: 38px;
    display: grid;
    place-items: center;
    border-radius: 11px;
    font-size: 19px;
    color: #4aeff7;
    background: radial-gradient(circle, rgba(74, 239, 247, 0.18), rgba(4, 9, 16, 0.94));
    border: 1px solid rgba(74, 239, 247, 0.38);
    box-shadow: 0 0 22px rgba(74, 239, 247, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.16);
    animation: breathe 3s ease-in-out infinite;
    flex-shrink: 0;
  }

  .mast-words h1 {
    font-family: 'Orbitron', sans-serif;
    font-size: 17px;
    font-weight: 700;
    letter-spacing: .09em;
    margin: 0;
    background: linear-gradient(92deg, #67e8f9, #00e5ff, #a855f7, #67e8f9);
    background-size: 220% 100%;
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: sheen 8s linear infinite;
  }

  .mast-sub {
    display: block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    letter-spacing: .24em;
    color: rgba(148, 182, 226, 0.56);
    margin-top: 2px;
  }

  .mast-right {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .door-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    letter-spacing: .18em;
    color: #4ade80;
    border: 1px solid rgba(34, 197, 94, 0.34);
    background: rgba(34, 197, 94, 0.08);
    border-radius: 999px;
    padding: 5px 11px;
  }

  .door-chip::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #22c55e;
    box-shadow: 0 0 8px #22c55e;
  }

  .mast-legend {
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px;
    letter-spacing: .16em;
    color: #93c5fd;
    background: rgba(8, 14, 24, 0.76);
    border: 1px solid rgba(103, 232, 249, 0.3);
    border-radius: 999px;
    padding: 6px 13px;
    cursor: pointer;
    transition: border-color .2s, color .2s, box-shadow .2s, transform .2s;
  }

  .mast-legend:hover, .mast-legend:focus-visible {
    outline: none;
    border-color: #4aeff7;
    color: #4aeff7;
    box-shadow: 0 0 18px rgba(74, 239, 247, 0.24);
    transform: translateY(-1px);
  }

  /* ── first-visit oracle primer chamber ── */
  .hero {
    position: relative;
    border-radius: 20px;
    padding: 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    background:
      /* Viewfinder corner brackets */
      linear-gradient(#67e8f9, #67e8f9) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(#67e8f9, #67e8f9) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(#67e8f9, #67e8f9) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(#67e8f9, #67e8f9) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(#67e8f9, #67e8f9) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(#67e8f9, #67e8f9) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(#67e8f9, #67e8f9) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(#67e8f9, #67e8f9) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(65% 55% at 12% 10%, rgba(0, 229, 255, 0.09), transparent 70%),
      linear-gradient(165deg, rgba(13, 21, 34, 0.8), rgba(5, 9, 15, 0.95));
    border: 1px solid rgba(103, 232, 249, 0.22);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.09), 0 18px 46px rgba(0, 0, 0, 0.45);
    backdrop-filter: blur(16px);
    animation: ghost-in .95s cubic-bezier(.2, .7, .1, 1) .08s both;
  }

  .hero-lede {
    font-size: 14.5px;
    line-height: 1.62;
    color: #d2ddeb;
    margin: 0;
    max-width: 64ch;
  }

  .hero-verdicts {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 11px;
  }

  .hero-verdict {
    --vc: #67e8f9;
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 13px 15px;
    border-radius: 13px;
    background: linear-gradient(135deg, color-mix(in srgb, var(--vc) 7%, rgba(4, 8, 14, 0.78)), rgba(4, 8, 14, 0.82));
    border: 1px solid color-mix(in srgb, var(--vc) 24%, rgba(122, 160, 210, 0.14));
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    transition: border-color .25s ease, transform .25s ease, box-shadow .25s ease;
  }

  .hero-verdict:nth-child(1) { --vc: var(--use); }
  .hero-verdict:nth-child(2) { --vc: var(--check); }
  .hero-verdict:nth-child(3) { --vc: var(--dnu); }
  .hero-verdict:nth-child(4) { --vc: var(--unk); }

  .hero-verdict:hover {
    border-color: var(--vc);
    transform: translateY(-2px);
    box-shadow: 0 8px 22px color-mix(in srgb, var(--vc) 18%, transparent);
  }

  .hv-glyph {
    font-size: 20px;
    line-height: 1.1;
    filter: drop-shadow(0 0 8px currentColor);
    flex-shrink: 0;
  }

  .hv-words {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .hv-words strong {
    font-family: 'Orbitron', sans-serif;
    font-size: 11.5px;
    letter-spacing: .07em;
  }

  .hv-words span {
    font-size: 11.5px;
    line-height: 1.48;
    color: #9aa9bc;
  }

  .hero-examples {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .examples-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    letter-spacing: .22em;
    color: rgba(148, 182, 226, 0.56);
    margin-right: 4px;
  }

  .example-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font: inherit;
    font-size: 11.5px;
    color: #b8c6d8;
    background: rgba(5, 10, 17, 0.8);
    border: 1px solid rgba(122, 160, 210, 0.18);
    border-radius: 999px;
    padding: 7px 14px;
    cursor: pointer;
    transition: border-color .2s, color .2s, transform .2s, box-shadow .2s;
    text-align: left;
  }

  .example-chip::before {
    content: "◈";
    font-size: 9px;
    color: #4aeff7;
    opacity: 0.75;
  }

  .example-chip:hover, .example-chip:focus-visible {
    outline: none;
    border-color: rgba(74, 239, 247, 0.55);
    color: #67e8f9;
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(0, 229, 255, 0.16);
  }

  .hero-dismiss {
    align-self: flex-start;
    font: inherit;
    font-family: 'Orbitron', sans-serif;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: .18em;
    color: #031018;
    background: linear-gradient(90deg, #67e8f9, #00e5ff);
    border: none;
    border-radius: 10px;
    padding: 11px 24px;
    cursor: pointer;
    box-shadow: 0 6px 24px rgba(74, 239, 247, 0.34);
    transition: transform .2s, box-shadow .2s, filter .2s;
  }

  .hero-dismiss:hover, .hero-dismiss:focus-visible {
    outline: none;
    transform: translateY(-2px);
    box-shadow: 0 10px 34px rgba(74, 239, 247, 0.52);
    filter: brightness(1.06);
  }

  /* ── spectral prism & question altar ── */
  .composer-shell {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 14px;
    animation: ghost-in .95s cubic-bezier(.2, .7, .1, 1) .16s both;
  }

  .prism {
    position: relative;
    width: 240px;
    height: 136px;
    display: grid;
    place-items: center;
  }

  /* Concentric spectrometer calibration aperture */
  .prism::before {
    content: "";
    position: absolute;
    width: 134px;
    height: 134px;
    border-radius: 50%;
    border: 1px dashed rgba(74, 239, 247, 0.22);
    background: radial-gradient(circle, rgba(74, 239, 247, 0.16), rgba(168, 85, 247, 0.06) 55%, transparent 74%);
    pointer-events: none;
    animation: oracle-spin 36s linear infinite;
  }

  @keyframes oracle-spin { to { transform: rotate(360deg); } }

  /* Calibrated optical bench baseline */
  .prism::after {
    content: "";
    position: absolute;
    bottom: 6px;
    left: 6%;
    right: 6%;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(74, 239, 247, 0.45), transparent);
    pointer-events: none;
  }

  .prism-svg {
    width: 200px;
    height: 128px;
    overflow: visible;
    position: relative;
    z-index: 1;
  }

  .prism-face {
    fill: rgba(74, 239, 247, 0.07);
    stroke: #4aeff7;
    stroke-width: 1.5;
    filter: drop-shadow(0 0 14px rgba(74, 239, 247, 0.45));
    transition: fill .35s ease, stroke .35s ease;
  }

  .prism-facets {
    stroke: rgba(103, 232, 249, 0.42);
    stroke-width: 1;
    fill: none;
  }

  .beam-in {
    stroke: #4aeff7;
    stroke-width: 2.1;
    stroke-dasharray: 4 4;
    animation: beam-flow 1s linear infinite;
  }

  .beam-out {
    stroke: #ffffff;
    stroke-width: 2.2;
    opacity: 0;
  }

  @keyframes beam-flow { to { stroke-dashoffset: -8; } }

  .prism.shards .prism-face {
    fill: rgba(74, 239, 247, 0.14);
    stroke: #a5f3fc;
  }

  .shard {
    position: absolute;
    left: 50%;
    top: 86px;
    width: 3px;
    height: 0;
    border-radius: 999px;
    opacity: 0;
    transform-origin: top center;
    box-shadow: 0 0 12px currentColor, 0 0 22px currentColor;
    transition: height .38s cubic-bezier(.2, .8, .2, 1), opacity .35s ease;
    z-index: 1;
  }

  .sh-use { color: var(--use); background: var(--use); transform: translateX(-50%) rotate(-32deg); }
  .sh-check { color: var(--check); background: var(--check); transform: translateX(-50%) rotate(-11deg); }
  .sh-dnu { color: var(--dnu); background: var(--dnu); transform: translateX(-50%) rotate(11deg); }
  .sh-unk { color: var(--unk); background: var(--unk); transform: translateX(-50%) rotate(32deg); }
  .prism.shards .shard { height: 34px; opacity: .94; }

  .prism.fire .shard { height: 0; opacity: 0; transition: height .25s, opacity .25s; }
  .prism.fire .beam-out { opacity: 1; animation: beam-fire 1.5s ease; }
  .prism.fire .prism-face { fill: rgba(255, 255, 255, 0.22); stroke: #ffffff; }
  @keyframes beam-fire { 0% { stroke-width: 2; opacity: 1; } 30% { stroke-width: 6; opacity: 1; } 100% { stroke-width: 2; opacity: 0; } }

  /* Question Altar with Orbiting Conic Rim & Viewfinder Reticles */
  .composer {
    position: relative;
    width: 100%;
    border-radius: 22px;
    padding: 20px 22px 18px;
    display: flex;
    flex-direction: column;
    gap: 13px;
    background:
      /* Viewfinder corner brackets */
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.6), rgba(103, 232, 249, 0.6)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(85% 60% at 50% 0%, rgba(0, 229, 255, 0.09), transparent 70%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.86), rgba(5, 9, 15, 0.97));
    border: 1px solid rgba(103, 232, 249, 0.24);
    backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      inset 0 0 38px rgba(0, 0, 0, 0.4),
      0 20px 52px rgba(0, 0, 0, 0.5);
    transition: border-color .3s ease, box-shadow .3s ease;
  }

  @supports (background: paint(something)) or (--oracle-angle: 0deg) {
    .composer {
      border: 1px solid transparent;
      background:
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px 10px / 10px 1.5px no-repeat padding-box,
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px 10px / 1.5px 10px no-repeat padding-box,
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) 10px / 10px 1.5px no-repeat padding-box,
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) 10px / 1.5px 10px no-repeat padding-box,
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px calc(100% - 10px) / 10px 1.5px no-repeat padding-box,
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px calc(100% - 10px) / 1.5px 10px no-repeat padding-box,
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat padding-box,
        linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat padding-box,
        radial-gradient(85% 60% at 50% 0%, rgba(0, 229, 255, 0.09), transparent 70%) padding-box,
        linear-gradient(168deg, rgba(13, 21, 34, 0.88), rgba(5, 9, 15, 0.98)) padding-box,
        conic-gradient(from var(--oracle-angle), rgba(0, 229, 255, 0.52), rgba(168, 85, 247, 0.25), rgba(245, 158, 11, 0.2), rgba(103, 232, 249, 0.14), rgba(0, 229, 255, 0.52)) border-box;
      animation: oracle-orbit 11s linear infinite;
    }
  }

  .composer:focus-within {
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.16),
      0 22px 62px rgba(0, 229, 255, 0.18),
      0 18px 48px rgba(0, 0, 0, 0.55);
  }

  .composer-input {
    width: 100%;
    box-sizing: border-box;
    font: inherit;
    font-size: 16px;
    line-height: 1.58;
    color: #f4f8fc;
    background: rgba(2, 4, 8, 0.82);
    border: 1px solid rgba(122, 160, 210, 0.22);
    border-radius: 14px;
    padding: 16px 18px;
    resize: vertical;
    outline: none;
    transition: border-color .2s, box-shadow .2s;
  }

  .composer-input:focus {
    border-color: rgba(74, 239, 247, 0.65);
    box-shadow: 0 0 0 3px rgba(74, 239, 247, 0.12);
  }

  .composer-input::placeholder {
    color: rgba(148, 182, 226, 0.4);
  }

  .composer-foot {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }

  .composer-toggles {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }

  .toggle {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px;
    letter-spacing: .13em;
    color: #8898ac;
    background: rgba(4, 8, 14, 0.78);
    border: 1px solid rgba(122, 160, 210, 0.18);
    border-radius: 999px;
    padding: 7px 13px;
    cursor: pointer;
    transition: all .2s ease;
  }

  .toggle::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: rgba(122, 160, 210, 0.35);
    transition: background .2s, box-shadow .2s;
  }

  .toggle:hover, .toggle:focus-visible {
    outline: none;
    border-color: rgba(103, 232, 249, 0.42);
    color: #cfe2f7;
  }

  .toggle.on {
    color: #67e8f9;
    border-color: rgba(74, 239, 247, 0.55);
    background: rgba(74, 239, 247, 0.11);
    box-shadow: 0 0 16px rgba(74, 239, 247, 0.16);
  }

  .toggle.on::before {
    background: #4aeff7;
    box-shadow: 0 0 8px #4aeff7;
  }

  .char-count {
    font-family: 'JetBrains Mono', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 8px;
    letter-spacing: .12em;
    color: rgba(148, 182, 226, 0.55);
    padding: 4px 9px;
    border-radius: 6px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    background: rgba(2, 4, 8, 0.65);
    margin-left: auto;
  }

  .char-count.hot {
    color: #fbbf24;
    border-color: rgba(245, 158, 11, 0.42);
    background: rgba(245, 158, 11, 0.08);
  }

  .composer-actions {
    display: flex;
    gap: 9px;
    align-items: center;
  }

  .clear-btn {
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px;
    letter-spacing: .15em;
    color: #8aa8cf;
    background: rgba(6, 11, 18, 0.7);
    border: 1px solid rgba(122, 160, 210, 0.24);
    border-radius: 10px;
    padding: 11px 14px;
    cursor: pointer;
    transition: all .2s;
  }

  .clear-btn:hover, .clear-btn:focus-visible {
    outline: none;
    border-color: rgba(239, 68, 68, 0.5);
    color: #fca5a5;
  }

  .ask-btn {
    position: relative;
    overflow: hidden;
    font: inherit;
    font-family: 'Orbitron', sans-serif;
    font-size: 12.5px;
    font-weight: 700;
    letter-spacing: .2em;
    color: #031018;
    background: linear-gradient(90deg, #67e8f9, #00e5ff);
    border: none;
    border-radius: 11px;
    padding: 12px 28px;
    cursor: pointer;
    box-shadow: 0 8px 28px rgba(74, 239, 247, 0.36);
    transition: transform .2s, box-shadow .2s, opacity .2s, filter .2s;
  }

  .ask-btn::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(110deg, transparent 25%, rgba(255, 255, 255, 0.45) 50%, transparent 75%);
    transform: translateX(-120%);
    transition: transform .55s ease;
    pointer-events: none;
  }

  .ask-btn:hover:not(:disabled)::after {
    transform: translateX(120%);
  }

  .ask-btn:hover:not(:disabled), .ask-btn:focus-visible:not(:disabled) {
    outline: none;
    transform: translateY(-2px);
    box-shadow: 0 12px 42px rgba(74, 239, 247, 0.56);
    filter: brightness(1.06);
  }

  .ask-btn:disabled {
    opacity: .38;
    cursor: not-allowed;
    box-shadow: none;
  }

  /* Live Inference Telemetry Bar */
  .phase-line {
    display: flex;
    align-items: center;
    gap: 9px;
    min-height: 20px;
    padding-top: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.12);
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    letter-spacing: .08em;
    color: #b0c0d2;
  }

  .phase-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--pc, #4aeff7);
    box-shadow: 0 0 10px var(--pc, #4aeff7);
    animation: breathe 1.3s ease-in-out infinite;
    flex-shrink: 0;
  }

  .phase-hint {
    color: rgba(148, 182, 226, 0.54);
  }

  /* Rotating Oracle Prompt Spotlight */
  .spotlight {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    padding: 11px 16px;
    border-radius: 13px;
    background: linear-gradient(165deg, rgba(10, 17, 28, 0.72), rgba(4, 8, 14, 0.9));
    border: 1px solid rgba(122, 160, 210, 0.16);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
  }

  .spot-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    letter-spacing: .2em;
    color: #67e8f9;
    flex-shrink: 0;
  }

  .spot-label::before {
    content: "◈";
    font-size: 9px;
  }

  .spot-prompt {
    font: inherit;
    font-size: 12.5px;
    color: #cbd7e6;
    background: transparent;
    border: none;
    cursor: pointer;
    text-align: left;
    flex: 1;
    animation: ghost-in .6s ease both;
    transition: color .2s;
  }

  .spot-prompt:hover, .spot-prompt:focus-visible {
    outline: none;
    color: #67e8f9;
  }

  .spot-dots {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
  }

  .spot-dot {
    width: 5px;
    height: 5px;
    border-radius: 999px;
    background: rgba(122, 160, 210, 0.24);
    transition: width .3s ease, background .3s ease, box-shadow .3s ease;
  }

  .spot-dot.lit {
    width: 14px;
    background: #4aeff7;
    box-shadow: 0 0 8px #4aeff7;
  }

  /* ── segmented ledger trust strip ── */
  .trust-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 10px 0;
    justify-content: center;
    align-items: center;
    padding: 13px 16px;
    border-radius: 14px;
    background: linear-gradient(165deg, rgba(10, 17, 28, 0.68), rgba(4, 8, 14, 0.9));
    border: 1px solid rgba(122, 160, 210, 0.15);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    animation: ghost-in .95s ease .24s both;
  }

  .t-stat {
    font-size: 11.5px;
    color: #9aa9bc;
    display: inline-flex;
    align-items: baseline;
    gap: 7px;
    padding: 0 16px;
    border-right: 1px solid rgba(122, 160, 210, 0.14);
  }

  .t-stat:last-child {
    border-right: none;
  }

  .t-stat strong {
    font-family: 'Orbitron', sans-serif;
    font-variant-numeric: tabular-nums;
    font-size: 15px;
    color: #67e8f9;
    text-shadow: 0 0 14px rgba(0, 229, 255, 0.3);
  }

  .trust-strip--offline {
    justify-content: center;
  }

  .t-off {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px;
    letter-spacing: .12em;
    color: #fbbf24;
  }

  .t-off-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #f59e0b;
    box-shadow: 0 0 8px #f59e0b;
    animation: breathe 1.6s ease-in-out infinite;
  }

  /* ── verdict stage ── */
  .stage {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .refusal-note {
    border-radius: 18px;
    padding: 22px 24px;
    border: 1px solid rgba(239, 68, 68, 0.4);
    border-left: 3px solid #ef4444;
    background: linear-gradient(160deg, rgba(32, 12, 15, 0.74), rgba(6, 10, 17, 0.95));
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06), 0 16px 40px rgba(0, 0, 0, 0.45);
    animation: ghost-in .65s ease both;
  }

  .refusal-note h3 {
    font-family: 'Orbitron', sans-serif;
    font-size: 13.5px;
    letter-spacing: .11em;
    color: #fca5a5;
    margin: 0 0 8px;
  }

  .refusal-note p {
    font-size: 13px;
    line-height: 1.62;
    color: #cad5e2;
    margin: 0;
  }

  .retry-btn {
    margin-top: 14px;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    letter-spacing: .15em;
    color: #67e8f9;
    background: rgba(74, 239, 247, 0.1);
    border: 1px solid rgba(74, 239, 247, 0.44);
    border-radius: 9px;
    padding: 10px 18px;
    cursor: pointer;
    transition: all .2s;
  }

  .retry-btn:hover, .retry-btn:focus-visible {
    outline: none;
    background: rgba(74, 239, 247, 0.18);
    box-shadow: 0 0 18px rgba(74, 239, 247, 0.24);
  }

  /* ── sealed verdict ledger rail ── */
  .history-rail {
    border-radius: 16px;
    background: linear-gradient(165deg, rgba(10, 17, 28, 0.7), rgba(4, 8, 14, 0.92));
    border: 1px solid rgba(122, 160, 210, 0.15);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    padding: 8px 16px 14px;
  }

  .rail-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 8px 0;
  }

  .rail-toggle {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    letter-spacing: .17em;
    color: #c5d2e1;
    background: transparent;
    border: none;
    cursor: pointer;
  }

  .rail-chev {
    transition: transform .25s ease;
    color: #4aeff7;
  }

  .rail-chev.turned {
    transform: rotate(90deg);
  }

  .rail-count {
    font-size: 8.5px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: #031018;
    background: #4aeff7;
    border-radius: 999px;
    padding: 1px 8px;
    box-shadow: 0 0 10px rgba(74, 239, 247, 0.35);
  }

  .rail-hint {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    letter-spacing: .14em;
    color: rgba(148, 182, 226, 0.48);
  }

  .rail-anon {
    padding: 12px 4px;
  }

  .rail-anon p {
    font-size: 12px;
    line-height: 1.6;
    color: #96a5b8;
    margin: 0 0 10px;
  }

  .rail-cta {
    font-family: 'JetBrains Mono', monospace;
    font-size: 9.5px;
    letter-spacing: .15em;
    color: #fbbf24;
    text-decoration: none;
    border: 1px solid rgba(245, 158, 11, 0.42);
    background: rgba(245, 158, 11, 0.07);
    border-radius: 9px;
    padding: 9px 15px;
    display: inline-block;
    transition: all .2s;
  }

  .rail-cta:hover {
    background: rgba(245, 158, 11, 0.14);
    box-shadow: 0 0 18px rgba(245, 158, 11, 0.2);
  }

  .rail-loading {
    display: flex;
    gap: 6px;
    padding: 14px 4px;
  }

  .load-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #4aeff7;
    animation: breathe 1.2s ease-in-out infinite;
  }

  .load-dot:nth-child(2) { animation-delay: .2s; }
  .load-dot:nth-child(3) { animation-delay: .4s; }

  .rail-error {
    font-size: 11px;
    color: #fca5a5;
    padding: 10px 4px;
    margin: 0;
  }

  .rail-empty {
    font-size: 12px;
    color: rgba(148, 182, 226, 0.52);
    padding: 12px 4px;
    margin: 0;
  }

  .rail-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .rail-row {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 11px;
    font: inherit;
    text-align: left;
    background: rgba(4, 8, 14, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.12);
    border-left: 2px solid transparent;
    border-radius: 11px;
    padding: 10px 13px;
    cursor: pointer;
    transition: border-color .2s ease, transform .2s ease, background .2s ease;
  }

  .rail-row:hover, .rail-row:focus-visible {
    outline: none;
    border-color: rgba(74, 239, 247, 0.42);
    border-left-color: #4aeff7;
    background: rgba(8, 15, 25, 0.9);
    transform: translateX(3px);
  }

  .row-glyph {
    font-size: 15px;
    filter: drop-shadow(0 0 6px currentColor);
    flex-shrink: 0;
  }

  .row-q {
    flex: 1;
    font-size: 12px;
    color: #cdd8e6;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .row-domain {
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px;
    letter-spacing: .14em;
    color: rgba(148, 182, 226, 0.65);
    padding: 2px 7px;
    border-radius: 5px;
    border: 1px solid rgba(122, 160, 210, 0.15);
    background: rgba(2, 4, 8, 0.65);
    flex-shrink: 0;
  }

  .rail-more {
    margin-top: 8px;
    width: 100%;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px;
    letter-spacing: .15em;
    color: #8aa8cf;
    background: rgba(4, 8, 14, 0.65);
    border: 1px solid rgba(122, 160, 210, 0.22);
    border-radius: 10px;
    padding: 9px;
    cursor: pointer;
    transition: all .2s;
  }

  .rail-more:hover:not(:disabled) {
    border-color: rgba(74, 239, 247, 0.45);
    color: #67e8f9;
  }

  .rail-more:disabled {
    opacity: .5;
    cursor: wait;
  }

  /* ── four-verdict legend overlay ── */
  .legend-veil {
    position: fixed;
    inset: 0;
    background: rgba(2, 4, 7, 0.8);
    backdrop-filter: blur(8px);
    z-index: 90;
    animation: ghost-in .28s ease both;
  }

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

  .legend-pop::-webkit-scrollbar, .composer-input::-webkit-scrollbar {
    width: 6px;
  }

  .legend-pop::-webkit-scrollbar-thumb, .composer-input::-webkit-scrollbar-thumb {
    background: rgba(103, 232, 249, 0.28);
    border-radius: 999px;
  }

  .legend-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 12px;
    margin-bottom: 16px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.14);
  }

  .legend-head h2 {
    font-family: 'Orbitron', sans-serif;
    font-size: 15px;
    letter-spacing: .11em;
    margin: 0;
    color: #67e8f9;
  }

  .legend-close {
    width: 30px;
    height: 30px;
    display: grid;
    place-items: center;
    border-radius: 8px;
    font: inherit;
    font-size: 20px;
    line-height: 1;
    color: #8aa8cf;
    background: rgba(6, 11, 18, 0.75);
    border: 1px solid rgba(122, 160, 210, 0.22);
    cursor: pointer;
    transition: color .2s, border-color .2s;
  }

  .legend-close:hover, .legend-close:focus-visible {
    outline: none;
    color: #fca5a5;
    border-color: rgba(239, 68, 68, 0.48);
  }

  .legend-body {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .legend-row {
    --lc: #67e8f9;
    display: flex;
    gap: 14px;
    align-items: flex-start;
    padding: 13px 15px;
    border-radius: 13px;
    background: linear-gradient(135deg, color-mix(in srgb, var(--lc) 6%, rgba(4, 8, 14, 0.76)), rgba(4, 8, 14, 0.84));
    border: 1px solid color-mix(in srgb, var(--lc) 24%, rgba(122, 160, 210, 0.14));
  }

  .legend-row:nth-child(1) { --lc: var(--use); }
  .legend-row:nth-child(2) { --lc: var(--check); }
  .legend-row:nth-child(3) { --lc: var(--dnu); }
  .legend-row:nth-child(4) { --lc: var(--unk); }

  .legend-glyph {
    font-size: 22px;
    filter: drop-shadow(0 0 8px currentColor);
    flex-shrink: 0;
  }

  .legend-words strong {
    font-family: 'Orbitron', sans-serif;
    font-size: 12.5px;
    letter-spacing: .06em;
  }

  .legend-headline {
    font-size: 12px;
    color: #d2ddeb;
    margin: 4px 0 0;
    line-height: 1.52;
  }

  .legend-detail {
    font-size: 11px;
    color: #9aa9bc;
    margin: 6px 0 0;
    line-height: 1.55;
  }

  .legend-simple {
    font-size: 11px;
    font-style: italic;
    color: #7aa0d2;
    margin: 6px 0 0;
  }

  .legend-law {
    font-size: 11px;
    line-height: 1.62;
    color: rgba(148, 182, 226, 0.66);
    border-top: 1px solid rgba(122, 160, 210, 0.12);
    padding-top: 14px;
    margin: 4px 0 0;
  }

  /* ── responsive ── */
  @media (max-width: 680px) {
    .hero-verdicts { grid-template-columns: 1fr; }
    .masthead { flex-wrap: wrap; }
    .mast-sub, .door-chip { display: none; }
    .composer-foot { gap: 8px; }
    .char-count { margin-left: 0; }
    .spotlight { flex-wrap: wrap; }
    .trust-strip { gap: 8px 16px; }
    .t-stat { padding: 0 8px; border-right: none; }
  }

  @media (prefers-reduced-motion: reduce) {
    .ask-home::after, .prism::before, .composer, .masthead, .hero, .composer-shell, .trust-strip,
    .refusal-note, .spot-prompt, .legend-veil, .mast-mark, .mast-words h1, .beam-in,
    .phase-dot, .t-off-dot, .load-dot { animation: none; }
    .masthead, .hero, .composer-shell, .trust-strip, .refusal-note, .spot-prompt { opacity: 1; filter: none; transform: none; }
    .prism.fire .beam-out { animation: none; }
  }
</style>
