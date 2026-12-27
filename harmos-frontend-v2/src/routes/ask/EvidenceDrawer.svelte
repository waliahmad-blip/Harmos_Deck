<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // EvidenceDrawer - the source drawer (Ask screen 3/6 · routes/ask/)
  // ─────────────────────────────────────────────────────────────────────
  // The "show your work" surface. Every source the pipeline retrieved,
  // grouped on a TIER SPINE: T1 institutions at the top, community
  // chatter at the bottom, spam excluded (it never reaches this list -
  // the backend drops T5 before persistence).
  //
  // LAYOUT DOCTRINE
  //   desktop (≥900px) - right-side drawer, 420px, slides in
  //   mobile  (<900px) - bottom sheet, 85dvh max, rises up
  // Same markup, two geometries, one media query seam.
  //
  // NEW MOTIF (deck-clean): PRISM REFRACTION - at the drawer's head,
  // one white beam (the raw question) strikes a prism and fans out
  // into one colored ray per source tier: T1 sapphire, T2 proof-cyan,
  // T3 violet, T4 dim grey. Ray thickness follows the tier's source
  // count; T5 spam is drawn as a BLOCKED stub because the pipeline
  // drops it before this list - doctrine, shown, not hidden. Filter
  // the rack and the unselected rays dim, so the header always
  // mirrors the filtering truthfully. No spine, no shards: this
  // drawer owns refraction.
  //
  // HONESTY CONTRACT
  //   · A source row shows ONLY what the pipeline served: url, title,
  //     publisher, tier, stance, freshness, snippet, age.
  //   · Stance is the pipeline's own judgment, labeled as such.
  //   · Clicking a source opens the real URL in a new tab, and the
  //     click is telemetered (evidence_source_clicked) - the trust
  //     funnel's most important signal.
  //   · When the seam is dark, the drawer says so plainly and shows
  //     NOTHING else - an empty drawer with an honest sentence beats
  //     a padded one.
  // ═════════════════════════════════════════════════════════════════════

  import { ASK_EVENTS, track } from "../../lib/ask.api";
  import type { AskEvidenceCard, SourceTier } from "../../lib/ask.api";
  import {
    humanAge, STANCE_FACES, TIER_FACES,
  } from "../../lib/ask.svelte";

  interface Props {
    evidence: AskEvidenceCard[];
    available: boolean;
    unavailableReason?: string;
    queryId?: string;
    evidenceRoot?: string;
    open: boolean;
    onClose: () => void;
  }

  let {
    evidence,
    available,
    unavailableReason = "",
    queryId = "",
    evidenceRoot = "",
    open,
    onClose,
  }: Props = $props();

  // ── tier grouping - the rack's order, top tier first ──────────────
  const TIER_ORDER: SourceTier[] = ["t1", "t2", "t3", "t4"];

  interface TierGroup {
    tier: SourceTier;
    items: AskEvidenceCard[];
  }

  const groups = $derived.by((): TierGroup[] => {
    const byTier = new Map<SourceTier, AskEvidenceCard[]>();
    for (const item of evidence) {
      const t = (item.tier as SourceTier) || "t4";
      if (t === "t5") continue;          // spam never racks
      const list = byTier.get(t) ?? [];
      list.push(item);
      byTier.set(t, list);
    }
    return TIER_ORDER
      .filter((t) => byTier.has(t))
      .map((t) => ({ tier: t, items: byTier.get(t) ?? [] }));
  });

  const t12Count = $derived(
    evidence.filter((e) => e.tier === "t1" || e.tier === "t2").length,
  );

  const stanceCounts = $derived.by(() => {
    const c = { supports: 0, contradicts: 0, neutral: 0 };
    for (const e of evidence) {
      if (e.stance in c) c[e.stance as keyof typeof c] += 1;
    }
    return c;
  });

  // ── PRISM REFRACTION - the header's ray geometry ──────────────────
  // One white beam in at the left; one ray per tier out at the right.
  // Rays fan from the prism apex (116, 60) to the right edge, spread
  // evenly between y=18 and y=102 in tier order (T1 highest). Stroke
  // width follows the tier's source count - the ray IS the tally.
  interface RefractionRay {
    tier: SourceTier;
    count: number;
    y2: number;
    color: string;
    width: number;
  }

  const rays = $derived.by((): RefractionRay[] => {
    const n = groups.length;
    return groups.map((g, i) => ({
      tier: g.tier,
      count: g.items.length,
      y2: n === 1 ? 60 : 18 + (i * 84) / (n - 1),
      color: tierToken(g.tier),
      width: Math.min(1.4 + g.items.length * 0.9, 5.5),
    }));
  });

  /** A ray dims when the tier filter excludes it - the header never
   *  pretends the filter away. */
  function rayDimmed(tier: SourceTier): boolean {
    return tierFilter !== "all" && tierFilter !== tier;
  }

  // ── source click: open the real page, count the trust signal ──────
  function openSource(item: AskEvidenceCard): void {
    track(ASK_EVENTS.EVIDENCE_SOURCE_CLICKED, {
      query_id: queryId,
      tier: item.tier,
      stance: item.stance,
    });
    window.open(item.url, "_blank", "noopener,noreferrer");
  }

  // ── stance chip face ──────────────────────────────────────────────
  function stanceFace(stance: string) {
    return STANCE_FACES[stance] ?? STANCE_FACES.neutral;
  }

  function tierFace(tier: string) {
    return TIER_FACES[tier] ?? TIER_FACES.t4;
  }

  function tierToken(tier: string): string {
    switch (tier) {
      case "t1": return "var(--intel)";
      case "t2": return "var(--proof)";
      case "t3": return "var(--steel-violet)";
      default: return "var(--ink-faint)";
    }
  }

  function freshnessLabel(f: string): string {
    switch (f) {
      case "current": return "CURRENT";
      case "aging": return "AGING";
      case "stale": return "STALE";
      default: return "UNDATED";
    }
  }

  function freshnessToken(f: string): string {
    switch (f) {
      case "current": return "var(--intel)";
      case "aging": return "var(--amber)";
      case "stale": return "var(--alert)";
      default: return "var(--ink-faint)";
    }
  }

  /** Escape closes the drawer - the veil click does too. */
  function onKeydown(e: KeyboardEvent): void {
    if (e.key === "Escape" && open) onClose();
  }

  // ── the filter bar - narrow the rack by tier or stance ────────────
  // Filtering is a VIEW concern only: it never hides the tally, and
  // the refraction header dims the excluded rays to match.
  let tierFilter = $state<SourceTier | "all">("all");
  let stanceFilter = $state<string>("all");

  const filteredGroups = $derived.by((): TierGroup[] => {
    return groups
      .map((g) => ({
        tier: g.tier,
        items: g.items.filter((item) => {
          if (tierFilter !== "all" && item.tier !== tierFilter) {
            return false;
          }
          if (stanceFilter !== "all" && item.stance !== stanceFilter) {
            return false;
          }
          return true;
        }),
      }))
      .filter((g) => g.items.length > 0);
  });

  const filtersActive = $derived(
    tierFilter !== "all" || stanceFilter !== "all",
  );

  function clearFilters(): void {
    tierFilter = "all";
    stanceFilter = "all";
  }

  function cycleStance(): void {
    const order = ["all", "supports", "contradicts", "neutral"];
    const i = order.indexOf(stanceFilter);
    stanceFilter = order[(i + 1) % order.length];
  }

  // ── copy the evidence root - the receipt's second hash, visible ───
  let rootCopied = $state(false);

  async function copyRoot(): Promise<void> {
    if (!evidenceRoot) return;
    try {
      await navigator.clipboard.writeText(evidenceRoot);
      rootCopied = true;
      setTimeout(() => (rootCopied = false), 2000);
    } catch { /* clipboard unavailable - the title attr still shows */ }
  }

  // ── snippet expansion - clamped to 3 lines, expandable per card ───
  // The clamp is a reading aid, not a hiding place: the full snippet
  // is one tap away, and the HASH was bound to the full text at seal
  // time regardless of what the clamp shows.
  let expandedIds = $state<Set<string>>(new Set());

  function toggleSnippet(id: string, e: MouseEvent): void {
    e.stopPropagation();
    const next = new Set(expandedIds);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    expandedIds = next;
  }

  function isExpanded(id: string): boolean {
    return expandedIds.has(id);
  }
</script>

<svelte:window onkeydown={onKeydown} />

{#if open}
  <div class="drawer-veil" onclick={onClose} role="presentation"></div>

  <div class="drawer glass-3" role="dialog" tabindex="-1"
       aria-modal="true"
       aria-label="Evidence">
    <!-- ── header ────────────────────────────────────────────────── -->
    <header class="drawer-head">
      <div class="drawer-title-block">
        <h2>THE EVIDENCE</h2>
        <span class="drawer-sub">
          {evidence.length} source{evidence.length === 1 ? "" : "s"} ·
          {t12Count} high-tier
        </span>
      </div>
      <button class="drawer-close" onclick={onClose} aria-label="Close">
        ×
      </button>
    </header>
<p class="harmos-plain-sub harmos-plain-sub--compact" data-plain-subtitle="1">Inspect every document, record, and timestamp behind an answer.</p>


    <!-- ── PRISM REFRACTION - one beam in, one ray per tier out ────
         The raw question is the white beam; the prism splits it into
         the tiers that actually carried the answer. Ray thickness =
         source count. T5 is drawn as a blocked stub: the pipeline
         drops spam before it ever reaches this list. -->
    {#if available && evidence.length > 0}
      <div class="refraction" aria-hidden="true">
        <svg class="refraction-svg" viewBox="0 0 320 120">
          <!-- the incoming beam - the question itself -->
          <line
            class="rb-beam"
            x1="6" y1="60" x2="92" y2="60"
            pathLength="100"
          />

          <!-- the prism -->
          <path class="rb-prism" d="M92 36 L92 84 L116 60 Z" />
          <line class="rb-prism-edge" x1="92" y1="36" x2="116" y2="60" />
          <line class="rb-prism-edge" x1="92" y1="84" x2="116" y2="60" />

          <!-- the refracted rays - one per tier that carried sources -->
          {#each rays as ray, i}
            <line
              class="rb-ray"
              class:dimmed={rayDimmed(ray.tier)}
              x1="116" y1="60" x2="252" y2={ray.y2}
              pathLength="100"
              style="--ray-c: {ray.color}; --ray-i: {i};
                     stroke-width: {ray.width}"
            />
            <text
              class="rb-ray-tag"
              class:dimmed={rayDimmed(ray.tier)}
              x="260" y={ray.y2 + 3}
              style="fill: {ray.color}; --ray-i: {i}"
            >{ray.tier.toUpperCase()}·{ray.count}</text>
          {/each}

          <!-- the blocked stub - T5 spam, dropped before this list -->
          <line
            class="rb-blocked"
            x1="116" y1="60" x2="188" y2="106"
            pathLength="100"
            style="--ray-i: {rays.length}"
          />
          <line class="rb-blocked-bar"
                x1="182" y1="100" x2="194" y2="112" />
          <text
            class="rb-blocked-tag"
            x="202" y="110"
            style="--ray-i: {rays.length}"
          >T5 BLOCKED</text>
        </svg>
      </div>
    {/if}

    <!-- ── stance tally strip ────────────────────────────────────── -->
    {#if available && evidence.length > 0}
      <div class="tally" role="group" aria-label="Stance tally">
        <span class="tally-chip" style="--tc: var(--intel)">
          {stanceCounts.supports} SUPPORT
        </span>
        <span class="tally-chip" style="--tc: var(--alert)">
          {stanceCounts.contradicts} CONTRADICT
        </span>
        <span class="tally-chip" style="--tc: var(--proof)">
          {stanceCounts.neutral} NEUTRAL
        </span>
      </div>

      <!-- ── the filter bar ──────────────────────────────────────── -->
      <div class="filter-bar" role="group" aria-label="Filter evidence">
        <div class="filter-tier">
          <button
            class="f-chip"
            class:on={tierFilter === "all"}
            onclick={() => (tierFilter = "all")}
          >ALL</button>
          {#each TIER_ORDER as t}
            <button
              class="f-chip"
              class:on={tierFilter === t}
              style="--fc: {tierToken(t)}"
              onclick={() =>
                (tierFilter = tierFilter === t ? "all" : t)}
              title={tierFace(t).hint}
            >{t.toUpperCase()}</button>
          {/each}
        </div>
        <button class="f-chip stance-cycle" class:on={stanceFilter !== "all"}
                onclick={cycleStance}
                title="Cycle stance filter">
          {stanceFilter === "all" ? "ANY STANCE"
            : stanceFilter.toUpperCase()}
        </button>
        {#if filtersActive}
          <button class="f-chip clear" onclick={clearFilters}>
            CLEAR
          </button>
        {/if}
      </div>
    {/if}

    <!-- ── body: the rack (refraction header lives above) ────────── -->
    <div class="drawer-body">
      {#if !available}
        <div class="dark-state">
          <span class="dark-glyph" aria-hidden="true">◌</span>
          <p class="dark-line">
            The evidence seam was dark for this query - no sources were
            retrieved, and no sources were invented.
          </p>
          {#if unavailableReason}
            <code class="dark-reason">
              {unavailableReason}
            </code>
          {/if}
          <p class="dark-honest">
            The verdict on the card says UNKNOWN. That is the system
            working as designed: when we cannot check, we say so.
          </p>
        </div>
      {:else if evidence.length === 0}
        <div class="dark-state">
          <span class="dark-glyph" aria-hidden="true">◌</span>
          <p class="dark-line">
            No sources survived the tier filter for this question.
          </p>
        </div>
      {:else}
        <div class="rack">
          <!-- the specimen rack -->
          <div class="sources">
            {#if filteredGroups.length === 0}
              <p class="filter-empty">
                No sources match that filter -
                <button class="inline-clear" onclick={clearFilters}>
                  clear it
                </button>
              </p>
            {/if}
            {#each filteredGroups as g}
              <div class="tier-block">
                <div class="tier-head" style="--tier-c: {tierToken(g.tier)}"
                     title="{tierFace(g.tier).label} - {tierFace(g.tier).hint}">
                  <span class="tier-ray" aria-hidden="true"></span>
                  <span class="tier-name"
                        style="color: {tierToken(g.tier)}">
                    {tierFace(g.tier).label}
                  </span>
                  <span class="tier-hint">{tierFace(g.tier).hint}</span>
                  <span class="tier-count">{g.items.length}</span>
                </div>

                {#each g.items as item, i}
                  <button
                    class="source-card"
                    style="--src-c: {tierToken(item.tier)};
                           --rise-i: {i}"
                    onclick={() => openSource(item)}
                    aria-label="Open source: {item.title || item.url}"
                  >
                    <div class="source-top">
                      <span class="publisher">{item.publisher || "-"}</span>
                      <span class="stance-chip"
                            style="--sc: var(--{stanceFace(item.stance).token})">
                        {stanceFace(item.stance).label}
                      </span>
                    </div>
                    <span class="source-title">{item.title || item.url}</span>
                    {#if item.snippet}
                      <p class="snippet"
                         class:expanded={isExpanded(item.evidence_id)}>
                        {item.snippet}
                      </p>
                      {#if item.snippet.length > 160}
                        <!-- span+role, not a nested button: the card
                             itself is a button, and button-in-button
                             breaks hydration -->
                        <span
                          class="snippet-toggle"
                          role="button"
                          tabindex="0"
                          onclick={(e) => toggleSnippet(item.evidence_id, e)}
                          onkeydown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              toggleSnippet(item.evidence_id,
                                e as unknown as MouseEvent);
                            }
                          }}
                        >
                          {isExpanded(item.evidence_id)
                            ? "COLLAPSE" : "FULL SNIPPET"}
                        </span>
                      {/if}
                    {/if}
                    <div class="source-meta">
                      <span class="meta-url">{item.url}</span>
                      <span class="meta-fresh"
                            style="color: {freshnessToken(item.freshness)}">
                        {freshnessLabel(item.freshness)}
                      </span>
                      {#if item.retrieved_at}
                        <span class="meta-age">
                          read {humanAge(item.retrieved_at)}
                        </span>
                      {/if}
                    </div>
                  </button>
                {/each}
              </div>
            {/each}
          </div>
        </div>
      {/if}
    </div>

    <!-- ── footer: the evidence root ─────────────────────────────── -->
    {#if evidenceRoot}
      <footer class="drawer-foot">
        <span class="foot-label">EVIDENCE ROOT</span>
        <code class="foot-hash" title={evidenceRoot}>
          {evidenceRoot.slice(0, 16)}…{evidenceRoot.slice(-8)}
        </code>
        <button class="foot-copy" onclick={() => void copyRoot()}>
          {rootCopied ? "COPIED ✓" : "COPY"}
        </button>
      </footer>
    {/if}
  </div>
{/if}


<p class="a11y-status" role="status" aria-live="polite">{#if rootCopied}Root hash copied.{/if}</p>
<style>
  /* ═══ THE EVIDENCE RACK - High-Craft Forensic Spectrometer Stylesheet ═══ */
  .drawer-veil {
    position: fixed;
    inset: 0;
    background: rgba(2, 4, 7, 0.8);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    z-index: 60;
    animation: veil-in 0.24s ease both;
  }

  @keyframes veil-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  .drawer {
    position: fixed;
    top: 0;
    right: 0;
    height: 100vh;
    width: min(504px, 100vw);
    z-index: 61;
    display: flex;
    flex-direction: column;
    border-left: 1px solid rgba(103, 232, 249, 0.3);
    background:
      /* Viewfinder corner brackets along drawer spine */
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 12px 10px / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 12px 10px / 1.5px 9px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 12px calc(100% - 10px) / 9px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.62), rgba(103, 232, 249, 0.62)) 12px calc(100% - 10px) / 1.5px 9px no-repeat,
      radial-gradient(90% 35% at 20% 0%, rgba(0, 229, 255, 0.1), transparent 70%),
      linear-gradient(195deg, rgba(13, 21, 34, 0.97), rgba(4, 8, 14, 0.99));
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    box-shadow:
      inset 1px 0 0 rgba(255, 255, 255, 0.1),
      -34px 0 92px rgba(0, 0, 0, 0.76);
    animation: drawer-slide 0.36s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  /* Vertical spectral edge beam along drawer spine */
  .drawer::before {
    content: "";
    position: absolute;
    top: 28px;
    bottom: 28px;
    left: 0;
    width: 1.5px;
    background: linear-gradient(180deg, transparent, var(--harmos), var(--steel-violet), var(--aegis), transparent);
    opacity: 0.88;
    pointer-events: none;
  }

  @keyframes drawer-slide {
    from { transform: translateX(48px); opacity: 0; }
    to { transform: translateX(0); opacity: 1; }
  }

  /* ── optical HUD header ── */
  .drawer-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    padding: 20px 22px 15px 24px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.14);
    background: linear-gradient(180deg, rgba(0, 229, 255, 0.03), transparent);
  }

  .drawer-title-block {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }

  .drawer-title-block h2 {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    font-family: var(--font-mono);
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--sc-azure-98);
  }

  .drawer-title-block h2::before {
    content: "◈";
    font-size: 12px;
    color: var(--acc-soft);
    filter: drop-shadow(0 0 6px rgba(103, 232, 249, 0.6));
  }

  .drawer-sub {
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.13em;
    color: rgba(148, 182, 226, 0.64);
  }

  .drawer-close {
    width: 32px;
    height: 32px;
    display: grid;
    place-items: center;
    border-radius: 9px;
    border: 1px solid rgba(122, 160, 210, 0.24);
    background: rgba(6, 11, 18, 0.85);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07);
    color: var(--sc-azure-68);
    font-size: 18px;
    line-height: 1;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, transform 0.15s ease, box-shadow 0.2s ease;
    flex: none;
  }

  .drawer-close:hover,
  .drawer-close:focus-visible {
    outline: none;
    color: var(--bad-pale);
    border-color: rgba(239, 68, 68, 0.52);
    box-shadow: 0 0 14px rgba(239, 68, 68, 0.2);
    transform: translateY(-1px);
  }

  .drawer-close:active {
    transform: translateY(1px) scale(0.97);
  }

  /* ── calibrated prism refraction viewport ── */
  .refraction {
    position: relative;
    margin: 14px 22px 0 24px;
    padding: 18px 16px 12px;
    border-radius: 15px;
    border: 1px solid rgba(103, 232, 249, 0.2);
    background:
      /* Focal corona centered on prism (104px, 60px) */
      radial-gradient(circle 68px at 120px 76px, rgba(0, 229, 255, 0.14), transparent 72%),
      /* Vertical & horizontal optical calibration axes */
      linear-gradient(rgba(103, 232, 249, 0.08), rgba(103, 232, 249, 0.08)) 120px 0 / 1px 100% no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.06), rgba(103, 232, 249, 0.06)) 0 76px / 100% 1px no-repeat,
      repeating-linear-gradient(90deg, rgba(103, 232, 249, 0.03) 0 1px, transparent 1px 38px),
      repeating-linear-gradient(0deg, rgba(103, 232, 249, 0.03) 0 1px, transparent 1px 26px),
      rgba(3, 6, 11, 0.85);
    box-shadow: inset 0 0 26px rgba(0, 0, 0, 0.5);
  }

  .refraction::before {
    content: "";
    position: absolute;
    inset: 6px;
    pointer-events: none;
    background:
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) 0 0 / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) 0 0 / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) 100% 100% / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.48), rgba(103, 232, 249, 0.48)) 100% 100% / 1px 7px no-repeat;
  }

  .refraction::after {
    content: "SPECTRAL DISPERSION // SOURCE TIERS";
    position: absolute;
    top: 7px;
    right: 11px;
    font-family: var(--font-mono);
    font-size: 6.5px;
    letter-spacing: 0.18em;
    color: rgba(148, 182, 226, 0.46);
    pointer-events: none;
  }

  .refraction-svg {
    display: block;
    width: 100%;
    height: 116px;
    overflow: visible;
  }

  .rb-beam {
    stroke: var(--sc-azure-98);
    stroke-width: 2;
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    filter: drop-shadow(0 0 4px rgba(255, 255, 255, 0.45));
    animation: rb-draw 0.5s ease 0.1s forwards;
  }

  .rb-prism {
    fill: rgba(0, 229, 255, 0.1);
    stroke: var(--acc-soft);
    stroke-width: 1.5;
    filter: drop-shadow(0 0 10px rgba(0, 229, 255, 0.45));
    opacity: 0;
    animation: rb-prism-in 0.45s cubic-bezier(0.22, 1, 0.36, 1) 0.25s forwards;
  }

  .rb-prism-edge {
    stroke: var(--sc-azure-82);
    stroke-width: 1;
    opacity: 0.52;
  }

  @keyframes rb-prism-in {
    from { opacity: 0; transform: scale(0.84); transform-origin: 104px 60px; transform-box: fill-box; }
    to { opacity: 1; transform: scale(1); }
  }

  .rb-ray {
    stroke: var(--ray-c);
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    filter: drop-shadow(0 0 5px var(--ray-c));
    animation: rb-draw 0.55s ease calc(0.4s + var(--ray-i) * 0.14s) forwards;
  }

  .rb-ray.dimmed {
    opacity: 0.2;
    filter: none;
  }

  @keyframes rb-draw {
    to { stroke-dashoffset: 0; }
  }

  .rb-ray-tag {
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.08em;
    opacity: 0;
    animation: rb-tag-in 0.35s ease calc(0.68s + var(--ray-i) * 0.14s) forwards;
  }

  .rb-ray-tag.dimmed {
    opacity: 0.25;
    animation: none;
  }

  @keyframes rb-tag-in {
    to { opacity: 1; }
  }

  .rb-blocked {
    stroke: var(--bad-soft);
    stroke-width: 1.4;
    stroke-dasharray: 4 4;
    opacity: 0.55;
  }

  .rb-blocked-bar {
    stroke: var(--bad);
    stroke-width: 2;
  }

  .rb-blocked-tag {
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.1em;
    fill: var(--bad-pale);
    opacity: 0.78;
  }

  /* ── anodized stance tally telemetry strip ── */
  .tally {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin: 12px 22px 0 24px;
    padding: 9px 11px;
    border-radius: 12px;
    background: rgba(3, 6, 11, 0.68);
    border: 1px solid rgba(122, 160, 210, 0.12);
  }

  .tally-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    letter-spacing: 0.14em;
    padding: 4px 10px;
    border-radius: 999px;
    color: var(--tc);
    border: 1px solid color-mix(in srgb, var(--tc) 48%, transparent);
    background: color-mix(in srgb, var(--tc) 11%, rgba(3, 6, 11, 0.85));
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07);
  }

  .tally-chip::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--tc);
    box-shadow: 0 0 6px var(--tc);
  }

  /* ── keycap-beveled filter bar ── */
  .filter-bar {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    align-items: center;
    padding: 12px 22px 14px 24px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.14);
  }

  .filter-tier {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }

  .f-chip {
    font: inherit;
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.14em;
    padding: 6px 11px;
    border-radius: 999px;
    cursor: pointer;
    color: var(--fc, #9aa9bc);
    border: 1px solid color-mix(in srgb, var(--fc, rgba(122, 160, 210, 0.26)) 44%, transparent);
    background: rgba(4, 8, 14, 0.84);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.06),
      inset 0 -1px 0 rgba(0, 0, 0, 0.45);
    transition: border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
  }

  .f-chip:hover,
  .f-chip:focus-visible {
    outline: none;
    border-color: var(--fc, #67e8f9);
    transform: translateY(-1px);
  }

  .f-chip:active {
    transform: translateY(1px) scale(0.985);
  }

  .f-chip.on {
    color: var(--fc, #67e8f9);
    border-color: var(--fc, #00e5ff);
    background: color-mix(in srgb, var(--fc, #00e5ff) 16%, rgba(4, 8, 14, 0.92));
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.14),
      0 0 15px color-mix(in srgb, var(--fc, #00e5ff) 28%, transparent);
  }

  .f-chip.stance-cycle {
    --fc: var(--warn-hi);
  }

  .f-chip.clear {
    --fc: var(--bad-soft);
  }

  /* ── drawer scroll viewport ── */
  .drawer-body {
    flex: 1;
    overflow-y: auto;
    padding: 16px 22px 18px 24px;
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.3) transparent;
  }

  .drawer-body::-webkit-scrollbar {
    width: 6px;
  }

  .drawer-body::-webkit-scrollbar-thumb {
    background: rgba(103, 232, 249, 0.3);
    border-radius: 999px;
  }

  /* dark state - aperture-framed honest absence */
  .dark-state {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 12px;
    padding: 36px 20px 32px;
    border-radius: 16px;
    border: 1px solid rgba(103, 232, 249, 0.18);
    background:
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) 8px 8px / 8px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) 8px 8px / 1.5px 8px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 8px) 8px / 8px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 8px) 8px / 1.5px 8px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) 8px calc(100% - 8px) / 8px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) 8px calc(100% - 8px) / 1.5px 8px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 8px) calc(100% - 8px) / 8px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.5), rgba(103, 232, 249, 0.5)) calc(100% - 8px) calc(100% - 8px) / 1.5px 8px no-repeat,
      radial-gradient(circle at 50% 34%, rgba(103, 232, 249, 0.08), transparent 65%),
      rgba(3, 6, 11, 0.78);
  }

  .dark-state::before {
    content: "SEALED // WITHHELD";
    font-family: var(--font-mono);
    font-size: 7px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: rgba(148, 182, 226, 0.52);
  }

  .dark-glyph {
    width: 64px;
    height: 64px;
    display: grid;
    place-items: center;
    border-radius: 50%;
    border: 1px dashed rgba(103, 232, 249, 0.28);
    background: radial-gradient(circle, rgba(103, 232, 249, 0.1), rgba(2, 4, 8, 0.9));
    font-size: 32px;
    color: rgba(148, 182, 226, 0.72);
    filter: drop-shadow(0 0 12px rgba(103, 232, 249, 0.26));
  }

  .dark-line {
    margin: 0;
    font-size: 13.5px;
    line-height: 1.62;
    color: var(--sc-azure-84);
    max-width: 38ch;
  }

  .dark-reason {
    font-family: var(--font-mono);
    font-size: 9.5px;
    letter-spacing: 0.08em;
    color: var(--warn-hi);
    border: 1px solid rgba(245, 158, 11, 0.36);
    background: rgba(245, 158, 11, 0.09);
    padding: 6px 11px;
    border-radius: 8px;
  }

  .dark-honest {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: rgba(148, 182, 226, 0.64);
    max-width: 40ch;
  }

  /* ── the forensic evidence rack ── */
  .rack {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .sources {
    display: flex;
    flex-direction: column;
    gap: 18px;
  }

  .filter-empty {
    font-size: 12.5px;
    color: var(--sc-slate-67);
    margin: 0;
    padding: 14px 16px;
    border-radius: 12px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    background: rgba(3, 6, 11, 0.72);
  }

  .inline-clear {
    font: inherit;
    font-weight: 600;
    color: var(--acc-soft);
    background: none;
    border: none;
    cursor: pointer;
    text-decoration: underline;
    padding: 0;
  }

  .tier-block {
    display: flex;
    flex-direction: column;
    gap: 9px;
  }

  .tier-head {
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 8px 12px;
    border-radius: 11px;
    background:
      linear-gradient(95deg, color-mix(in srgb, var(--tier-c) 9%, rgba(3, 6, 11, 0.85)), rgba(3, 6, 11, 0.78));
    border: 1px solid color-mix(in srgb, var(--tier-c) 28%, rgba(122, 160, 210, 0.13));
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
    cursor: help;
  }

  .tier-ray {
    width: 16px;
    height: 3.5px;
    border-radius: 2px;
    background: var(--tier-c);
    box-shadow: 0 0 9px var(--tier-c);
    flex: none;
  }

  .tier-name {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
  }

  .tier-hint {
    font-size: 10px;
    color: rgba(148, 182, 226, 0.58);
    flex: 1;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .tier-count {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--tier-c);
    background: color-mix(in srgb, var(--tier-c) 15%, rgba(2, 4, 8, 0.85));
    border: 1px solid color-mix(in srgb, var(--tier-c) 38%, transparent);
    border-radius: 999px;
    padding: 1.5px 8.5px;
  }

  .source-card {
    display: flex;
    flex-direction: column;
    gap: 8px;
    text-align: left;
    width: 100%;
    font: inherit;
    cursor: pointer;
    padding: 13px 15px;
    border-radius: 14px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-left: 2.5px solid var(--src-c);
    background:
      /* Right-edge viewfinder corner reticles */
      linear-gradient(color-mix(in srgb, var(--src-c) 55%, transparent), color-mix(in srgb, var(--src-c) 55%, transparent)) calc(100% - 7px) 7px / 6px 1px no-repeat,
      linear-gradient(color-mix(in srgb, var(--src-c) 55%, transparent), color-mix(in srgb, var(--src-c) 55%, transparent)) calc(100% - 7px) 7px / 1px 6px no-repeat,
      linear-gradient(color-mix(in srgb, var(--src-c) 55%, transparent), color-mix(in srgb, var(--src-c) 55%, transparent)) calc(100% - 7px) calc(100% - 7px) / 6px 1px no-repeat,
      linear-gradient(color-mix(in srgb, var(--src-c) 55%, transparent), color-mix(in srgb, var(--src-c) 55%, transparent)) calc(100% - 7px) calc(100% - 7px) / 1px 6px no-repeat,
      linear-gradient(95deg, color-mix(in srgb, var(--src-c) 6.5%, rgba(8, 13, 22, 0.84)), rgba(5, 9, 16, 0.9));
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
    opacity: 0;
    animation: source-rise 0.42s cubic-bezier(0.22, 1, 0.36, 1) calc(var(--rise-i) * 0.05s) forwards;
  }

  @keyframes source-rise {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: none; }
  }

  .source-card:hover,
  .source-card:focus-visible {
    outline: none;
    transform: translateX(-2px);
    border-color: var(--src-c);
    background:
      linear-gradient(var(--src-c), var(--src-c)) calc(100% - 7px) 7px / 6px 1px no-repeat,
      linear-gradient(var(--src-c), var(--src-c)) calc(100% - 7px) 7px / 1px 6px no-repeat,
      linear-gradient(var(--src-c), var(--src-c)) calc(100% - 7px) calc(100% - 7px) / 6px 1px no-repeat,
      linear-gradient(var(--src-c), var(--src-c)) calc(100% - 7px) calc(100% - 7px) / 1px 6px no-repeat,
      linear-gradient(95deg, color-mix(in srgb, var(--src-c) 12%, rgba(10, 17, 28, 0.93)), rgba(7, 12, 20, 0.95));
    box-shadow: 0 8px 24px color-mix(in srgb, var(--src-c) 20%, transparent);
  }

  .source-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .publisher {
    font-family: var(--font-mono);
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.09em;
    color: var(--sc-azure-91);
  }

  .stance-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-family: var(--font-mono);
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.12em;
    padding: 3px 8px;
    border-radius: 999px;
    color: var(--sc);
    border: 1px solid color-mix(in srgb, var(--sc) 50%, transparent);
    background: color-mix(in srgb, var(--sc) 11%, rgba(2, 4, 8, 0.84));
    flex: none;
  }

  .stance-chip::before {
    content: "";
    width: 4.5px;
    height: 4.5px;
    border-radius: 50%;
    background: var(--sc);
    box-shadow: 0 0 6px var(--sc);
  }

  .source-title {
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.46;
    color: var(--sc-azure-98);
  }

  .snippet {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    color: var(--sc-slate-67);
    display: -webkit-box;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .snippet.expanded {
    -webkit-line-clamp: unset;
    line-clamp: unset;
  }

  .snippet-toggle {
    align-self: flex-start;
    font-family: var(--font-mono);
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: var(--acc-soft);
    padding: 3px 8px;
    border-radius: 6px;
    border: 1px solid rgba(103, 232, 249, 0.25);
    background: rgba(0, 229, 255, 0.06);
    cursor: pointer;
    transition: border-color 0.2s ease, background 0.2s ease, color 0.2s ease;
  }

  .snippet-toggle:hover {
    color: var(--sc-azure-82);
    border-color: var(--harmos);
    background: rgba(0, 229, 255, 0.12);
  }

  .source-meta {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding-top: 7px;
    border-top: 1px solid rgba(122, 160, 210, 0.11);
  }

  .meta-url {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-family: var(--font-mono);
    font-size: 8.5px;
    color: rgba(148, 182, 226, 0.62);
    max-width: 215px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .meta-url::before {
    content: "↗";
    color: var(--acc-soft);
    opacity: 0.8;
  }

  .meta-fresh {
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.1em;
  }

  .meta-age {
    font-family: var(--font-mono);
    font-size: 8px;
    font-variant-numeric: tabular-nums;
    color: rgba(148, 182, 226, 0.56);
    margin-left: auto;
  }

  /* ── security-hatched merkle evidence root footer ── */
  .drawer-foot {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    padding: 13px 22px 14px 24px;
    border-top: 1px solid rgba(103, 232, 249, 0.2);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(103, 232, 249, 0.025) 0 4px,
        transparent 4px 10px
      ),
      rgba(2, 4, 8, 0.92);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
    font-family: var(--font-mono);
  }

  .foot-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--ok-soft);
  }

  .foot-label::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--ok);
    box-shadow: 0 0 8px var(--ok);
  }

  .foot-hash {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 10px;
    color: var(--acc-soft);
    background: rgba(0, 229, 255, 0.08);
    border: 1px solid rgba(0, 229, 255, 0.22);
    padding: 4px 9px;
    border-radius: 7px;
    cursor: help;
    font-variant-numeric: tabular-nums;
  }

  .foot-hash::before {
    content: "MERKLE";
    font-size: 7px;
    letter-spacing: 0.14em;
    color: rgba(148, 182, 226, 0.66);
    padding-right: 5px;
    border-right: 1px solid rgba(103, 232, 249, 0.22);
  }

  .foot-copy {
    margin-left: auto;
    font: inherit;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: var(--acc-soft);
    background: rgba(8, 14, 24, 0.88);
    border: 1px solid rgba(103, 232, 249, 0.4);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
    border-radius: 8px;
    padding: 6px 12px;
    cursor: pointer;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease;
  }

  .foot-copy:hover,
  .foot-copy:focus-visible {
    outline: none;
    box-shadow: 0 0 16px rgba(0, 229, 255, 0.26);
    border-color: var(--harmos);
    transform: translateY(-1px);
  }

  .foot-copy:active {
    transform: translateY(1px) scale(0.985);
  }

  /* ── mobile ── */
  @media (max-width: 640px) {
    .drawer { width: 100vw; }
    .refraction, .tally { margin-left: 16px; margin-right: 16px; }
    .drawer-head, .filter-bar, .drawer-body, .drawer-foot { padding-left: 16px; padding-right: 16px; }
    .tier-hint { display: none; }
  }

  /* ── reduced motion ── */
  @media (prefers-reduced-motion: reduce) {
    .drawer-veil, .drawer, .rb-beam, .rb-prism, .rb-ray, .rb-ray-tag, .source-card { animation: none; }
    .drawer, .source-card, .rb-prism, .rb-ray-tag { opacity: 1; transform: none; }
    .rb-beam, .rb-ray { stroke-dashoffset: 0; }
  }

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .rb-ray-tag.dimmed { animation: none; }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
