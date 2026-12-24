<script lang="ts">
  import { link } from "../lib/live.svelte";

  type ProvSource = "live" | "sim" | "mock" | "error";

  let {
    source,
    title,
  }: {
    source?: ProvSource;
    title?: string;
  } = $props();

  const resolved = $derived<ProvSource>(source ?? (link.gatewayUp ? "live" : "mock"));
  const text = $derived(resolved === "live" ? "LIVE" : resolved === "sim" ? "SIM" : resolved === "error" ? "ERR" : "MOCK");
  const tip = $derived(
    title ??
      (resolved === "live"
        ? "Live gateway"
        : resolved === "sim"
          ? "Checking gateway"
          : resolved === "error"
            ? "Request failed — retry"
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
  .prov-chip.chip-error {
    color: var(--alert);
    background: var(--alert-dim, rgba(255, 77, 94, 0.14));
    border: 1px solid rgba(255, 77, 94, 0.45);
  }
</style>
