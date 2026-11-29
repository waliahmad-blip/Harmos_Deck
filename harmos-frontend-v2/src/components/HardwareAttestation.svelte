<script lang="ts">
  // Citadel's root of trust, stated as it is. A simulated TPM is labelled
  // simulated: a PCR bank with no hardware behind it is a log, not an attestation.
  import { loadPuf, loadCalibration, loadEntropy, loadPcr,
           type PufFingerprint, type PufCalibration, type EntropyHealth, type PcrBank } from "../lib/attest";
  import { statusTone, hammingBias, stabilityTone, digestGlyph, epochLabel, shortHex } from "../lib/attestFormat";

  let puf = $state<PufFingerprint | null>(null);
  let cal = $state<PufCalibration | null>(null);
  let ent = $state<EntropyHealth | null>(null);
  let pcr = $state<PcrBank | null>(null);
  let live = $state(false);
  let why = $state("");
  let copied = $state("");
  let announce = $state("");

  const tone = $derived(statusTone(ent?.health_status));
  const bias = $derived(hammingBias(cal?.hamming_weight_mean));
  const stab = $derived(stabilityTone(cal?.intra_chip_bitflip_pct));
  const glyph = $derived(digestGlyph(puf?.silicon_fingerprint_sha512));
  const registers = $derived(Object.entries(pcr?.pcr_registers ?? {}).sort((a, b) => Number(a[0]) - Number(b[0])));
  const realTpm = $derived(pcr?.hardware_tpm_active === true);

  async function refresh(): Promise<void> {
    const [a, b, c, d] = await Promise.all([loadPuf(), loadCalibration(), loadEntropy(), loadPcr()]);
    live = [a, b, c, d].some((x) => x.source === "live");
    puf = a.value; cal = b.value; ent = c.value; pcr = d.value;
    why = [a, b, c, d].find((x) => x.source !== "live")?.reason ?? "";
    announce = live ? "Attestation loaded." : `Attestation: ${why || "unavailable"}.`;
  }

  async function copy(v: string): Promise<void> {
    try { await navigator.clipboard.writeText(v); copied = v; announce = "Digest copied."; }
    catch { announce = "Copy blocked by the browser."; }
  }

  $effect(() => { void refresh(); });
</script>

<section class="ha" aria-label="Citadel hardware attestation">
  <header class="ha-head">
    <h3 class="ha-title">CITADEL · ROOT OF TRUST</h3>
    {#if ent?.health_status}<span class="ha-pill {tone}">{ent.health_status.replace(/_/g, " ")}</span>{/if}
    {#if !live}<span class="ha-src">sample</span>{/if}
  </header>

  {#if !live}
    <p class="ha-why">{why || "No live attestation."}</p>
  {:else}
    {#if !realTpm}
      <p class="ha-sim">
        <strong>No hardware TPM active.</strong> These PCR values are a software log. They record
        what was measured, but nothing in silicon vouches for it.
      </p>
    {/if}

    <div class="ha-id">
      {#if glyph.length}
        <span class="ha-glyph" aria-hidden="true">{#each glyph as on, i (i)}<i class:on style="--i:{i}"></i>{/each}</span>
      {/if}
      <div class="ha-idtxt">
        <span class="ha-k mono">SILICON FINGERPRINT</span>
        <button type="button" class="ha-digest mono" onclick={() => copy(puf?.silicon_fingerprint_sha512 ?? "")}
          title="Copy the full SHA-512 fingerprint">
          {shortHex(puf?.silicon_fingerprint_sha512, 28)}{copied === puf?.silicon_fingerprint_sha512 ? " ✓" : ""}
        </button>
        <span class="ha-sub mono">{puf?.puf_id ?? ""}{#if epochLabel(puf?.enrollment_timestamp)} · enrolled {epochLabel(puf?.enrollment_timestamp)}{/if}</span>
      </div>
    </div>

    <div class="ha-grid">
      <div class="ha-cell">
        <span class="ha-k mono">HAMMING BIAS</span>
        <span class="ha-v mono">{bias === null ? "—" : `${bias.toFixed(1)}%`}</span>
        <span class="ha-bar"><i style="width:{bias === null ? 0 : Math.min(100, bias * 4)}%"></i></span>
        <span class="ha-note">distance from an unbiased 0.5</span>
      </div>
      <div class="ha-cell">
        <span class="ha-k mono">INTRA-CHIP FLIP</span>
        <span class="ha-v mono {stab}">{cal?.intra_chip_bitflip_pct === undefined ? "—" : `${cal.intra_chip_bitflip_pct.toFixed(2)}%`}</span>
        <span class="ha-note">{cal?.total_crps_evaluated?.toLocaleString() ?? "0"} CRPs evaluated</span>
      </div>
      <div class="ha-cell">
        <span class="ha-k mono">ENTROPY TESTS</span>
        <span class="ha-tests">
          <span class="ha-test" class:pass={ent?.repetition_count_test_passed} class:fail={ent?.repetition_count_test_passed === false}>RCT</span>
          <span class="ha-test" class:pass={ent?.adaptive_proportion_test_passed} class:fail={ent?.adaptive_proportion_test_passed === false}>APT</span>
        </span>
        <span class="ha-note">{ent?.total_samples_collected?.toLocaleString() ?? "0"} samples · {ent?.drbg_entropy_pool_bytes ?? 0}B pool</span>
      </div>
    </div>

    {#if registers.length}
      <div class="ha-pcr">
        <span class="ha-k mono">PCR BANK · {registers.length} registers · {pcr?.event_log_length ?? 0} events</span>
        <ul class="ha-regs">
          {#each registers as [idx, dig], i (idx)}
            <li style="--i:{i}">
              <span class="ha-idx mono">{idx.padStart(2, "0")}</span>
              <button type="button" class="ha-reg mono" onclick={() => copy(dig)} title="Copy PCR {idx}">
                {shortHex(dig, 22)}{copied === dig ? " ✓" : ""}
              </button>
            </li>
          {/each}
        </ul>
        <p class="ha-comp mono">composite {shortHex(pcr?.composite_digest, 24)}</p>
      </div>
    {/if}
  {/if}
  <p class="sr-only" role="status" aria-live="polite">{announce}</p>
</section>

<style>
  .ha { border: 1px solid var(--line); border-radius: 12px; padding: 13px 15px;
    background: radial-gradient(130% 100% at 0% 0%, color-mix(in oklch, var(--gold) 6%, transparent), transparent 60%),
      color-mix(in oklch, var(--ink) 3%, transparent); }
  .ha-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
  .ha-title { margin: 0; font: 700 10.5px/1 var(--mono, monospace); letter-spacing: .22em; color: var(--ink); }
  .ha-pill { font: 700 7.5px/1 var(--mono, monospace); letter-spacing: .14em; padding: 4px 8px; border-radius: 999px;
    animation: ha-pop .3s cubic-bezier(.2,1.3,.4,1) both; }
  .ha-pill.good { color: var(--ok); background: color-mix(in oklch, var(--ok) 12%, transparent); border: 1px solid color-mix(in oklch, var(--ok) 48%, transparent); }
  .ha-pill.warn { color: var(--warn-hi); background: color-mix(in oklch, var(--warn-hi) 12%, transparent); border: 1px solid color-mix(in oklch, var(--warn-hi) 48%, transparent); }
  .ha-pill.bad { color: var(--bad); background: color-mix(in oklch, var(--bad) 12%, transparent); border: 1px solid color-mix(in oklch, var(--bad) 48%, transparent); }
  .ha-src { font: 700 7px/1 var(--mono, monospace); letter-spacing: .16em; color: var(--ink-faint); text-transform: uppercase; }
  .ha-why, .ha-sim { margin: 0 0 10px; font-size: 9.5px; line-height: 1.55; color: var(--warn-hi);
    border-left: 2px solid var(--warn-hi); padding-left: 10px; }
  .ha-id { display: flex; gap: 11px; align-items: center; margin-bottom: 12px; }
  .ha-glyph { flex: none; display: grid; grid-template-columns: repeat(5, 4px); gap: 1.5px; }
  .ha-glyph i { width: 4px; height: 4px; border-radius: 1px; background: color-mix(in oklch, var(--ink-dim) 22%, transparent); }
  .ha-glyph i.on { background: var(--gold); animation: ha-fade .4s ease calc(var(--i) * 14ms) both; }
  .ha-idtxt { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .ha-k { font-size: 7.5px; letter-spacing: .18em; color: var(--ink-dim); }
  .ha-digest, .ha-reg { text-align: left; background: transparent; border: 0; padding: 0; cursor: pointer;
    font-size: 10px; color: var(--ink); overflow-wrap: anywhere; transition: color .16s ease; }
  .ha-digest:hover, .ha-reg:hover { color: var(--gold); }
  .ha-digest:focus-visible, .ha-reg:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }
  .ha-sub { font-size: 8px; color: var(--ink-faint); }
  .ha-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 11px; }
  .ha-cell { display: flex; flex-direction: column; gap: 4px; }
  .ha-v { font-size: 15px; color: var(--ink); }
  .ha-v.good { color: var(--ok); } .ha-v.warn { color: var(--warn-hi); } .ha-v.bad { color: var(--bad); }
  .ha-bar { height: 3px; border-radius: 2px; background: color-mix(in oklch, var(--ink) 10%, transparent); overflow: hidden; }
  .ha-bar i { display: block; height: 100%; background: var(--gold); transition: width .6s cubic-bezier(.3,1,.4,1); }
  .ha-note { font-size: 8px; line-height: 1.4; color: var(--ink-faint); }
  .ha-tests { display: flex; gap: 5px; }
  .ha-test { font: 700 8px/1 var(--mono, monospace); letter-spacing: .1em; padding: 4px 7px; border-radius: 5px;
    border: 1px solid var(--line); color: var(--ink-faint); }
  .ha-test.pass { color: var(--ok); border-color: color-mix(in oklch, var(--ok) 48%, transparent);
    background: color-mix(in oklch, var(--ok) 10%, transparent); }
  .ha-test.fail { color: var(--bad); border-color: color-mix(in oklch, var(--bad) 48%, transparent);
    background: color-mix(in oklch, var(--bad) 10%, transparent); }
  .ha-pcr { margin-top: 12px; padding-top: 10px; border-top: 1px dashed var(--line); }
  .ha-regs { list-style: none; margin: 7px 0 0; padding: 0; display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 3px 12px; }
  .ha-regs li { display: flex; gap: 8px; align-items: baseline; animation: ha-in .3s ease calc(var(--i) * 30ms) both; }
  .ha-idx { font-size: 8px; color: var(--gold); flex: none; }
  .ha-reg { font-size: 8.5px; color: var(--ink-dim); }
  .ha-comp { margin: 8px 0 0; font-size: 8px; color: var(--ink-faint); overflow-wrap: anywhere; }
  .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @keyframes ha-pop { from { opacity: 0; transform: scale(.85); } to { opacity: 1; transform: scale(1); } }
  @keyframes ha-fade { from { opacity: 0; } to { opacity: 1; } }
  @keyframes ha-in { from { opacity: 0; transform: translateX(-4px); } to { opacity: 1; transform: translateX(0); } }
  @media (prefers-reduced-motion: reduce) {
    .ha-pill, .ha-glyph i.on, .ha-regs li { animation: none; }
    .ha-bar i, .ha-digest, .ha-reg { transition: none; }
  }
</style>
