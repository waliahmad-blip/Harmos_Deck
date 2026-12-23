<script lang="ts">
  import { go } from "../lib/router.svelte";
  
  const modules = [
    { id: "synod",    name: "Synod",    role: "POLICY & RULES",     accent: "#00e5ff", icon: "◈", desc: "Review, vote and seal high-stakes policy" },
    { id: "oracle",   name: "Oracle",   role: "DATA FEEDS",   accent: "#a855f7", icon: "◉", desc: "Verified external data feeds and risk signals" },
    { id: "genesis",  name: "Genesis",  role: "ISSUANCE",       accent: "#f59e0b", icon: "◆", desc: "Issue agent identities and credentials" },
    { id: "citadel",  name: "Citadel",  role: "KEY VAULT",       accent: "#00e5ff", icon: "▣", desc: "Signing keys, rotation and hardware vaults" },
    { id: "conduit",  name: "Conduit",  role: "SECURE CHANNELS",      accent: "#a855f7", icon: "◊", desc: "Encrypted post-quantum channels" },
    { id: "machina",  name: "Machina",  role: "IDENTITY & SETTLEMENT",      accent: "#f59e0b", icon: "⚙", desc: "Agent identity, authority limits and settlement" },
    { id: "stamp",    name: "Stamp",    role: "CARGO SEALING",    accent: "#00e5ff", icon: "✦", desc: "Post-quantum notary engine" },
    { id: "fleet",    name: "Fleet",    role: "AGENT CONTROLS",  accent: "#a855f7", icon: "❖", desc: "Spending limits, isolation and kill switches" },
    { id: "verdict",  name: "Verdict",  role: "DISPUTES",   accent: "#fb7185", icon: "⚖", desc: "Dispute rulings with verified evidence" },
    { id: "custodian", name: "Custodian", role: "ESCROW",     accent: "#10b981", icon: "⬡", desc: "Escrow that releases only on signed proof" },
    { id: "herald",   name: "Herald",   role: "PUBLIC PROOFS",      accent: "#38bdf8", icon: "⌁", desc: "Public receipts, rulings and compliance proofs" },
    { id: "agora",    name: "Agora",    role: "MARKETPLACE",    accent: "#fb923c", icon: "⬢", desc: "Agents pay. Agents earn." },
    { id: "sentinel", name: "Sentinel", role: "MONITORING", accent: "#fb7185", icon: "◎", desc: "Anomaly detection and policy alerts" },
    { id: "cockpit", name: "Cockpit", role: "OPERATIONS", accent: "#10b981", icon: "⊞", desc: "Live agents, escrow balances and receipts" },
    { id: "studio", name: "Studio", role: "WORKFLOWS", accent: "#a855f7", icon: "⌘", desc: "Build verifiable workflows and contracts" },
    { id: "explorer", name: "Explorer", role: "RECEIPT LEDGER", accent: "#38bdf8", icon: "⌕", desc: "Search and audit every signed receipt" },
    { id: "kun", name: "KUN Claims", role: "CLAIM STATUS", accent: "#fb7185", icon: "⟁", desc: "Registry-computed claim status and open gates" },
  ];
</script>

<div class="module-grid">
  <div class="grid-header mono">
    <span class="gh-label">SOVEREIGN MODULES</span>
    <span class="gh-count">{modules.length} ACTIVE</span>
  </div>
  <div class="grid-body">
    {#each modules as mod, i}
      <button data-nav 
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
    {:else}
      <p class="eg-empty mono">No module is available in this view.</p>
    {/each}
  </div>
</div>

<style>
  .module-grid { width: 100%; display: flex; flex-direction: column; gap: 14px;
    /* Bottom clearance for the fixed QuickActionOrb (bottom:26px + 56px orb) */
    padding-bottom: 88px; }
  
  .grid-header { display: flex; justify-content: space-between; align-items: center; padding: 0 4px; }
  .gh-label { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.28em; color: rgba(122,160,210,0.35); }
  .gh-count { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.14em; color: rgba(122,160,210,0.25); }
  
  .grid-body { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }
  
  .mod-card { 
    position: relative; padding: 16px; border-radius: 12px; cursor: pointer;
    background: rgba(8, 12, 18, 0.6); backdrop-filter: blur(12px);
    border: 1px solid rgba(122,160,210,0.08);
    box-shadow: inset 0 0 30px rgba(0,0,0,0.2), 0 2px 8px rgba(0,0,0,0.15);
    display: flex; flex-direction: column; gap: 8px;
    text-align: left; overflow: hidden;
    animation: card-in 0.5s ease both;
    transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
  }
  .mod-card:hover {
    transform: translateY(-2px);
    border-color: rgba(var(--card-accent-rgb, 122,160,210), 0.25);
    box-shadow: inset 0 0 30px rgba(0,0,0,0.2), 0 4px 16px rgba(0,0,0,0.3), 0 0 20px rgba(var(--card-accent-rgb, 122,160,210), 0.05);
  }
  .mod-card:active { transform: scale(0.98); }
  
  @keyframes card-in { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
  
  .mc-glow { position: absolute; top: -30%; right: -20%; width: 60%; height: 80%;
    background: radial-gradient(ellipse, rgba(var(--card-accent-rgb, 122,160,210), 0.04), transparent 70%);
    pointer-events: none; filter: blur(30px); opacity: 0; transition: opacity 0.3s ease; }
  .mod-card:hover .mc-glow { opacity: 1; }
  
  .mc-top { display: flex; justify-content: space-between; align-items: center; }
  .mc-icon { font-size: 18px; line-height: 1; filter: drop-shadow(0 0 4px currentColor); }
  .mc-role { font-family: 'JetBrains Mono', monospace; font-size: 7px; letter-spacing: 0.18em; }
  .mc-name { font-family: 'Orbitron', sans-serif; font-size: 16px; font-weight: 700; letter-spacing: 0.06em; color: rgba(220,230,245,0.9); }
  .mc-desc { font-family: 'JetBrains Mono', monospace; font-size: 8px; letter-spacing: 0.04em; color: rgba(122,160,210,0.4); line-height: 1.5; }
  .mc-bar { height: 2px; border-radius: 1px; background: rgba(122,160,210,0.06); overflow: hidden; margin-top: 4px; }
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

  /* reduced-motion guard */
  @media (prefers-reduced-motion: reduce) {
    .mod-card { animation: none; }
    .mc-bar-fill { animation: none; }
  }

  button:focus-visible {
    outline: 2px solid var(--acc, #00e5ff);
    outline-offset: 2px;
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .eg-empty { margin: 8px 0; padding: 10px 12px; border-radius: 8px;
    border: 1px dashed var(--line); font-size: 9px; line-height: 1.55;
    color: var(--ink-faint); text-align: center; }
</style>
