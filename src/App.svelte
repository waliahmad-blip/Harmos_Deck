<script lang="ts">
  import BootSequence from "./components/BootSequence.svelte";
  import GateLock from "./components/GateLock.svelte";
  import DeckDock from "./components/DeckDock.svelte";
  import Landing from "./routes/Landing.svelte";
  import Auth from "./routes/Auth.svelte";
  import Cockpit from "./routes/Cockpit.svelte";
  import Studio from "./routes/Studio.svelte";
  import Explorer from "./routes/Explorer.svelte";
  import SynodModule from "./routes/SynodModule.svelte";
  import OracleModule from "./routes/OracleModule.svelte";
  import GenesisModule from "./routes/GenesisModule.svelte";
  import CitadelModule from "./routes/CitadelModule.svelte";
  import ConduitModule from "./routes/ConduitModule.svelte";
  import MachinaModule from "./routes/MachinaModule.svelte";
  import StampModule from "./routes/StampModule.svelte";
  import FleetModule from "./routes/FleetModule.svelte";
  import SentinelModule from "./routes/SentinelModule.svelte";
  import VerdictModule from "./routes/VerdictModule.svelte";
  import CustodianModule from "./routes/CustodianModule.svelte";
  import HeraldModule from "./routes/HeraldModule.svelte";
  import AgoraModule from "./routes/AgoraModule.svelte";
  import { gate } from "./lib/gateState.svelte";
  import { route } from "./lib/router.svelte";

  const page = $derived.by(() => {
    switch (route.path) {
      case "/cockpit":  return "cockpit";
      case "/auth":     return "auth";
      case "/studio":   return "studio";
      case "/explorer": return "explorer";
      case "/synod":    return "synod";
      case "/oracle":   return "oracle";
      case "/genesis":  return "genesis";
      case "/citadel":  return "citadel";
      case "/conduit":  return "conduit";
      case "/machina":  return "machina";
      case "/stamp":    return "stamp";
      case "/fleet":    return "fleet";
      case "/sentinel": return "sentinel";
      case "/verdict":  return "verdict";
      case "/custodian": return "custodian";
      case "/herald":   return "herald";
      case "/agora":    return "agora";
      default:          return "landing";
    }
  });
</script>

{#if !gate.unlocked}
  {#if gate.phase === "story"}
    <div class="boot-wrap">
      <BootSequence />
    </div>
  {:else if gate.phase === "lock"}
    <div class="lock-wrap">
      <GateLock />
    </div>
  {/if}
{:else}
  <div class="app-shell" data-theme="dark">
    <DeckDock />
    {#if page === "landing"}
      <Landing />
    {:else if page === "cockpit"}
      <Cockpit />
    {:else if page === "auth"}
      <Auth />
    {:else if page === "studio"}
      <Studio />
    {:else if page === "explorer"}
      <Explorer />
    {:else if page === "synod"}
      <SynodModule />
    {:else if page === "oracle"}
      <OracleModule />
    {:else if page === "genesis"}
      <GenesisModule />
    {:else if page === "citadel"}
      <CitadelModule />
    {:else if page === "conduit"}
      <ConduitModule />
    {:else if page === "machina"}
      <MachinaModule />
    {:else if page === "stamp"}
      <StampModule />
    {:else if page === "fleet"}
      <FleetModule />
    {:else if page === "sentinel"}
      <SentinelModule />
    {:else if page === "verdict"}
      <VerdictModule />
    {:else if page === "custodian"}
      <CustodianModule />
    {:else if page === "herald"}
      <HeraldModule />
    {:else if page === "agora"}
      <AgoraModule />
    {/if}
  </div>
{/if}

<svelte:head>
  <title>HARMOS Q-Deck</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600&family=Orbitron:wght@400;500;600;700;800;900&display=swap" rel="stylesheet" />
</svelte:head>

<style>
  :global(*) { margin: 0; padding: 0; box-sizing: border-box; }
  :global(html, body, #app) { width: 100%; min-height: 100vh; background: #020406; color: #e8ecf1; overflow-x: hidden; }
  :global(body) { font-family: 'JetBrains Mono', system-ui, -apple-system, sans-serif; font-size: 13px; line-height: 1.6; -webkit-font-smoothing: antialiased; }
  :global(.font-display) { font-family: 'Orbitron', sans-serif; }

  .app-shell { width: 100%; min-height: 100vh; background: #020406; }
  .boot-wrap { position: fixed; inset: 0; z-index: 100; }
  .lock-wrap { position: fixed; inset: 0; z-index: 90; display: flex; align-items: center; justify-content: center; background: #020406; }
</style>
