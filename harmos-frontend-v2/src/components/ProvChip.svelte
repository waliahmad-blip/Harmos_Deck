<script lang="ts">
  import { link } from "../lib/live.svelte";

  type ProvSource = "live" | "sim" | "mock";

  let {
    source,
    title,
  }: {
    source?: ProvSource;
    title?: string;
  } = $props();

  const resolved = $derived<ProvSource>(source ?? (link.gatewayUp ? "live" : "mock"));
  const text = $derived(resolved === "live" ? "LIVE" : resolved === "sim" ? "SIM" : "MOCK");
  const tip = $derived(
    title ??
      (resolved === "live"
        ? "Live gateway"
        : resolved === "sim"
          ? "Checking gateway"
          : "Offline — no mock evidence"),
  );
</script>

<span class="chip chip-{resolved} prov-chip" data-prov={resolved} title={tip} aria-label="Source {text}">
  {text}
</span>

<style>
  .prov-chip {
    display: inline-flex;
    align-items: center;
    vertical-align: middle;
    white-space: nowrap;
    flex: none;
  }
</style>
