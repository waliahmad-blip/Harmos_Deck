<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // EvidenceDrawer — the source drawer (Ask screen 3/6 · routes/ask/)
  // ─────────────────────────────────────────────────────────────────────
  // The "show your work" surface. Every source the pipeline retrieved,
  // grouped on a TIER SPINE: T1 institutions at the top, community
  // chatter at the bottom, spam excluded (it never reaches this list —
  // the backend drops T5 before persistence).
  //
  // LAYOUT DOCTRINE
  //   desktop (≥900px) — right-side drawer, 420px, slides in
  //   mobile  (<900px) — bottom sheet, 85dvh max, rises up
  // Same markup, two geometries, one media query seam.
  //
  // NEW MOTIF (deck-clean): PRISM REFRACTION — at the drawer's head,
  // one white beam (the raw question) strikes a prism and fans out
  // into one colored ray per source tier: T1 sapphire, T2 proof-cyan,
  // T3 violet, T4 dim grey. Ray thickness follows the tier's source
  // count; T5 spam is drawn as a BLOCKED stub because the pipeline
  // drops it before this list — doctrine, shown, not hidden. Filter
  // the rack and the unselected rays dim, so the header always
  // mirrors the filtering truthfully. No spine, no shards: this
  // drawer owns refraction.
  //
  // HONESTY CONTRACT
  //   · A source row shows ONLY what the pipeline served: url, title,
  //     publisher, tier, stance, freshness, snippet, age.
  //   · Stance is the pipeline's own judgment, labeled as such.
  //   · Clicking a source opens the real URL in a new tab, and the
  //     click is telemetered (evidence_source_clicked) — the trust
  //     funnel's most important signal.
  //   · When the seam is dark, the drawer says so plainly and shows
  //     NOTHING else — an empty drawer with an honest sentence beats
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

  // ── tier grouping — the rack's order, top tier first ──────────────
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

  // ── PRISM REFRACTION — the header's ray geometry ──────────────────
  // One white beam in at the left; one ray per tier out at the right.
  // Rays fan from the prism apex (116, 60) to the right edge, spread
  // evenly between y=18 and y=102 in tier order (T1 highest). Stroke
  // width follows the tier's source count — the ray IS the tally.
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

  /** A ray dims when the tier filter excludes it — the header never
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
      case "t3": return "var(--noorix)";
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

  /** Escape closes the drawer — the veil click does too. */
  function onKeydown(e: KeyboardEvent): void {
    if (e.key === "Escape" && open) onClose();
  }

  // ── the filter bar — narrow the rack by tier or stance ────────────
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

  // ── copy the evidence root — the receipt's second hash, visible ───
  let rootCopied = $state(false);

  async function copyRoot(): Promise<void> {
    if (!evidenceRoot) return;
    try {
      await navigator.clipboard.writeText(evidenceRoot);
      rootCopied = true;
      setTimeout(() => (rootCopied = false), 2000);
    } catch { /* clipboard unavailable — the title attr still shows */ }
  }

  // ── snippet expansion — clamped to 3 lines, expandable per card ───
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

    <!-- ── PRISM REFRACTION — one beam in, one ray per tier out ────
         The raw question is the white beam; the prism splits it into
         the tiers that actually carried the answer. Ray thickness =
         source count. T5 is drawn as a blocked stub: the pipeline
         drops spam before it ever reaches this list. -->
    {#if available && evidence.length > 0}
      <div class="refraction" aria-hidden="true">
        <svg class="refraction-svg" viewBox="0 0 320 120">
          <!-- the incoming beam — the question itself -->
          <line
            class="rb-beam"
            x1="6" y1="60" x2="92" y2="60"
            pathLength="100"
          />

          <!-- the prism -->
          <path class="rb-prism" d="M92 36 L92 84 L116 60 Z" />
          <line class="rb-prism-edge" x1="92" y1="36" x2="116" y2="60" />
          <line class="rb-prism-edge" x1="92" y1="84" x2="116" y2="60" />

          <!-- the refracted rays — one per tier that carried sources -->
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

          <!-- the blocked stub — T5 spam, dropped before this list -->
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
            The evidence seam was dark for this query — no sources were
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
                No sources match that filter —
                <button class="inline-clear" onclick={clearFilters}>
                  clear it
                </button>
              </p>
            {/if}
            {#each filteredGroups as g}
              <div class="tier-block">
                <div class="tier-head" style="--tier-c: {tierToken(g.tier)}"
                     title="{tierFace(g.tier).label} — {tierFace(g.tier).hint}">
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
                      <span class="publisher">{item.publisher || "—"}</span>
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

<style>
  /* ── the veil ────────────────────────────────────────────────────── */
  .drawer-veil {
    position: fixed;
    inset: 0;
    background: rgb(var(--pal-05070c) / 0.6);
    backdrop-filter: blur(3px);
    -webkit-backdrop-filter: blur(3px);
    z-index: 50;
    animation: veil-in 0.25s ease both;
  }

  @keyframes veil-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  /* ── the drawer — desktop geometry (right side) ──────────────────── */
  .drawer {
    position: fixed;
    top: 0;
    right: 0;
    bottom: 0;
    width: min(440px, 100vw);
    z-index: 51;
    display: flex;
    flex-direction: column;
    border-left: 1px solid var(--line-strong);
    border-radius: 0;
    animation: drawer-slide 0.38s cubic-bezier(0.25, 1, 0.4, 1) both;
  }

  @keyframes drawer-slide {
    from { transform: translateX(60px); opacity: 0; }
    to { transform: translateX(0); opacity: 1; }
  }

  /* ── header ──────────────────────────────────────────────────────── */
  .drawer-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    padding: 20px 20px 14px;
    border-bottom: 1px solid var(--line-plain);
  }

  .drawer-title-block {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .drawer-head h2 {
    margin: 0;
    font-family: var(--font-mono);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.26em;
    color: var(--ink);
  }

  .drawer-sub {
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
  }

  .drawer-close {
    width: 32px;
    height: 32px;
    border-radius: 9px;
    border: 1px solid var(--line);
    background: transparent;
    color: var(--ink-dim);
    font-size: 17px;
    line-height: 1;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .drawer-close:hover {
    color: var(--alert);
    border-color: var(--alert);
    box-shadow: 0 0 12px rgb(var(--pal-ff4d5e) / 0.2);
  }

  /* ── the stance tally strip ──────────────────────────────────────── */
  .tally {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    padding: 12px 20px;
    border-bottom: 1px solid var(--line-plain);
  }

  .tally-chip {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--tc);
    border: 1px solid color-mix(in srgb, var(--tc) 40%, transparent);
    background: color-mix(in srgb, var(--tc) 7%, transparent);
    padding: 4px 9px;
    border-radius: 7px;
  }

  /* ── the body ────────────────────────────────────────────────────── */
  .drawer-body {
    flex: 1;
    overflow-y: auto;
    padding: 16px 16px 20px 12px;
    scrollbar-width: thin;
    scrollbar-color: var(--line-strong) transparent;
  }

  .rack {
    min-height: 100%;
  }

  /* ── PRISM REFRACTION — this drawer's signature ──────────────────── */
  .refraction {
    border-bottom: 1px solid var(--line-plain);
    background:
      radial-gradient(
        120% 160% at 12% 50%,
        rgb(var(--pal-e8ecf1) / 0.04),
        transparent 55%
      );
  }

  .refraction-svg {
    display: block;
    width: 100%;
    height: 108px;
  }

  /* the incoming beam — the question itself, plain white ink */
  .rb-beam {
    stroke: var(--ink);
    stroke-width: 2.4;
    stroke-linecap: round;
    stroke-dasharray: 100;
    animation: rb-draw 0.5s ease-out both;
    filter: drop-shadow(0 0 4px rgb(var(--pal-e8ecf1) / 0.5));
  }

  /* the prism — glass face, faint engraved edges */
  .rb-prism {
    fill: rgb(var(--pal-e8ecf1) / 0.05);
    stroke: var(--ink-faint);
    stroke-width: 1;
    animation: rb-prism-in 0.4s ease 0.35s both;
  }

  .rb-prism-edge {
    stroke: rgb(var(--pal-e8ecf1) / 0.25);
    stroke-width: 0.6;
    animation: rb-prism-in 0.4s ease 0.35s both;
  }

  @keyframes rb-prism-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  /* the refracted rays — each draws out of the apex in tier order,
     staggered, thickness = source count (set inline) */
  .rb-ray {
    stroke: var(--ray-c);
    stroke-linecap: round;
    stroke-dasharray: 100;
    animation: rb-draw 0.55s ease-out
      calc(0.45s + var(--ray-i) * 0.16s) both;
    filter: drop-shadow(0 0 4px var(--ray-c));
    transition: opacity 0.35s ease;
  }

  .rb-ray.dimmed,
  .rb-ray-tag.dimmed {
    opacity: 0.14;
  }

  @keyframes rb-draw {
    from { stroke-dashoffset: 100; }
    to { stroke-dashoffset: 0; }
  }

  .rb-ray-tag {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.1em;
    animation: rb-tag-in 0.4s ease
      calc(0.75s + var(--ray-i) * 0.16s) both;
    transition: opacity 0.35s ease;
  }

  /* the blocked stub — T5 spam never racks; the dash says "dropped" */
  .rb-blocked {
    stroke: var(--ink-faint);
    stroke-width: 1.4;
    stroke-linecap: round;
    stroke-dasharray: 100;
    animation: rb-draw 0.4s ease-out
      calc(0.45s + var(--ray-i) * 0.16s) both;
    opacity: 0.55;
  }

  .rb-blocked-bar {
    stroke: var(--alert);
    stroke-width: 1.6;
    stroke-linecap: round;
    animation: rb-prism-in 0.3s ease
      calc(0.8s + var(--ray-i) * 0.16s) both;
  }

  .rb-blocked-tag {
    font-family: var(--font-mono);
    font-size: 7.5px;
    letter-spacing: 0.12em;
    fill: var(--ink-faint);
    animation: rb-tag-in 0.4s ease
      calc(0.8s + var(--ray-i) * 0.16s) both;
  }

  @keyframes rb-tag-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  /* ── the specimen rack ───────────────────────────────────────────── */
  .sources {
    display: flex;
    flex-direction: column;
    gap: 16px;
    min-width: 0;
  }

  .tier-block {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .tier-head {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: help;
  }

  /* the ray lead-in — each tier block opens with a short ray in its
     own color, the refraction continued down into the rack */
  .tier-ray {
    flex: none;
    width: 26px;
    height: 2px;
    border-radius: 1px;
    background: linear-gradient(
      90deg,
      var(--tier-c, var(--line)),
      color-mix(in srgb, var(--tier-c, var(--line)) 25%, transparent)
    );
    box-shadow: 0 0 6px var(--tier-c, transparent);
    animation: tier-ray-in 0.45s ease-out both;
  }

  @keyframes tier-ray-in {
    from { transform: scaleX(0); transform-origin: left; opacity: 0; }
    to { transform: scaleX(1); transform-origin: left; opacity: 1; }
  }

  .tier-name {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.2em;
  }

  .tier-count {
    margin-left: auto;
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--ink-faint);
    border: 1px solid var(--line);
    border-radius: 999px;
    padding: 1px 7px;
  }

  .tier-hint {
    font-size: 11px;
    color: var(--ink-faint);
  }

  /* ── the source card ─────────────────────────────────────────────── */
  .source-card {
    display: flex;
    flex-direction: column;
    gap: 7px;
    text-align: left;
    padding: 12px 14px;
    border: 1px solid var(--line);
    border-left: 3px solid var(--src-c, var(--line));
    border-radius: 12px;
    background: rgb(var(--pal-0d1520) / 0.55);
    cursor: pointer;
    transition: border-color 0.22s ease, box-shadow 0.22s ease,
                transform 0.22s ease;
    animation: card-rise 0.45s cubic-bezier(0.25, 1, 0.4, 1) both;
    animation-delay: calc(var(--rise-i, 0) * 55ms);
  }

  @keyframes card-rise {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }

  .source-card:hover {
    border-color: color-mix(in srgb, var(--src-c, var(--proof)) 55%, transparent);
    box-shadow: 0 0 16px color-mix(in srgb, var(--src-c, var(--proof)) 14%, transparent);
    transform: translateY(-1px);
  }

  .source-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .publisher {
    font-family: var(--font-mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--ink);
    text-transform: uppercase;
  }

  .stance-chip {
    flex: none;
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--sc);
    border: 1px solid color-mix(in srgb, var(--sc) 45%, transparent);
    background: color-mix(in srgb, var(--sc) 8%, transparent);
    padding: 2.5px 7px;
    border-radius: 6px;
  }

  .source-title {
    font-family: var(--font-body);
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--ink);
  }

  .snippet {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.6;
    color: var(--ink-dim);
    display: -webkit-box;
    line-clamp: 3;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .snippet.expanded {
    display: block;
    overflow: visible;
  }

  .snippet-toggle {
    align-self: flex-start;
    font-family: var(--font-mono);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--proof);
    background: none;
    border: none;
    padding: 2px 0;
    cursor: pointer;
    border-bottom: 1px dashed rgb(var(--pal-4aeff7) / 0.4);
    display: inline-block;
  }

  .snippet-toggle:focus-visible {
    outline: 2px solid var(--proof);
    outline-offset: 2px;
  }

  .snippet-toggle:hover {
    color: var(--ink);
  }

  /* ── focus visibility ────────────────────────────────────────────── */
  .source-card:focus-visible,
  .f-chip:focus-visible,
  .drawer-close:focus-visible,
  .foot-copy:focus-visible {
    outline: 2px solid var(--proof);
    outline-offset: 2px;
  }

  /* ── print: the rack becomes a reading list ──────────────────────── */
  @media print {
    .drawer {
      position: static;
      width: 100%;
      border: none;
      animation: none;
    }

    .drawer-veil,
    .drawer-close,
    .filter-bar,
    .foot-copy {
      display: none;
    }

    .source-card {
      border: 1px solid rgb(var(--pal-888888));
      animation: none;
      break-inside: avoid;
    }

    .snippet {
      display: block;
      overflow: visible;
    }
  }

  .source-meta {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
    font-family: var(--font-mono);
    font-size: 9px;
    letter-spacing: 0.04em;
  }

  .meta-url {
    color: var(--ink-faint);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    max-width: 55%;
  }

  .meta-fresh {
    font-weight: 700;
    letter-spacing: 0.12em;
  }

  .meta-age {
    color: var(--ink-faint);
  }

  /* ── the filter bar ──────────────────────────────────────────────── */
  .filter-bar {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    padding: 10px 20px;
    border-bottom: 1px solid var(--line-plain);
  }

  .filter-tier {
    display: flex;
    gap: 5px;
  }

  .f-chip {
    font-family: var(--font-mono);
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--ink-faint);
    background: transparent;
    border: 1px solid var(--line);
    border-radius: 6px;
    padding: 4px 8px;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .f-chip:hover {
    color: var(--ink);
    border-color: var(--line-strong);
  }

  .f-chip.on {
    color: var(--fc, var(--proof));
    border-color: color-mix(in srgb, var(--fc, var(--proof)) 55%, transparent);
    background: color-mix(in srgb, var(--fc, var(--proof)) 9%, transparent);
  }

  .stance-cycle.on {
    --fc: var(--amber);
  }

  .f-chip.clear {
    color: var(--alert);
    border-color: rgb(var(--pal-ff4d5e) / 0.35);
  }

  .filter-empty {
    margin: 18px 6px;
    font-size: 13px;
    color: var(--ink-dim);
  }

  .inline-clear {
    background: none;
    border: none;
    padding: 0;
    font: inherit;
    color: var(--proof);
    cursor: pointer;
    border-bottom: 1px dashed rgb(var(--pal-4aeff7) / 0.5);
  }

  .foot-copy {
    margin-left: auto;
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--proof);
    background: transparent;
    border: 1px solid rgb(var(--pal-4aeff7) / 0.35);
    border-radius: 6px;
    padding: 4px 9px;
    cursor: pointer;
    transition: all 0.2s ease;
  }

  .foot-copy:hover {
    box-shadow: 0 0 10px var(--proof-glow);
  }

  /* ── the dark state — honest emptiness ───────────────────────────── */
  .dark-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 14px;
    padding: 48px 28px;
    text-align: center;
  }

  .dark-glyph {
    font-size: 34px;
    color: var(--amber);
    text-shadow: 0 0 18px var(--amber-glow);
    animation: dark-pulse 3s ease-in-out infinite;
  }

  @keyframes dark-pulse {
    0%, 100% { opacity: 0.5; }
    50% { opacity: 1; }
  }

  .dark-line {
    margin: 0;
    font-size: 14px;
    line-height: 1.6;
    color: var(--ink);
  }

  .dark-reason {
    font-family: var(--font-mono);
    font-size: 10px;
    color: var(--amber);
    background: var(--amber-dim);
    padding: 4px 10px;
    border-radius: 6px;
  }

  .dark-honest {
    margin: 0;
    font-size: 12.5px;
    line-height: 1.6;
    color: var(--ink-dim);
  }

  /* ── the footer ──────────────────────────────────────────────────── */
  .drawer-foot {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 12px 20px;
    border-top: 1px dashed var(--line-plain);
  }

  .foot-label {
    font-family: var(--font-mono);
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--ink-faint);
  }

  .foot-hash {
    font-family: var(--font-mono);
    font-size: 10.5px;
    color: var(--proof);
    background: var(--proof-dim);
    padding: 3px 8px;
    border-radius: 6px;
    cursor: help;
  }

  /* ── mobile: bottom sheet geometry ───────────────────────────────── */
  @media (max-width: 899px) {
    .drawer {
      top: auto;
      left: 0;
      right: 0;
      bottom: 0;
      width: 100%;
      max-height: 85dvh;
      border-left: none;
      border-top: 1px solid var(--line-strong);
      border-radius: 20px 20px 0 0;
      animation-name: sheet-rise;
    }

    @keyframes sheet-rise {
      from { transform: translateY(70px); opacity: 0; }
      to { transform: translateY(0); opacity: 1; }
    }

    /* the grab handle — the sheet's affordance */
    .drawer::before {
      content: "";
      position: absolute;
      top: 8px;
      left: 50%;
      transform: translateX(-50%);
      width: 44px;
      height: 4px;
      border-radius: 2px;
      background: var(--line-strong);
    }

    .drawer-head {
      padding-top: 26px;
    }

    .refraction-svg {
      height: 92px;
    }

    .meta-url {
      max-width: 100%;
    }
  }

  /* ── reduced motion: the refraction is fully drawn, the physics
     gone — beam, rays and rack simply appear in their final state ── */
  @media (prefers-reduced-motion: reduce) {
    .drawer,
    .drawer-veil,
    .source-card,
    .dark-glyph {
      animation: none;
    }

    .rb-beam,
    .rb-ray,
    .rb-blocked {
      animation: none;
      stroke-dashoffset: 0;
    }

    .rb-prism,
    .rb-prism-edge,
    .rb-ray-tag,
    .rb-blocked-bar,
    .rb-blocked-tag,
    .tier-ray {
      animation: none;
    }
  }
</style>
