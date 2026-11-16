<script lang="ts">
  import { cockpit, toggleAudio } from "../lib/cockpit.svelte";
</script>

<button
  class="audio-toggle mono"
  class:on={cockpit.audioEnabled}
  onclick={toggleAudio}
  aria-label={cockpit.audioEnabled ? "Disable deck audio" : "Enable deck audio"}
  title={cockpit.audioEnabled ? "Audio ON" : "Audio OFF"}
>
  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
    {#if cockpit.audioEnabled}
      <path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M15.54 8.46a5 5 0 010 7.07M19.07 4.93a10 10 0 010 14.14"/>
    {:else}
      <path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M23 9l-6 6M17 9l6 6"/>
    {/if}
  </svg>
  <span>{cockpit.audioEnabled ? "SND" : "MUT"}</span>
</button>

<style>
  .audio-toggle { display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; font-size: 9px; letter-spacing: 0.12em; color: var(--ink-faint); background: rgba(5,7,12,0.6); border: 1px solid var(--line); border-radius: var(--r-sm); cursor: pointer; transition: color 0.15s, border-color 0.15s, box-shadow 0.15s; }
  .audio-toggle:hover { color: var(--ink-dim); border-color: var(--line-strong); }
  .audio-toggle.on { color: var(--proof); border-color: rgba(74,239,247,0.35); box-shadow: 0 0 10px rgba(74,239,247,0.12); }
</style>
