<script lang="ts">
  import { pal } from "../../lib/palette.svelte";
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
        ctx.fillStyle = pal("4aeff7", twinkle * 0.5);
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
  /* ── the page ────────────────────────────────────────────────────── */
  .ask-home {
    position: relative;
    min-height: 100dvh;
    max-width: 860px;
    margin: 0 auto;
    padding: 28px 18px 72px;
    display: flex;
    flex-direction: column;
    gap: 22px;
  }

  /* ── trust dust ──────────────────────────────────────────────────── */
  .dust {
    position: fixed;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 0;
    opacity: 0.8;
  }

  .ask-home > *:not(.dust) {
    position: relative;
    z-index: 1;
  }

  /* ── the masthead ────────────────────────────────────────────────── */
  .masthead {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
  }

  .mast-left {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .mast-mark {
    font-size: 24px;
    background: var(--spectrum);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }

  .mast-words h1 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.3em;
    color: var(--ink);
  }

  .mast-sub {
    font-family: var(--font-mono);
    font-size: 9.5px;
    letter-spacing: 0.16em;
    color: var(--ink-faint);
  }

  .mast-right {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .door-chip {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--ink-dim);
    border: 1px solid var(--line);
    border-radius: 999px;
    padding: 4px 10px;
    cursor: help;
  }

  .mast-legend {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--proof);
    background: transparent;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    border-radius: 8px;
    padding: 7px 11px;
    cursor: pointer;
    transition: all 0.22s ease;
  }

  .mast-legend:hover {
    box-shadow: 0 0 14px var(--proof-glow);
  }

  /* ── the hero ────────────────────────────────────────────────────── */
  .hero {
    border: 1px solid var(--line);
    border-radius: 20px;
    padding: 26px 24px 20px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    animation: hero-in 0.6s cubic-bezier(0.25, 1, 0.4, 1) both;
  }

  @keyframes hero-in {
    from { opacity: 0; transform: translateY(14px); }
    to { opacity: 1; transform: translateY(0); }
  }

  .hero-lede {
    margin: 0;
    font-size: 17px;
    line-height: 1.6;
    color: var(--ink);
    max-width: 52ch;
  }

  .hero-verdicts {
    margin: 0;
    padding: 0;
    list-style: none;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 10px;
  }

  .hero-verdict {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 12px 14px;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: rgb(var(--pal-0d1520) / 0.45);
  }

  .hv-glyph {
    font-size: 17px;
    line-height: 1.2;
  }

  .hv-words {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .hv-words strong {
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: 0.18em;
  }

  .hv-words span {
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--ink-dim);
  }

  .hero-examples {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }

  .examples-label {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--ink-faint);
  }

  .example-chip {
    font-family: var(--font-body);
    font-size: 12px;
    color: var(--ink-dim);
    background: transparent;
    border: 1px dashed var(--line-strong);
    border-radius: 999px;
    padding: 7px 13px;
    cursor: pointer;
    transition: all 0.22s ease;
    text-align: left;
  }

  .example-chip:hover {
    color: var(--proof);
    border-color: var(--proof);
    border-style: solid;
  }

  .hero-dismiss {
    align-self: flex-end;
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--intel);
    background: transparent;
    border: 1px solid rgb(var(--pal-3df08a) / 0.4);
    border-radius: 9px;
    padding: 9px 18px;
    cursor: pointer;
    transition: all 0.22s ease;
  }

  .hero-dismiss:hover {
    box-shadow: 0 0 16px var(--intel-glow);
  }

  /* ── the composer + THE PRISM GATE ───────────────────────────────── */
  .composer-shell {
    position: relative;
  }

  /* THE PRISM GATE — a cut-glass prism above the composer. The question
     enters as one dim beam; while typing, four spectral shards splay
     out of the crystal's base (one per verdict color — the question is
     being decomposed); on submit the shards collapse inward and a
     single white beam fires straight down into the verdict stage.
     The deck has shutters and radars; a prism is the instrument that
     shows a thing being SPLIT before it is judged. */
  .prism {
    position: absolute;
    top: -128px;
    left: 50%;
    transform: translateX(-50%);
    width: 200px;
    height: 128px;
    pointer-events: none;
    z-index: 0;
  }

  .prism-svg {
    width: 100%;
    height: 100%;
    overflow: visible;
  }

  .beam-in {
    stroke: var(--ink-dim);
    stroke-width: 1.5;
    opacity: 0.35;
    transition: opacity 0.4s ease, stroke 0.4s ease;
  }

  .prism.shards .beam-in {
    stroke: rgb(var(--pal-e8ecf1));
    opacity: 0.9;
  }

  .prism-face {
    fill: rgb(var(--pal-4aeff7) / 0.05);
    stroke: var(--proof);
    stroke-width: 1.4;
    stroke-linejoin: round;
    transition: fill 0.5s ease, filter 0.5s ease;
  }

  .prism-facets {
    fill: none;
    stroke: rgb(var(--pal-4aeff7) / 0.25);
    stroke-width: 0.7;
  }

  .prism.shards .prism-face {
    fill: rgb(var(--pal-4aeff7) / 0.1);
    filter: drop-shadow(0 0 10px rgb(var(--pal-4aeff7) / 0.35));
  }

  .prism.fire .prism-face {
    fill: rgb(var(--pal-e8ecf1) / 0.16);
    filter: drop-shadow(0 0 18px rgb(var(--pal-e8ecf1) / 0.6));
  }

  /* the four shards — born at the prism's base corners, splayed outward
     while the draft lives, snapped back to center when the beam fires */
  .shard {
    position: absolute;
    left: 50%;
    bottom: 20px;
    width: 2px;
    height: 34px;
    border-radius: 2px;
    opacity: 0;
    transform-origin: bottom center;
    transition: transform 0.7s cubic-bezier(0.3, 1.2, 0.3, 1),
                opacity 0.5s ease;
  }

  .shard.sh-use   { background: var(--proof); box-shadow: 0 0 8px var(--proof); }
  .shard.sh-check { background: var(--amber); box-shadow: 0 0 8px var(--amber); }
  .shard.sh-dnu   { background: var(--alert); box-shadow: 0 0 8px var(--alert); }
  .shard.sh-unk   { background: var(--intel); box-shadow: 0 0 8px var(--intel); }

  .prism.shards .shard {
    opacity: 0.95;
  }

  .prism.shards .shard.sh-use   { transform: translate(-58px, 6px) rotate(-48deg); }
  .prism.shards .shard.sh-check { transform: translate(-20px, 12px) rotate(-16deg); }
  .prism.shards .shard.sh-dnu   { transform: translate(20px, 12px) rotate(16deg); }
  .prism.shards .shard.sh-unk   { transform: translate(58px, 6px) rotate(48deg); }

  /* collapse: the shards snap home as the beam fires */
  .prism.fire .shard {
    opacity: 0;
    transform: translate(0, 0) rotate(0deg);
    transition: all 0.35s cubic-bezier(0.6, 0, 0.9, 0.4);
  }

  .beam-out {
    stroke: rgb(var(--pal-e8ecf1));
    stroke-width: 2.5;
    opacity: 0;
    filter: drop-shadow(0 0 6px rgb(var(--pal-e8ecf1) / 0.9));
  }

  .prism.fire .beam-out {
    opacity: 1;
    animation: prism-beam-fire 0.9s cubic-bezier(0.2, 0.8, 0.3, 1) both;
  }

  @keyframes prism-beam-fire {
    0%   { stroke-dasharray: 0 24; stroke-dashoffset: 0; }
    35%  { stroke-dasharray: 24 24; stroke-dashoffset: 0; }
    100% { stroke-dasharray: 24 24; stroke-dashoffset: 0; opacity: 0; }
  }

  /* the rotating spotlight — one teaching prompt at a time */
  .spotlight {
    margin-top: 14px;
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 34px;
  }

  .spot-label {
    font-family: "JetBrains Mono", monospace;
    font-size: 9px;
    letter-spacing: 0.22em;
    color: var(--ink-dim);
    flex-shrink: 0;
  }

  .spot-prompt {
    flex: 1;
    text-align: left;
    background: none;
    border: none;
    border-bottom: 1px dashed rgb(var(--pal-4aeff7) / 0.3);
    color: var(--proof);
    font-size: 13px;
    padding: 6px 2px;
    cursor: pointer;
    transition: color 0.25s ease, border-color 0.25s ease;
    animation: spot-in 0.6s ease both;
  }

  .spot-prompt:hover {
    color: rgb(var(--pal-e8ecf1));
    border-bottom-color: var(--proof);
  }

  @keyframes spot-in {
    from { opacity: 0; transform: translateY(6px); }
    to   { opacity: 1; transform: translateY(0); }
  }

  .spot-dots {
    display: flex;
    gap: 4px;
    flex-shrink: 0;
  }

  .spot-dot {
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background: var(--line);
    transition: background 0.4s ease, box-shadow 0.4s ease;
  }

  .spot-dot.lit {
    background: var(--proof);
    box-shadow: 0 0 6px var(--proof);
  }

  @media (max-width: 720px) {
    .prism {
      top: -96px;
      width: 150px;
      height: 96px;
    }
    .spotlight {
      flex-wrap: wrap;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .prism .shard, .prism-face, .beam-in { transition: none; }
    .prism.fire .beam-out { animation: none; opacity: 0.8; }
    .spot-prompt { animation: none; }
  }

  .composer {
    position: relative;
    border: 1px solid var(--line);
    border-radius: 18px;
    background: var(--glass-bg);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    transition: border-color 0.3s ease, box-shadow 0.3s ease;
  }

  .composer:focus-within {
    border-color: rgb(var(--pal-4aeff7) / 0.4);
    box-shadow:
      var(--glass-inner-light),
      0 0 28px rgb(var(--pal-4aeff7) / 0.08),
      var(--shadow-1);
  }

  .composer-input {
    width: 100%;
    resize: vertical;
    min-height: 76px;
    max-height: 300px;
    font-family: var(--font-body);
    font-size: 15.5px;
    line-height: 1.65;
    color: var(--ink);
    background: transparent;
    border: none;
    outline: none;
    padding: 4px 2px;
  }

  .composer-input::placeholder {
    color: var(--ink-faint);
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
  }

  .toggle {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--ink-faint);
    background: transparent;
    border: 1px solid var(--line);
    border-radius: 999px;
    padding: 5px 11px;
    cursor: pointer;
    transition: all 0.22s ease;
  }

  .toggle.on {
    color: var(--amber);
    border-color: rgb(var(--pal-ffb000) / 0.45);
    background: var(--amber-dim);
  }

  .toggle:hover {
    border-color: var(--line-strong);
    color: var(--ink);
  }

  .char-count {
    margin-left: auto;
    font-family: var(--font-mono);
    font-size: 9.5px;
    color: var(--ink-faint);
  }

  .char-count.hot {
    color: var(--amber);
  }

  .composer-actions {
    display: flex;
    gap: 8px;
  }

  .clear-btn {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--ink-dim);
    background: transparent;
    border: 1px solid var(--line);
    border-radius: 9px;
    padding: 9px 14px;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .clear-btn:hover {
    color: var(--alert);
    border-color: rgb(var(--pal-ff4d5e) / 0.4);
  }

  .ask-btn {
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: rgb(var(--pal-05070c));
    background: var(--spectrum);
    border: none;
    border-radius: 10px;
    padding: 10px 26px;
    cursor: pointer;
    transition: all 0.25s ease;
    box-shadow: 0 0 18px rgb(var(--pal-00e5ff) / 0.15);
  }

  .ask-btn:hover:not(:disabled) {
    box-shadow:
      0 0 26px rgb(var(--pal-00e5ff) / 0.3),
      0 0 14px rgb(var(--pal-a855f7) / 0.2);
    transform: translateY(-1px);
  }

  .ask-btn:disabled {
    opacity: 0.45;
    cursor: default;
    box-shadow: none;
  }

  /* ── the phase line ──────────────────────────────────────────────── */
  .phase-line {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 20px;
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.1em;
    color: var(--ink-dim);
    border-top: 1px dashed var(--line-plain);
    padding-top: 10px;
  }

  .phase-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--pc, var(--ink-faint));
    box-shadow: 0 0 8px var(--pc, transparent);
    animation: phase-breathe 1.4s ease-in-out infinite;
  }

  @keyframes phase-breathe {
    0%, 100% { opacity: 0.5; }
    50% { opacity: 1; }
  }

  .phase-hint {
    color: var(--ink-faint);
  }

  /* ── the trust strip ─────────────────────────────────────────────── */
  .trust-strip {
    display: flex;
    gap: 20px;
    flex-wrap: wrap;
    justify-content: center;
    padding: 12px 16px;
    border: 1px dashed var(--line-plain);
    border-radius: 12px;
  }

  .t-stat {
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
  }

  .t-stat strong {
    color: var(--proof);
    font-size: 12px;
    margin-right: 5px;
  }

  /* the offline chip — same dashed frame, amber honesty instead of
     cyan proof; a slow breath on the dot, still under reduced motion */
  .trust-strip--offline {
    border-color: rgb(var(--pal-ffb000) / 0.3);
  }

  .t-off {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: var(--font-mono);
    font-size: 9.5px;
    letter-spacing: 0.12em;
    color: var(--warn, rgb(var(--pal-ffb000)));
  }

  .t-off-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--warn, rgb(var(--pal-ffb000)));
    animation: t-off-breath 2.4s ease-in-out infinite;
  }

  @keyframes t-off-breath {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.3; }
  }

  @media (prefers-reduced-motion: reduce) {
    .t-off-dot { animation: none; }
  }

  /* ── the verdict stage ───────────────────────────────────────────── */
  .stage {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .refusal-note {
    border: 1px solid rgb(var(--pal-ffb000) / 0.35);
    border-radius: 16px;
    padding: 22px;
    text-align: center;
  }

  .refusal-note h3 {
    margin: 0 0 8px;
    font-family: var(--font-mono);
    font-size: 11px;
    letter-spacing: 0.24em;
    color: var(--amber);
  }

  .refusal-note p {
    margin: 0 0 14px;
    font-size: 13.5px;
    color: var(--ink-dim);
  }

  .retry-btn {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--proof);
    background: transparent;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.4);
    border-radius: 9px;
    padding: 9px 18px;
    cursor: pointer;
  }

  .retry-btn:hover {
    box-shadow: 0 0 14px var(--proof-glow);
  }

  /* ── the history rail ────────────────────────────────────────────── */
  .history-rail {
    border-top: 1px solid var(--line-plain);
    padding-top: 14px;
  }

  .rail-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }

  .rail-toggle {
    display: flex;
    align-items: center;
    gap: 9px;
    background: none;
    border: none;
    padding: 6px 0;
    cursor: pointer;
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: var(--ink);
  }

  .rail-chev {
    color: var(--ink-faint);
    transition: transform 0.25s ease;
    display: inline-block;
  }

  .rail-chev.turned {
    transform: rotate(90deg);
    color: var(--proof);
  }

  .rail-count {
    font-size: 9px;
    color: var(--proof);
    background: var(--proof-dim);
    border-radius: 6px;
    padding: 2px 7px;
  }

  .rail-hint {
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
  }

  .rail-anon {
    margin-top: 12px;
    padding: 16px 18px;
    border: 1px dashed var(--line-strong);
    border-radius: 14px;
  }

  .rail-anon p {
    margin: 0 0 10px;
    font-size: 13px;
    line-height: 1.6;
    color: var(--ink-dim);
  }

  .rail-cta {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--aegis);
    text-decoration: none;
    border-bottom: 1px dashed rgb(var(--pal-f59e0b) / 0.5);
    padding-bottom: 2px;
  }

  .rail-loading {
    display: flex;
    gap: 8px;
    padding: 18px 4px;
  }

  .load-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--proof);
    opacity: 0.3;
    animation: dot-hop 1.2s ease-in-out infinite;
  }

  .load-dot:nth-child(2) { animation-delay: 0.15s; }
  .load-dot:nth-child(3) { animation-delay: 0.3s; }

  @keyframes dot-hop {
    0%, 100% { opacity: 0.25; transform: translateY(0); }
    50% { opacity: 1; transform: translateY(-4px); }
  }

  .rail-error {
    font-size: 12.5px;
    color: var(--alert);
    padding: 12px 4px;
  }

  .rail-empty {
    font-size: 13px;
    color: var(--ink-faint);
    padding: 14px 4px;
  }

  .rail-list {
    margin: 12px 0 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .rail-row {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    padding: 10px 14px;
    border: 1px solid var(--line);
    border-radius: 11px;
    background: rgb(var(--pal-0d1520) / 0.4);
    cursor: pointer;
    transition: all 0.2s ease;
    text-align: left;
  }

  .rail-row:hover {
    border-color: var(--line-strong);
    background: var(--bg-card-hi);
  }

  .row-glyph {
    flex: none;
    font-size: 13px;
  }

  .row-q {
    flex: 1;
    min-width: 0;
    font-size: 13px;
    color: var(--ink-dim);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .row-domain {
    flex: none;
    font-family: var(--font-mono);
    font-size: 8px;
    letter-spacing: 0.14em;
    color: var(--ink-faint);
  }

  .rail-more {
    margin-top: 10px;
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--proof);
    background: transparent;
    border: 1px dashed rgb(var(--pal-4aeff7) / 0.35);
    border-radius: 8px;
    padding: 7px 14px;
    cursor: pointer;
  }

  .rail-more:disabled {
    opacity: 0.5;
    cursor: default;
  }

  /* ── the legend overlay ──────────────────────────────────────────── */
  .legend-veil {
    position: fixed;
    inset: 0;
    background: rgb(var(--pal-05070c) / 0.66);
    backdrop-filter: blur(4px);
    -webkit-backdrop-filter: blur(4px);
    z-index: 60;
    animation: veil-in 0.25s ease both;
  }

  @keyframes veil-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  .legend-pop {
    position: fixed;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: min(560px, calc(100vw - 28px));
    max-height: 86dvh;
    overflow-y: auto;
    border: 1px solid var(--line-strong);
    border-radius: 20px;
    padding: 22px;
    z-index: 61;
    animation: legend-in 0.35s cubic-bezier(0.3, 1.1, 0.5, 1) both;
    scrollbar-width: thin;
    scrollbar-color: var(--line-strong) transparent;
  }

  @keyframes legend-in {
    from { opacity: 0; transform: translate(-50%, -47%) scale(0.97); }
    to { opacity: 1; transform: translate(-50%, -50%) scale(1); }
  }

  .legend-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;
  }

  .legend-head h2 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.28em;
    color: var(--ink);
  }

  .legend-close {
    width: 30px;
    height: 30px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: transparent;
    color: var(--ink-dim);
    font-size: 16px;
    cursor: pointer;
  }

  .legend-close:hover {
    color: var(--alert);
    border-color: var(--alert);
  }

  .legend-body {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .legend-row {
    display: flex;
    gap: 14px;
    padding: 14px;
    border: 1px solid var(--line);
    border-radius: 13px;
    background: rgb(var(--pal-0d1520) / 0.4);
  }

  .legend-glyph {
    flex: none;
    font-size: 20px;
    line-height: 1.2;
  }

  .legend-words {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }

  .legend-words strong {
    font-family: var(--font-mono);
    font-size: 11px;
    letter-spacing: 0.2em;
  }

  .legend-headline {
    margin: 0;
    font-size: 13.5px;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.5;
  }

  .legend-detail {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.6;
    color: var(--ink-dim);
  }

  .legend-simple {
    margin: 0;
    font-size: 12px;
    font-style: italic;
    color: var(--ink-faint);
  }

  .legend-law {
    margin: 4px 0 0;
    padding: 12px 14px;
    border-top: 1px dashed var(--line-plain);
    font-size: 12px;
    line-height: 1.6;
    color: var(--ink-faint);
    text-align: center;
  }

  /* ── mobile ──────────────────────────────────────────────────────── */
  @media (max-width: 640px) {
    .ask-home {
      padding: 18px 12px 56px;
      gap: 16px;
    }

    .mast-words h1 {
      font-size: 13px;
      letter-spacing: 0.22em;
    }

    .mast-legend {
      display: none;   /* the ? on the rail carries this on mobile */
    }

    .hero {
      padding: 18px 16px 16px;
    }

    .hero-verdicts {
      grid-template-columns: 1fr;
    }

    .composer-foot {
      gap: 8px;
    }

    .ask-btn {
      flex: 1;
      padding: 12px;
    }

    .composer-actions {
      flex: 1;
    }

    .trust-strip {
      gap: 12px;
      justify-content: flex-start;
    }
  }

  /* ── reduced motion: the dust never starts, the prism stays still ── */
  @media (prefers-reduced-motion: reduce) {
    .dust {
      display: none;
    }

    .hero,
    .legend-pop,
    .legend-veil,
    .phase-dot,
    .load-dot {
      animation: none;
    }
  }
</style>
