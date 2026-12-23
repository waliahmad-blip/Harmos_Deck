<script lang="ts">
  import { onMount } from "svelte";
  import { api, gateway } from "../lib/api";
  import { feedBadge, treeBadge, signerBadge, revocationBadge, type Badge } from "../lib/bootStatus";
  type Card = { key: string; title: string; badge: Badge; live: boolean };
  let cards = $state<Card[]>([]);
  let loaded = $state(false);
  async function pull(path: string): Promise<Record<string, unknown> | null> {
    try { return await api.request<Record<string, unknown>>(path); } catch { return null; }
  }
  async function refresh(): Promise<void> {
    const [trees, signers, news, rev] = await Promise.all([
      gateway.trees.list().catch(() => null), pull("/v1/bazar/signers"), pull("/v1/oracle/news/health"), gateway.verify.revocationList().catch(() => null),
    ]);
    const day = (trees?.day ?? trees ?? {}) as Record<string, unknown>;
    cards = [
      { key: "tree", title: "DAILY LOG", badge: treeBadge(day.root, day.size), live: trees !== null },
      { key: "signers", title: "TRUSTED SIGNERS", badge: signerBadge(signers?.signers), live: signers !== null },
      { key: "news", title: "NEWS FEED", badge: feedBadge(news?.feed_mode), live: news !== null },
      { key: "rev", title: "REVOKED KEYS", badge: revocationBadge(rev), live: rev !== null },
    ];
    loaded = true;
  }
  onMount(() => {
    void refresh();
    const t = setInterval(() => { if (!document.hidden) void refresh(); }, 30000);
    return () => clearInterval(t);
  });
</script>
<section class="bsp" aria-label="System status">
  <h3 class="bsp-head mono">LIVE SYSTEM STATUS</h3>
  <div class="bsp-grid" role="status" aria-live="polite">
    {#if !loaded}
      {#each Array(4) as _, i (i)}<div class="bsp-card bsp-skel" style="--i:{i}"></div>{/each}
    {:else}
      {#each cards as c, i (c.key)}
        <div class="bsp-card" data-tone={c.badge.tone} style="--i:{i}">
          <span class="bsp-title mono">{c.title}</span>
          <span class="bsp-label mono">{c.badge.label}</span>
          <span class="bsp-detail">{c.badge.detail}</span>
          <span class="bsp-src mono">{c.live ? "LIVE" : "UNAVAILABLE"}</span>
          <span class="sr-only">{c.badge.announce}</span>
        </div>
      {/each}
    {/if}
  </div>
</section>
<style>
  .bsp { margin-top: 1rem; }
  .bsp-head { font-size: .7rem; letter-spacing: .12em; opacity: .7; margin: 0 0 .5rem; }
  .bsp-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: .5rem; }
  .bsp-card { display: flex; flex-direction: column; gap: .2rem; padding: .6rem .7rem;
    border: 1px solid color-mix(in srgb, var(--intel) 22%, transparent); border-radius: .5rem;
    background: color-mix(in srgb, var(--intel) 6%, transparent);
    animation: bsp-in .4s ease both; animation-delay: calc(var(--i) * 70ms); transition: border-color .15s, transform .15s; }
  .bsp-card:hover { border-color: var(--intel); transform: translateY(-1px); }
  .bsp-card[data-tone="ok"] .bsp-label { color: var(--proof); }
  .bsp-card[data-tone="warn"] .bsp-label { color: var(--amber); }
  .bsp-card[data-tone="neutral"] .bsp-label { color: var(--intel); opacity: .8; }
  .bsp-title { font-size: .6rem; letter-spacing: .1em; opacity: .6; }
  .bsp-label { font-size: .95rem; font-variant-numeric: tabular-nums; }
  .bsp-detail { font-size: .7rem; opacity: .75; }
  .bsp-src { font-size: .55rem; letter-spacing: .08em; opacity: .5; }
  .bsp-skel { min-height: 4.5rem; background: color-mix(in srgb, var(--intel) 10%, transparent); animation: bsp-pulse 1.2s ease-in-out infinite; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  @keyframes bsp-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  @keyframes bsp-pulse { 0%,100% { opacity: .5; } 50% { opacity: 1; } }
  @media (prefers-reduced-motion: reduce) { .bsp-card, .bsp-skel { animation: none; } .bsp-card:hover { transform: none; } }
</style>
