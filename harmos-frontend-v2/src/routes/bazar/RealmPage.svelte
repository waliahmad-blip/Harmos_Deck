<script lang="ts">
  import { pal } from "../../lib/palette.svelte";
  // ═════════════════════════════════════════════════════════════════════
  // RealmPage — 6.3A "The Territory Gate" (18/26 · #/bazar/realm/:slug)
  // The public storefront as a border crossing: two posts and a straight
  // lintel flying the realm's color, the law posted at the gate for all
  // to read before entering, and the listings as the street beyond.
  // Public by design — trust precedes signup.
  // Motifs unique to this screen: post-and-lintel gate, hanging realm
  // banner, stone law slab, street-window listings. Straight beams only —
  // no arch anywhere (the arch belongs to the bazar shell).
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import { gateway } from "../../lib/api";
  import { go } from "../../lib/router.svelte";
  import { fmtMoney, fmtTs, errLine, verdictColor } from "../../lib/bazar.svelte";

  let { slug }: { slug: string } = $props();

  let realm = $state<Record<string, any> | null>(null);
  let shelves = $state<Record<string, any>[]>([]);
  let err = $state("");
  let loading = $state(true);

  const r = $derived(realm?.realm ?? realm ?? {});

  onMount(async () => {
    try {
      realm = await gateway.bazar.realmPage(slug);
      const ls = await gateway.bazar.listings({ realm_slug: slug, limit: 12 });
      shelves = (ls.items ?? ls.listings ?? []) as Record<string, any>[];
    } catch (e) {
      err = errLine(e);
    } finally {
      loading = false;
    }
  });
</script>

{#if loading}
  <div class="bz-empty">OPENING THE REALM…</div>
{:else if err}
  <div class="bz-panel"><div class="bz-err">{err}</div>
    <button class="bz-btn ghost" data-nav onclick={() => go("/bazar")}>BACK TO THE SQUARE</button></div>
{:else}
  <!-- the gate: two posts, one straight lintel, the realm's banner -->
  <section class="tg-gate" style="--rc:{r.brand_color ?? pal("f5f5f5")}">
    <div class="tg-beams" aria-hidden="true">
      <span class="tg-post tg-post-l"></span>
      <span class="tg-post tg-post-r"></span>
      <span class="tg-lintel"></span>
      <span class="tg-banner">
        <i>{slug.toUpperCase()}</i>
      </span>
    </div>
    <div class="tg-under">
      <h2 class="bz-title" style="font-size:22px">{r.name ?? slug}</h2>
      {#if r.tagline}<p class="bz-sub">{r.tagline}</p>{/if}
      <dl class="bz-mt">
        <div class="bz-kv"><dt>MEMBERS</dt><dd>{r.member_count ?? "—"}</dd></div>
        <div class="bz-kv"><dt>SEALED DEALS</dt><dd>{r.deal_count ?? "—"}</dd></div>
        <div class="bz-kv"><dt>TITHE COVENANT</dt><dd>{r.fee_pct != null ? `${r.fee_pct}% per sealed deal` : "unarmed"}</dd></div>
        <div class="bz-kv"><dt>OWNER VERDICT</dt>
          <dd style="color:{verdictColor(r.owner_verdict)}">{r.owner_verdict != null ? `V${r.owner_verdict}` : "—"}</dd></div>
        <div class="bz-kv"><dt>FOUNDED</dt><dd>{fmtTs(r.created_at)}</dd></div>
      </dl>
    </div>
  </section>

  {#if r.rules}
    <!-- the law, posted at the gate where all must pass it -->
    <section class="bz-panel bz-mt tg-slab">
      <span class="bz-label">THE REALM'S LAW — POSTED AT THE GATE</span>
      <p class="tg-rules">{r.rules}</p>
    </section>
  {/if}

  <!-- the street beyond -->
  <section class="bz-panel bz-mt">
    <h3 class="bz-title" style="font-size:12px">THE STREET BEYOND — ON THE SHELVES</h3>
    {#if shelves.length === 0}
      <div class="bz-empty">THE SHELVES ARE BARE — this realm's first listing is one enter away.</div>
    {:else}
      <div class="bz-grid three bz-mt">
        {#each shelves as c, i (c.listing_id)}
          <button class="tg-window" data-nav style="--i:{i}; --rc:{r.brand_color ?? pal("f5f5f5")}"
                  onclick={() => go(`/bazar/listing/${c.listing_id}`)}>
            <span class="tg-window-title">{c.title}</span>
            <span class="tg-window-sill" aria-hidden="true"></span>
            <span class="tg-window-price">{fmtMoney(c.price, c.currency)}</span>
          </button>
        {/each}
      </div>
    {/if}
  </section>
{/if}

<style>
  /* ── the gate ────────────────────────────────────────────────────── */
  .tg-gate {
    position: relative; border: 1px solid var(--line); border-radius: 12px;
    background: rgb(var(--pal-ffffff) / 0.015);
    padding: 118px 20px 18px; overflow: hidden;
  }
  .tg-beams { position: absolute; inset: 0; pointer-events: none; }
  .tg-post {
    position: absolute; top: 14px; bottom: auto; width: 8px; height: 86px;
    background: linear-gradient(180deg, var(--rc), rgb(var(--pal-020406) / 0.9));
    border-radius: 3px; opacity: 0.85;
    animation: tg-rise var(--silk-4) var(--silk-out) both;
  }
  .tg-post-l { left: 9%; }
  .tg-post-r { right: 9%; }
  .tg-lintel {
    position: absolute; top: 14px; left: 6%; right: 6%; height: 10px;
    background: linear-gradient(180deg, var(--rc), rgb(var(--pal-020406) / 0.85));
    border-radius: 3px; opacity: 0.9;
    transform-origin: left center;
    animation: tg-lintel-on var(--silk-4) var(--silk-out) both;
    animation-delay: 120ms;
  }
  @keyframes tg-rise {
    from { transform: scaleY(0); transform-origin: bottom; opacity: 0; }
    to   { transform: scaleY(1); opacity: 0.85; }
  }
  @keyframes tg-lintel-on {
    from { transform: scaleX(0); opacity: 0; }
    to   { transform: scaleX(1); opacity: 0.9; }
  }
  .tg-banner {
    position: absolute; top: 24px; left: 50%; transform: translateX(-50%);
    width: 108px; padding: 12px 0 18px;
    display: grid; place-items: center;
    background: linear-gradient(180deg, color-mix(in srgb, var(--rc) 34%, transparent), rgb(var(--pal-020406) / 0.4));
    border: 1px solid color-mix(in srgb, var(--rc) 55%, transparent);
    border-top: none;
    clip-path: polygon(0 0, 100% 0, 100% 82%, 50% 100%, 0 82%);
    transform-origin: top center;
    animation: tg-banner-drop var(--silk-4) var(--silk-out) both;
    animation-delay: 260ms;
  }
  .tg-banner i {
    font-style: normal; font-family: var(--font-mono);
    font-size: 9px; letter-spacing: 2px; font-weight: 700;
    color: var(--rc); writing-mode: initial;
  }
  @keyframes tg-banner-drop {
    from { transform: translateX(-50%) scaleY(0); }
    to   { transform: translateX(-50%) scaleY(1); }
  }
  .tg-under { position: relative; }

  /* ── the law slab ────────────────────────────────────────────────── */
  .tg-slab {
    border-top: 3px solid var(--bz-gold-line);
    background:
      linear-gradient(180deg, rgb(var(--pal-ffffff) / 0.025), rgb(var(--pal-ffffff) / 0.008));
  }
  .tg-rules {
    font-size: 12px; color: var(--ink); line-height: 1.75;
    white-space: pre-wrap; margin: 8px 0 0;
  }

  /* ── street windows ──────────────────────────────────────────────── */
  .tg-window {
    display: flex; flex-direction: column; gap: 8px; text-align: left;
    background: rgb(var(--pal-ffffff) / 0.02); border: 1px solid var(--line);
    border-radius: 10px 10px 4px 4px; padding: 14px 14px 12px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    animation: tg-window-in var(--silk-3) var(--silk-out) both;
    animation-delay: calc(var(--i) * var(--silk-stagger));
    transition: border-color var(--silk-2) var(--silk-out),
                transform var(--silk-2) var(--silk-out);
  }
  @keyframes tg-window-in {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
  }
  .tg-window:hover { border-color: color-mix(in srgb, var(--rc) 55%, transparent); transform: translateY(-2px); }
  .tg-window-title { font-size: 12.5px; line-height: 1.4; }
  .tg-window-sill {
    height: 3px; border-radius: 2px; margin-top: auto;
    background: linear-gradient(90deg, var(--rc), transparent 80%);
    opacity: 0.6;
  }
  .tg-window-price { font-size: 14px; color: var(--bz-gold-ink); font-weight: 600; }

  @media (prefers-reduced-motion: reduce) {
    .tg-post, .tg-lintel, .tg-banner, .tg-window { animation: none; }
    .tg-window { transition: none; }
  }
</style>
