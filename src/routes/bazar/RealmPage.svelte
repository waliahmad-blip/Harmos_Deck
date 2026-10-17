<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // RealmPage — the public storefront (18/26 · #/bazar/realm/:slug)
  // What the world sees: the realm's law, its tithe covenant, its sealed
  // numbers, its listings on the shelf. Public by design — trust
  // precedes signup.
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
  <section class="bz-panel rp-hero" style="--rc:{r.brand_color ?? "#f59e0b"}">
    <span class="bz-state-chip" style="color:var(--rc)">REALM · {slug.toUpperCase()}</span>
    <h2 class="bz-title bz-mt" style="font-size:22px">{r.name ?? slug}</h2>
    {#if r.tagline}<p class="bz-sub">{r.tagline}</p>{/if}
    <dl class="bz-mt">
      <div class="bz-kv"><dt>MEMBERS</dt><dd>{r.member_count ?? "—"}</dd></div>
      <div class="bz-kv"><dt>SEALED DEALS</dt><dd>{r.deal_count ?? "—"}</dd></div>
      <div class="bz-kv"><dt>TITHE COVENANT</dt><dd>{r.fee_pct != null ? `${r.fee_pct}% per sealed deal` : "unarmed"}</dd></div>
      <div class="bz-kv"><dt>OWNER VERDICT</dt>
        <dd style="color:{verdictColor(r.owner_verdict)}">{r.owner_verdict != null ? `V${r.owner_verdict}` : "—"}</dd></div>
      <div class="bz-kv"><dt>FOUNDED</dt><dd>{fmtTs(r.created_at)}</dd></div>
    </dl>
    {#if r.rules}
      <span class="bz-label">THE REALM'S LAW</span>
      <p class="rp-rules">{r.rules}</p>
    {/if}
  </section>

  <section class="bz-panel bz-mt">
    <h3 class="bz-title" style="font-size:12px">ON THE SHELVES</h3>
    {#if shelves.length === 0}
      <div class="bz-empty">THE SHELVES ARE BARE — this realm's first listing is one enter away.</div>
    {:else}
      <div class="bz-grid three bz-mt">
        {#each shelves as c (c.listing_id)}
          <button class="rp-card" data-nav onclick={() => go(`/bazar/listing/${c.listing_id}`)}>
            <span class="rp-card-title">{c.title}</span>
            <span class="rp-card-price">{fmtMoney(c.price, c.currency)}</span>
          </button>
        {/each}
      </div>
    {/if}
  </section>
{/if}

<style>
  .rp-hero { border-top: 2px solid var(--rc); }
  .rp-rules { font-size: 12px; color: var(--ink); line-height: 1.7; white-space: pre-wrap; margin: 6px 0 0; }
  .rp-card {
    display: flex; flex-direction: column; gap: 8px; text-align: left;
    background: rgba(255, 255, 255, 0.02); border: 1px solid var(--line);
    border-radius: 10px; padding: 14px; cursor: pointer;
    font-family: inherit; color: var(--ink);
    transition: border-color 0.2s, transform 0.15s;
  }
  .rp-card:hover { border-color: rgba(245, 158, 11, 0.4); transform: translateY(-2px); }
  .rp-card-title { font-size: 12.5px; line-height: 1.4; }
  .rp-card-price { font-size: 14px; color: #f5c66b; font-weight: 600; }
</style>
