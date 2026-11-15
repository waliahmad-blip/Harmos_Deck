<script lang="ts">
  import { pal } from "../lib/palette.svelte";
  import { go } from "../lib/router.svelte";
  
  const modules = $derived([
    { id: "synod",    name: "SYNOD",    role: "GOVERNANCE",     accent: pal("00e5ff"), icon: "◈", desc: "5-ward conclave deliberation" },
    { id: "oracle",   name: "ORACLE",   role: "INTELLIGENCE",   accent: pal("a855f7"), icon: "◉", desc: "Confidence calibration engine" },
    { id: "genesis",  name: "GENESIS",  role: "CREATION",       accent: pal("f59e0b"), icon: "◆", desc: "Operator provisioning forge" },
    { id: "citadel",  name: "CITADEL",  role: "SECURITY",       accent: pal("00e5ff"), icon: "▣", desc: "Hardened vault & key rotation" },
    { id: "conduit",  name: "CONDUIT",  role: "TRANSPORT",      accent: pal("a855f7"), icon: "◊", desc: "Post-quantum tunnel pipeline" },
    { id: "machina",  name: "MACHINA",  role: "EXECUTION",      accent: pal("f59e0b"), icon: "⚙", desc: "Worker fleet dispatcher" },
    { id: "stamp",    name: "STAMP",    role: "ATTESTATION",    accent: pal("00e5ff"), icon: "✦", desc: "ML-DSA-87 notary engine" },
    { id: "fleet",    name: "FLEET",    role: "ORCHESTRATION",  accent: pal("a855f7"), icon: "❖", desc: "25-node health commander" },
    { id: "verdict",  name: "VERDICT",  role: "ADJUDICATION",   accent: pal("fb7185"), icon: "⚖", desc: "Dispute ruling & hash-chained verdicts" },
    { id: "custodian", name: "CUSTODIAN", role: "TREASURY",     accent: pal("10b981"), icon: "⬡", desc: "Wallets, escrow holds, settlements" },
    { id: "herald",   name: "HERALD",   role: "BROADCAST",      accent: pal("38bdf8"), icon: "⌁", desc: "Announcement & delivery mesh" },
    { id: "agora",    name: "AGORA",    role: "MARKETPLACE",    accent: pal("fb923c"), icon: "⬢", desc: "Agents pay. Agents earn." },
  ]);
</script>

<div class="module-grid">
  <div class="grid-header mono">
    <span class="gh-label">SOVEREIGN MODULES</span>
    <span class="gh-count">{modules.length} ACTIVE</span>
  </div>
  <div class="grid-body">
    {#each modules as mod, i}
      <button 
        class="mod-card" 
        style="--card-accent: {mod.accent}; animation-delay: {i * 0.06}s"
        onclick={() => go("/" + mod.id)}
        type="button"
      >
        <div class="mc-glow" aria-hidden="true"></div>
        <div class="mc-top">
          <span class="mc-icon" style="color: {mod.accent}">{mod.icon}</span>
          <span class="mc-role mono" style="color: {mod.accent}">{mod.role}</span>
        </div>
        <div class="mc-name font-display">{mod.name}</div>
        <div class="mc-desc mono">{mod.desc}</div>
        <div class="mc-bar">
          <div class="mc-bar-fill" style="background: {mod.accent}"></div>
        </div>
      </button>
    {/each}
  </div>
</div>

<style>
  .module-grid { width: 100%; display: flex; flex-direction: column; gap: 14px;
    /* Bottom clearance for the fixed QuickActionOrb (bottom:26px + 56px orb) */
    padding-bottom: 88px; }
  
  .grid-header { display: flex; justify-content: space-between; align-items: center; padding: 0 4px; }
  .gh-label { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.28em; color: rgb(var(--pal-7aa0d2) / 0.35); }
  .gh-count { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.14em; color: rgb(var(--pal-7aa0d2) / 0.25); }
  
  .grid-body { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }
  
  .mod-card { 
    position: relative; padding: 16px; border-radius: 12px; cursor: pointer;
    background: rgb(var(--pal-080c12) / 0.6); backdrop-filter: blur(12px);
    border: 1px solid rgb(var(--pal-7aa0d2) / 0.08);
    box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.2), 0 2px 8px rgb(var(--pal-000000) / 0.15);
    display: flex; flex-direction: column; gap: 8px;
    text-align: left; overflow: hidden;
    animation: card-in 0.5s ease both;
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
  }
  .mod-card:hover {
    transform: translateY(-2px);
    /* The markup sets --card-accent (a hex colour); this used to read an
       --card-accent-rgb that nothing set, so every card fell back to the
       generic blue. The rgba lines are the fallback for engines without
       color-mix(). */
    border-color: rgb(var(--pal-7aa0d2) / 0.25);
    border-color: color-mix(in srgb, var(--card-accent, rgb(var(--pal-7aa0d2))) 25%, transparent);
    box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.2), 0 4px 16px rgb(var(--pal-000000) / 0.3), 0 0 20px rgb(var(--pal-7aa0d2) / 0.05);
    box-shadow: inset 0 0 30px rgb(var(--pal-000000) / 0.2), 0 4px 16px rgb(var(--pal-000000) / 0.3), 0 0 20px color-mix(in srgb, var(--card-accent, rgb(var(--pal-7aa0d2))) 5%, transparent);
  }
  .mod-card:active { transform: scale(0.98); }
  
  @keyframes card-in { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
  
  .mc-glow { position: absolute; top: -30%; right: -20%; width: 60%; height: 80%;
    background: radial-gradient(ellipse, rgb(var(--pal-7aa0d2) / 0.04), transparent 70%);
    background: radial-gradient(ellipse, color-mix(in srgb, var(--card-accent, rgb(var(--pal-7aa0d2))) 4%, transparent), transparent 70%);
    pointer-events: none; filter: blur(30px); opacity: 0; transition: opacity 0.3s ease; }
  .mod-card:hover .mc-glow { opacity: 1; }
  
  .mc-top { display: flex; justify-content: space-between; align-items: center; }
  .mc-icon { font-size: 18px; line-height: 1; filter: drop-shadow(0 0 4px currentColor); }
  .mc-role { font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: 0.18em; }
  .mc-name { font-family: 'Orbitron', sans-serif; font-size: 16px; font-weight: 700; letter-spacing: 0.06em; color: rgb(var(--pal-dce6f5) / 0.9); }
  .mc-desc { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.04em; color: rgb(var(--pal-7aa0d2) / 0.4); line-height: 1.5; }
  .mc-bar { height: 2px; border-radius: 1px; background: rgb(var(--pal-7aa0d2) / 0.06); overflow: hidden; margin-top: 4px; }
  .mc-bar-fill { height: 100%; border-radius: 1px; width: 100%; opacity: 0.5; animation: bar-pulse 3s ease-in-out infinite; }
  @keyframes bar-pulse { 50% { opacity: 0.2; } }
  
  @media (max-width: 768px) { 
    .grid-body { grid-template-columns: 1fr 1fr; gap: 8px; }
    .mod-card { padding: 12px; gap: 6px; }
    .mc-name { font-size: 13px; }
    .mc-icon { font-size: 14px; }
  }
  @media (max-width: 480px) { 
    .grid-body { grid-template-columns: 1fr; }
  }
</style>
