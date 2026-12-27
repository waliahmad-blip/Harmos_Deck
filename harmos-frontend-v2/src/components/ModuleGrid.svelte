<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import { go } from "../lib/router.svelte";
  import { link } from "../lib/live.svelte";
  import { liveStats } from "../lib/moduleStats.svelte";

  type CategoryId =
    | "all"
    | "command"
    | "modules"
    | "proofs"
    | "market"
    | "ask"
    | "access";

  type AccessTier = "PUBLIC" | "SESSION" | "HERALD" | "LOCAL";
  type ViewMode = "grid" | "index";

  interface DirectoryEntry {
    id: string;
    statKey?: string;
    path: string;
    name: string;
    role: string;
    category: Exclude<CategoryId, "all">;
    access: AccessTier;
    rgb: string;
    icon: string;
    desc: string;
    featured?: boolean;
  }

  const CATEGORIES: { id: CategoryId; label: string }[] = [
    { id: "all", label: "ALL" },
    { id: "command", label: "COMMAND" },
    { id: "modules", label: "MODULES" },
    { id: "proofs", label: "PROOFS & AUDIT" },
    { id: "market", label: "MARKET & NOTARY" },
    { id: "ask", label: "ASK" },
    { id: "access", label: "IDENTITY & ACCESS" },
  ];

  const ENTRIES: DirectoryEntry[] = [
    // ── COMMAND & CORE ────────────────────────────────────────────────
    {
      id: "cockpit",
      statKey: "realm",
      path: "/cockpit",
      name: "Cockpit",
      role: "COMMAND CENTER",
      category: "command",
      access: "PUBLIC",
      rgb: "61, 240, 138",
      icon: "⊞",
      desc: "Fleet posture, module rails, live telemetry stream, and quick focus controls.",
      featured: true,
    },
    {
      id: "kun",
      path: "/kun",
      name: "KUN Claims",
      role: "CLAIM REGISTRY",
      category: "proofs",
      access: "PUBLIC",
      rgb: "255, 77, 94",
      icon: "⟁",
      desc: "Registry-computed status showing KUN-Q300-EXP NOT_CERTIFIABLE, claim withdrawn, live ceilings, and open gates.",
      featured: true,
    },
    {
      id: "verify",
      path: "/verify",
      name: "Verify Home",
      role: "PUBLIC PROOF ENTRY",
      category: "proofs",
      access: "PUBLIC",
      rgb: "74, 239, 247",
      icon: "◈",
      desc: "Secretless receipt check by number or JSON bundle with client-side verification.",
      featured: true,
    },
    {
      id: "bazar",
      path: "/bazar",
      name: "Notary Square",
      role: "VERIFICATION FLOOR",
      category: "market",
      access: "PUBLIC",
      rgb: "245, 158, 11",
      icon: "⬡",
      desc: "Browse listings, inspect delegated signers, enter realms, and open escrow-backed deals.",
      featured: true,
    },
    {
      id: "studio",
      path: "/studio",
      name: "Studio",
      role: "AGENT WORKFLOWS",
      category: "command",
      access: "SESSION",
      rgb: "168, 85, 247",
      icon: "⌘",
      desc: "Create agents, inspect templates, review guardrail presets, and run conclave checks.",
    },
    {
      id: "codex",
      path: "/codex",
      name: "Codex",
      role: "OPERATOR MANUAL",
      category: "command",
      access: "PUBLIC",
      rgb: "148, 163, 184",
      icon: "☰",
      desc: "Interactive chapters, panel-by-panel reference guide, and provenance documentation.",
    },
    {
      id: "landing",
      path: "/",
      name: "Landing",
      role: "ENTRY PORTAL",
      category: "command",
      access: "PUBLIC",
      rgb: "0, 229, 255",
      icon: "◎",
      desc: "Portal overview with direct doors into the Citadel, verification, Ask, and Notary.",
    },

    // ── PLATFORM MODULES ──────────────────────────────────────────────
    {
      id: "synod",
      statKey: "synod",
      path: "/synod",
      name: "Synod",
      role: "COUNCIL & QUORUM",
      category: "modules",
      access: "SESSION",
      rgb: "0, 229, 255",
      icon: "◈",
      desc: "Tri-agent deliberation transcripts, invariants, consensus matrix, and quorum checks.",
    },
    {
      id: "oracle",
      statKey: "oracle",
      path: "/oracle",
      name: "Oracle",
      role: "RISK ROUTING",
      category: "modules",
      access: "SESSION",
      rgb: "168, 85, 247",
      icon: "◉",
      desc: "Four-tier risk routing, drift heuristics, RAG documents, and epistemic telemetry.",
    },
    {
      id: "genesis",
      statKey: "genesis",
      path: "/genesis",
      name: "Genesis",
      role: "AGENT ISSUANCE",
      category: "modules",
      access: "SESSION",
      rgb: "245, 158, 11",
      icon: "◆",
      desc: "Issue agent identities, inspect policy templates, audit syscalls, and meter execution.",
    },
    {
      id: "citadel",
      statKey: "citadel",
      path: "/citadel",
      name: "Citadel",
      role: "KEY VAULT",
      category: "modules",
      access: "SESSION",
      rgb: "0, 229, 255",
      icon: "▣",
      desc: "Signing keys, PCR registers, entropy health, DRBG state, and vault diagnostics.",
    },
    {
      id: "conduit",
      statKey: "conduit",
      path: "/conduit",
      name: "Conduit",
      role: "PEER MESH",
      category: "modules",
      access: "SESSION",
      rgb: "168, 85, 247",
      icon: "◊",
      desc: "Encrypted channels, peer registry, Kademlia buckets, BFT validators, and CRDT state.",
    },
    {
      id: "machina",
      statKey: "machina",
      path: "/machina",
      name: "Machina",
      role: "AGENT EXCHANGE",
      category: "modules",
      access: "SESSION",
      rgb: "245, 158, 11",
      icon: "⚙",
      desc: "Agent passports, SLA checks, settlement channels, orderbook, and network telemetry.",
    },
    {
      id: "stamp",
      statKey: "stamp",
      path: "/stamp",
      name: "Stamp",
      role: "NOTARY & TWINS",
      category: "modules",
      access: "SESSION",
      rgb: "0, 229, 255",
      icon: "✦",
      desc: "Digital twin tagging, verification lookup, custody records, and escrow workflows.",
    },
    {
      id: "fleet",
      statKey: "realm",
      path: "/fleet",
      name: "Fleet",
      role: "AGENT CONTROLS",
      category: "modules",
      access: "SESSION",
      rgb: "168, 85, 247",
      icon: "❖",
      desc: "Node posture, mesh rebalance, agent status, isolation, and emergency controls.",
    },
    {
      id: "sentinel",
      statKey: "sentinel",
      path: "/sentinel",
      name: "Sentinel",
      role: "THREAT DEFENSE",
      category: "modules",
      access: "SESSION",
      rgb: "255, 77, 94",
      icon: "◎",
      desc: "Watchdog checks, dead-man switch configuration, quarantine controls, and alerts.",
    },
    {
      id: "verdict",
      statKey: "verdict",
      path: "/verdict",
      name: "Verdict",
      role: "DISPUTE ENGINE",
      category: "modules",
      access: "SESSION",
      rgb: "251, 113, 133",
      icon: "⚖",
      desc: "Dispute intake, evidence verification, precedent search, rulings, and appeals.",
    },
    {
      id: "custodian",
      statKey: "custodian",
      path: "/custodian",
      name: "Custodian",
      role: "TREASURY & ESCROW",
      category: "modules",
      access: "SESSION",
      rgb: "16, 185, 129",
      icon: "⬡",
      desc: "Wallets, escrow holds, settlement batches, payout schedules, and audit checks.",
    },
    {
      id: "herald",
      statKey: "herald",
      path: "/herald",
      name: "Herald",
      role: "BROADCAST PLANE",
      category: "modules",
      access: "SESSION",
      rgb: "56, 189, 248",
      icon: "⌁",
      desc: "Subscriptions, digests, templates, webhooks, and dead-letter delivery retries.",
    },
    {
      id: "agora",
      statKey: "agora",
      path: "/agora",
      name: "Mandate",
      role: "SERVICE BOOK",
      category: "modules",
      access: "SESSION",
      rgb: "251, 146, 60",
      icon: "⬢",
      desc: "Policy-bound routing, sealing envelopes, and audit controls.",
    },

    // ── PROOFS & AUDIT ────────────────────────────────────────────────
    {
      id: "explorer",
      statKey: "chronicle",
      path: "/explorer",
      name: "Explorer",
      role: "RECEIPT LEDGER",
      category: "proofs",
      access: "SESSION",
      rgb: "56, 189, 248",
      icon: "⌕",
      desc: "Inspect receipts, browse the timeline river, and audit anchor verification records.",
    },
    {
      id: "trees",
      path: "/trees",
      name: "Merkle Trees",
      role: "CONSISTENCY & ROOTS",
      category: "proofs",
      access: "PUBLIC",
      rgb: "61, 240, 138",
      icon: "⌥",
      desc: "Inspect tree checkpoints, inclusion paths, and append-only consistency verification.",
    },
    {
      id: "proofcheck",
      path: "/proofcheck",
      name: "Proof Check",
      role: "RECEIPT VERIFIER",
      category: "proofs",
      access: "PUBLIC",
      rgb: "74, 239, 247",
      icon: "✓",
      desc: "Recompute an inclusion path in the browser from live proof payloads.",
    },
    {
      id: "forge",
      path: "/forge",
      name: "Proof Forge",
      role: "LOCAL SHA-512 LAB",
      category: "proofs",
      access: "LOCAL",
      rgb: "168, 85, 247",
      icon: "✧",
      desc: "Build and test SHA-512 Merkle trees and inclusion proofs right inside your browser.",
    },

    // ── ASK ───────────────────────────────────────────────────────────
    {
      id: "ask",
      path: "/ask",
      name: "Harmos Ask",
      role: "DECISION DESK",
      category: "ask",
      access: "PUBLIC",
      rgb: "0, 229, 255",
      icon: "?",
      desc: "Ask questions with evidence drawers, verdict strips, repairs, and shareable receipts.",
    },
    {
      id: "watchtower",
      path: "/watchtower",
      name: "Watchtower",
      role: "WATCHES & APPEALS",
      category: "ask",
      access: "HERALD",
      rgb: "255, 176, 0",
      icon: "◉",
      desc: "Monitor active Ask watches, check freshness triggers, and review filed appeals.",
    },

    // ── IDENTITY & ACCESS ─────────────────────────────────────────────
    {
      id: "auth",
      path: "/auth",
      name: "Sign In",
      role: "OPERATOR ACCESS",
      category: "access",
      access: "PUBLIC",
      rgb: "0, 229, 255",
      icon: "⚿",
      desc: "Canonical sign-in, MFA challenge, passkey ceremony, and credential-use ledger.",
    },
    {
      id: "profile",
      path: "/profile",
      name: "Operator Profile",
      role: "KEYS & SESSIONS",
      category: "access",
      access: "SESSION",
      rgb: "61, 240, 138",
      icon: "◐",
      desc: "Manage API keys, active sessions, MFA enrollment, token refresh, and revocation.",
    },
    {
      id: "marketplace",
      path: "/marketplace",
      name: "Policy Mandate",
      role: "REALM SIGNING",
      category: "access",
      access: "SESSION",
      rgb: "245, 158, 11",
      icon: "⛨",
      desc: "Register realms, manage signing records, and verify realm receipt payloads.",
    },
    {
      id: "waitlist",
      path: "/waitlist",
      name: "Waitlist",
      role: "EARLY ACCESS",
      category: "access",
      access: "PUBLIC",
      rgb: "168, 85, 247",
      icon: "→",
      desc: "Request onboarding clearance, receive a sealed ticket ID, and share referrals.",
    },

    // ── NOTARY SUB-SURFACES ────────────────────────────────────────────
    {
      id: "bazar-join",
      path: "/bazar/join",
      name: "Notary Join",
      role: "PUBLIC ENROLMENT",
      category: "market",
      access: "PUBLIC",
      rgb: "61, 240, 138",
      icon: "＋",
      desc: "Create a Herald identity with passkey registration or phone-code verification.",
    },
    {
      id: "bazar-enter",
      path: "/bazar/enter",
      name: "Notary Enter",
      role: "HERALD SIGN-IN",
      category: "market",
      access: "PUBLIC",
      rgb: "245, 158, 11",
      icon: "⇢",
      desc: "Sign in to an existing Herald passport using a one-time phone code.",
    },
    {
      id: "bazar-deals",
      path: "/bazar/deals",
      name: "Deals Inbox",
      role: "ACTIVE TRADES",
      category: "market",
      access: "HERALD",
      rgb: "0, 229, 255",
      icon: "⇄",
      desc: "Track open deals, terms agreement, shipments, confirmations, and chain checks.",
    },
    {
      id: "bazar-court",
      path: "/bazar/court",
      name: "Court Docket",
      role: "NOTARY DISPUTES",
      category: "market",
      access: "HERALD",
      rgb: "251, 113, 133",
      icon: "⚖",
      desc: "Review disputed trades, reveal evidence records, and file or inspect appeals.",
    },
    {
      id: "bazar-synod",
      path: "/bazar/synod",
      name: "Synod Bench",
      role: "BLIND BALLOTS",
      category: "market",
      access: "HERALD",
      rgb: "168, 85, 247",
      icon: "◎",
      desc: "Ward constellation voting desk with quorum tracking and sealed rulings.",
    },
    {
      id: "bazar-sell",
      path: "/bazar/sell",
      name: "Sell Listing",
      role: "PUBLISH STALL",
      category: "market",
      access: "HERALD",
      rgb: "251, 146, 60",
      icon: "✦",
      desc: "Publish a physical, digital, or service listing with signed upload handling.",
    },
    {
      id: "bazar-found",
      path: "/bazar/found",
      name: "Found Realm",
      role: "CHARTER REALM",
      category: "market",
      access: "HERALD",
      rgb: "16, 185, 129",
      icon: "⌂",
      desc: "Charter a new storefront realm with rules, branding, and fee settings.",
    },
    {
      id: "bazar-sentinel",
      path: "/bazar/sentinel",
      name: "Notary Sentinel",
      role: "MODERATION & TREASURY",
      category: "market",
      access: "HERALD",
      rgb: "255, 77, 94",
      icon: "◈",
      desc: "Oversee realms, treasury telemetry, wards, and flagged moderation cases.",
    },
  ];

  const NOTARY_SHORTCUTS = [
    { label: "My Passport", path: "/bazar/me" },
    { label: "Edit Profile", path: "/bazar/me/edit" },
    { label: "Settings", path: "/bazar/settings" },
    { label: "Sentinel Flags", path: "/bazar/sentinel/flags" },
    { label: "Reset Password", path: "/reset-password" },
  ];

  let query = $state("");
  let category = $state<CategoryId>("all");
  let view = $state<ViewMode>("grid");
  let searchEl = $state<HTMLInputElement | null>(null);

  const normalizedQuery = $derived(query.trim().toLowerCase());

  const categoryCounts = $derived.by(() => {
    const counts: Record<CategoryId, number> = {
      all: ENTRIES.length,
      command: 0,
      modules: 0,
      proofs: 0,
      market: 0,
      ask: 0,
      access: 0,
    };
    for (const e of ENTRIES) counts[e.category] += 1;
    return counts;
  });

  const filtered = $derived.by(() =>
    ENTRIES.filter((entry) => {
      if (category !== "all" && entry.category !== category) return false;
      if (!normalizedQuery) return true;
      return (
        entry.name.toLowerCase().includes(normalizedQuery) ||
        entry.role.toLowerCase().includes(normalizedQuery) ||
        entry.path.toLowerCase().includes(normalizedQuery) ||
        entry.desc.toLowerCase().includes(normalizedQuery) ||
        entry.category.toLowerCase().includes(normalizedQuery) ||
        entry.access.toLowerCase().includes(normalizedQuery)
      );
    }),
  );

  function statusOf(entry: DirectoryEntry): "live" | "sim" | "mock" | "local" {
    if (entry.access === "LOCAL") return "local";
    if (entry.statKey && liveStats[entry.statKey]) return "live";
    return link.gatewayUp ? "sim" : "mock";
  }

  function statusLabel(s: "live" | "sim" | "mock" | "local"): string {
    if (s === "live") return "LIVE";
    if (s === "sim") return "REACHABLE";
    if (s === "local") return "BROWSER";
    return "OFFLINE";
  }

  const liveModuleCount = $derived(Object.keys(liveStats).length);
  const provState = $derived(link.gatewayUp ? "live" : "mock");

  function resetFilters(): void {
    query = "";
    category = "all";
  }

  function onPointerMove(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement | null;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    el.style.setProperty("--mx", `${e.clientX - rect.left}px`);
    el.style.setProperty("--my", `${e.clientY - rect.top}px`);
  }

  function onWindowKey(e: KeyboardEvent): void {
    const active = document.activeElement;
    const typing =
      active instanceof HTMLInputElement ||
      active instanceof HTMLTextAreaElement ||
      active instanceof HTMLSelectElement;
    if (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) {
      e.preventDefault();
      searchEl?.focus();
    } else if (e.key === "Escape" && (query || category !== "all")) {
      if (typing && active === searchEl) {
        query = "";
        searchEl?.blur();
      } else {
        resetFilters();
      }
    }
  }

  onMount(() => {
    window.addEventListener("keydown", onWindowKey);
  });

  onDestroy(() => {
    if (typeof window !== "undefined") {
      window.removeEventListener("keydown", onWindowKey);
    }
  });
</script>

<main class="dir-page" aria-label="Harmos command directory">
  <div class="dir-backdrop" aria-hidden="true">
    <div class="dir-aurora a1"></div>
    <div class="dir-aurora a2"></div>
    <div class="dir-floor"></div>
    <div class="dir-orbit"></div>
  </div>

  <div class="dir-shell">
    <header class="dir-hero hud-in">
      <div class="hero-copy">
        <div class="hero-eyebrow mono">
          <span
            class="prov-pill"
            class:is-live={provState === "live"}
            class:is-offline={provState !== "live"}
            data-prov={provState}
          >
            <span class="prov-dot breathe" aria-hidden="true"></span>
            {provState === "live" ? "LIVE GATEWAY" : "OFFLINE · NO MOCK DATA"}
          </span>
          <span class="eyebrow-tag">Q-CITADEL COMMAND DIRECTORY</span>
        </div>
        <h1 class="hero-title font-display">
          SOVEREIGN <span class="spectral-text">DIRECTORY</span>
        </h1>
        <p class="hero-sub">
          Jump straight to any Citadel console, verification lab, Ask desk, or Notary plane.
          Filter by keyword, press <kbd>/</kbd> to search, or switch to the compact menu table.
        </p>
      </div>

      <div class="hero-side">
        <div class="stat-strip mono" aria-label="Directory telemetry">
          <div class="stat-tile">
            <span class="stat-k">INDEXED</span>
            <strong class="stat-v">{ENTRIES.length}</strong>
          </div>
          <div class="stat-tile">
            <span class="stat-k">LIVE FEEDS</span>
            <strong class="stat-v">{liveModuleCount}</strong>
          </div>
          <div class="stat-tile">
            <span class="stat-k">LATENCY</span>
            <strong class="stat-v">{link.gatewayUp && link.latencyMs ? `${link.latencyMs}ms` : "-"}</strong>
          </div>
        </div>

        <div class="quick-launch">
          <button data-nav type="button" class="ql-btn primary mono" onclick={() => go("/cockpit")}>
            ⊞ Q-CITADEL
          </button>
          <button data-nav type="button" class="ql-btn alert mono" onclick={() => go("/kun")}>
            ⟁ KUN CLAIMS
          </button>
          <button data-nav type="button" class="ql-btn mono" onclick={() => go("/auth")}>
            ⚿ SIGN IN
          </button>
          <button data-nav type="button" class="ql-btn mono" onclick={() => go("/verify")}>
            ◈ VERIFY
          </button>
        </div>
      </div>
    </header>

    <section class="dir-controls hud-panel" aria-label="Directory filters and view switcher">
      <div class="controls-top">
        <label class="search-wrap" aria-label="Search routes">
          <span class="search-ico mono" aria-hidden="true">⌕</span>
          <input
            bind:this={searchEl}
            type="search"
            bind:value={query}
            placeholder="Search by name, route, plane, or access…"
            class="search-input mono"
            autocomplete="off"
          />
          {#if query}
            <button
              type="button"
              class="search-clear mono"
              onclick={() => (query = "")}
              aria-label="Clear search"
            >
              CLEAR
            </button>
          {:else}
            <span class="search-hint mono" aria-hidden="true">/</span>
          {/if}
        </label>

        <div class="view-toggle mono" role="group" aria-label="View mode">
          <button
            type="button"
            class="vt-btn"
            class:active={view === "grid"}
            aria-pressed={view === "grid"}
            onclick={() => (view = "grid")}
          >
            GRID
          </button>
          <button
            type="button"
            class="vt-btn"
            class:active={view === "index"}
            aria-pressed={view === "index"}
            onclick={() => (view = "index")}
          >
            MENU TABLE
          </button>
        </div>
      </div>

      <div class="cat-rail" role="tablist" aria-label="Filter by category">
        {#each CATEGORIES as cat (cat.id)}
          <button
            type="button"
            role="tab"
            class="cat-pill mono"
            class:active={category === cat.id}
            aria-selected={category === cat.id}
            onclick={() => (category = cat.id)}
          >
            <span>{cat.label}</span>
            <span class="cat-count">{categoryCounts[cat.id]}</span>
          </button>
        {/each}
      </div>
    </section>

    <div class="results-meta mono">
      <span>SHOWING <strong>{filtered.length}</strong> OF {ENTRIES.length} DESTINATIONS</span>
      {#if query || category !== "all"}
        <button type="button" class="reset-link mono" onclick={resetFilters}>RESET FILTERS</button>
      {/if}
    </div>

    {#if filtered.length === 0}
      <section class="empty-state hud-panel" aria-live="polite">
        <span class="empty-glyph mono" aria-hidden="true">◎</span>
        <h2 class="empty-title font-display">NO MATCHING ROUTE</h2>
        <p class="empty-sub mono">Nothing matched "{query}" in the selected category.</p>
        <button type="button" class="ql-btn primary mono" onclick={resetFilters}>SHOW ALL DESTINATIONS</button>
      </section>
    {:else if view === "grid"}
      <section class="dir-grid" aria-label="Directory cards">
        {#each filtered as entry, i (entry.id)}
          {@const st = statusOf(entry)}
          <button
            data-nav
            type="button"
            class="dir-card"
            class:is-featured={Boolean(entry.featured) && category === "all" && !normalizedQuery}
            style="--c-rgb: {entry.rgb}; --i: {Math.min(i, 16)}"
            onpointermove={onPointerMove}
            onclick={() => go(entry.path)}
          >
            <span class="card-spot" aria-hidden="true"></span>
            <span class="card-shimmer" aria-hidden="true"></span>

            <div class="card-top">
              <span class="card-icon-wrap" aria-hidden="true">
                <span class="card-icon">{entry.icon}</span>
              </span>
              <div class="card-badges mono">
                <span class="access-tag">{entry.access}</span>
                <span class="st-pill st-{st}">
                  <span class="st-dot" aria-hidden="true"></span>
                  {statusLabel(st)}
                </span>
              </div>
            </div>

            <div class="card-body">
              <span class="card-role mono">{entry.role}</span>
              <h2 class="card-name font-display">{entry.name}</h2>
              <p class="card-desc">{entry.desc}</p>
            </div>

            <div class="card-foot mono">
              <span class="card-path">#{entry.path}</span>
              <span class="card-open">OPEN <span class="open-arrow" aria-hidden="true">→</span></span>
            </div>
            <span class="card-rail" aria-hidden="true"></span>
          </button>
        {/each}
      </section>
    {:else}
      <section class="dir-table-wrap hud-panel" aria-label="Directory menu table">
        <table class="dir-table">
          <thead>
            <tr class="mono">
              <th>SURFACE</th>
              <th>ROLE</th>
              <th>ROUTE</th>
              <th>ACCESS</th>
              <th>STATE</th>
              <th class="col-act">LAUNCH</th>
            </tr>
          </thead>
          <tbody>
            {#each filtered as entry (entry.id)}
              {@const st = statusOf(entry)}
              <tr class="dir-row" style="--c-rgb: {entry.rgb}">
                <td class="cell-name">
                  <span class="row-ico" aria-hidden="true">{entry.icon}</span>
                  <div>
                    <strong class="font-display row-title">{entry.name}</strong>
                    <span class="row-desc">{entry.desc}</span>
                  </div>
                </td>
                <td class="mono cell-role">{entry.role}</td>
                <td class="mono cell-path">#{entry.path}</td>
                <td class="mono cell-access"><span class="access-tag">{entry.access}</span></td>
                <td class="mono cell-state">
                  <span class="st-pill st-{st}">
                    <span class="st-dot" aria-hidden="true"></span>
                    {statusLabel(st)}
                  </span>
                </td>
                <td class="col-act">
                  <button
                    data-nav
                    type="button"
                    class="row-go mono"
                    onclick={() => go(entry.path)}
                  >
                    OPEN →
                  </button>
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </section>
    {/if}

    <footer class="dir-substrip hud-panel" aria-label="Additional Notary shortcuts">
      <div class="substrip-meta mono">
        <span class="substrip-label">MORE NOTARY ROUTES</span>
        <span class="substrip-note">Dynamic routes accept an ID or slug after the prefix (e.g. #/verify/RECEIPT_ID, #/notary/realm/SLUG).</span>
      </div>
      <div class="substrip-links">
        {#each NOTARY_SHORTCUTS as sc (sc.path)}
          <button data-nav type="button" class="sub-chip mono" onclick={() => go(sc.path)}>
            {sc.label} <span class="sub-path">#{sc.path}</span>
          </button>
        {/each}
      </div>
    </footer>
  </div>
</main>

<style>
  .dir-page {
    position: relative;
    min-height: 100vh;
    width: 100%;
    overflow-x: hidden;
    padding: 36px clamp(18px, 4vw, 56px) 120px;
    background: var(--bg);
    color: var(--ink);
  }

  /* ── Ambient animated backdrop (reuses app.css keyframes) ──────── */
  .dir-backdrop {
    position: fixed;
    inset: 0;
    pointer-events: none;
    overflow: hidden;
    z-index: 0;
  }

  .dir-aurora {
    position: absolute;
    border-radius: 50%;
    filter: blur(90px);
    opacity: 0.16;
  }

  .dir-aurora.a1 {
    width: 52vw;
    height: 44vw;
    top: -16vw;
    left: -10vw;
    background: radial-gradient(circle, var(--harmos), transparent 70%);
    animation: aurora-a 24s ease-in-out infinite;
  }

  .dir-aurora.a2 {
    width: 48vw;
    height: 42vw;
    bottom: -18vw;
    right: -12vw;
    background: radial-gradient(circle, var(--steel-violet), transparent 70%);
    animation: aurora-b 28s ease-in-out infinite;
  }

  .dir-floor {
    position: absolute;
    left: -25%;
    right: -25%;
    bottom: -12%;
    height: 48vh;
    background-image:
      linear-gradient(to right, rgba(122, 160, 210, 0.08) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(122, 160, 210, 0.08) 1px, transparent 1px);
    background-size: 48px 48px;
    transform: perspective(420px) rotateX(62deg);
    mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.55), transparent 80%);
    -webkit-mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.55), transparent 80%);
  }

  .dir-orbit {
    position: absolute;
    top: -220px;
    right: -160px;
    width: 560px;
    height: 560px;
    border-radius: 50%;
    border: 1px dashed rgba(0, 229, 255, 0.12);
    box-shadow: inset 0 0 80px rgba(0, 229, 255, 0.04);
    animation: spin 64s linear infinite;
  }

  .dir-shell {
    position: relative;
    z-index: 1;
    max-width: 1440px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  /* ── Masthead ──────────────────────────────────────────────────── */
  .dir-hero {
    display: grid;
    grid-template-columns: minmax(0, 1.45fr) minmax(300px, 1fr);
    gap: 24px;
    align-items: end;
    padding: 26px 28px;
    border-radius: 14px;
    border: 1px solid var(--line);
    background: linear-gradient(135deg, rgba(13, 21, 32, 0.88), rgba(7, 11, 18, 0.82));
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.35);
    animation: hud-in 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .hero-eyebrow {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    margin-bottom: 10px;
  }

  .prov-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 9.5px;
    letter-spacing: 0.16em;
    border: 1px solid var(--line);
  }

  .prov-pill.is-live {
    color: var(--intel);
    border-color: rgba(61, 240, 138, 0.38);
    background: rgba(61, 240, 138, 0.08);
  }

  .prov-pill.is-offline {
    color: var(--amber);
    border-color: rgba(255, 176, 0, 0.38);
    background: rgba(255, 176, 0, 0.08);
  }

  .prov-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
    box-shadow: 0 0 8px currentColor;
  }

  .eyebrow-tag {
    font-size: 10px;
    letter-spacing: 0.24em;
    color: var(--ink-faint);
  }

  .hero-title {
    margin: 0;
    font-size: clamp(26px, 3.6vw, 44px);
    font-weight: 800;
    letter-spacing: 0.07em;
    line-height: 1.08;
    color: var(--ink);
  }

  .hero-sub {
    margin: 12px 0 0;
    max-width: 62ch;
    font-size: 13px;
    line-height: 1.6;
    color: var(--ink-dim);
  }

  .hero-sub kbd {
    display: inline-block;
    padding: 1px 6px;
    border-radius: 4px;
    font-size: 11px;
    border: 1px solid rgba(122, 160, 210, 0.32);
    background: rgba(255, 255, 255, 0.05);
    color: var(--proof);
  }

  .hero-side {
    display: flex;
    flex-direction: column;
    gap: 14px;
    align-items: stretch;
  }

  .stat-strip {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
  }

  .stat-tile {
    padding: 10px 12px;
    border-radius: 10px;
    background: rgba(7, 11, 18, 0.72);
    border: 1px solid var(--line);
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .stat-k {
    font-size: 9px;
    letter-spacing: 0.18em;
    color: var(--ink-faint);
  }

  .stat-v {
    font-size: 18px;
    font-weight: 600;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
  }

  .quick-launch {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .ql-btn {
    padding: 8px 13px;
    border-radius: 8px;
    font-size: 10px;
    letter-spacing: 0.14em;
    color: var(--ink);
    background: rgba(13, 21, 32, 0.85);
    border: 1px solid var(--line);
    cursor: pointer;
    transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
  }

  .ql-btn:hover {
    transform: translateY(-1px);
    border-color: var(--proof);
    box-shadow: 0 0 18px rgba(74, 239, 247, 0.2);
  }

  .ql-btn.primary {
    color: var(--bg);
    background: linear-gradient(135deg, var(--harmos), var(--intel));
    border-color: transparent;
    font-weight: 600;
  }

  .ql-btn.alert {
    color: var(--alert);
    border-color: rgba(255, 77, 94, 0.4);
    background: rgba(255, 77, 94, 0.08);
  }

  /* ── Controls bar ──────────────────────────────────────────────── */
  .dir-controls {
    position: sticky;
    top: 12px;
    z-index: 20;
    padding: 14px 16px;
    border-radius: 12px;
    background: rgba(11, 17, 25, 0.86);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .controls-top {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }

  .search-wrap {
    flex: 1 1 280px;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 0 12px;
    height: 40px;
    border-radius: 8px;
    background: rgba(7, 11, 18, 0.78);
    border: 1px solid var(--line);
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }

  .search-wrap:focus-within {
    border-color: var(--harmos);
    box-shadow: 0 0 0 2px rgba(0, 229, 255, 0.14);
  }

  .search-ico {
    color: var(--proof);
    font-size: 14px;
  }

  .search-input {
    flex: 1;
    min-width: 0;
    border: none;
    outline: none;
    background: transparent;
    color: var(--ink);
    font-size: 12px;
  }

  .search-input::placeholder {
    color: var(--ink-faint);
  }

  .search-hint {
    padding: 1px 6px;
    border-radius: 4px;
    border: 1px solid var(--line);
    font-size: 10px;
    color: var(--ink-faint);
  }

  .search-clear {
    background: transparent;
    border: 1px solid var(--line);
    border-radius: 4px;
    color: var(--ink-dim);
    font-size: 9px;
    letter-spacing: 0.14em;
    padding: 3px 7px;
    cursor: pointer;
  }

  .view-toggle {
    display: inline-flex;
    padding: 3px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: rgba(7, 11, 18, 0.8);
    gap: 2px;
  }

  .vt-btn {
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 10px;
    letter-spacing: 0.14em;
    color: var(--ink-dim);
    background: transparent;
    cursor: pointer;
    transition: background 0.18s ease, color 0.18s ease;
  }

  .vt-btn.active {
    color: var(--bg);
    background: var(--harmos);
    font-weight: 600;
  }

  .cat-rail {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .cat-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 6px 11px;
    border-radius: 999px;
    font-size: 10px;
    letter-spacing: 0.13em;
    color: var(--ink-dim);
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid var(--line);
    cursor: pointer;
    transition: color 0.18s ease, border-color 0.18s ease, background 0.18s ease, transform 0.18s ease;
  }

  .cat-pill:hover {
    color: var(--ink);
    border-color: rgba(0, 229, 255, 0.4);
    transform: translateY(-1px);
  }

  .cat-pill.active {
    color: var(--harmos);
    border-color: rgba(0, 229, 255, 0.6);
    background: rgba(0, 229, 255, 0.12);
    box-shadow: 0 0 18px rgba(0, 229, 255, 0.12);
  }

  .cat-count {
    font-size: 9px;
    opacity: 0.72;
    font-variant-numeric: tabular-nums;
  }

  .results-meta {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding: 0 4px;
    font-size: 10px;
    letter-spacing: 0.18em;
    color: var(--ink-faint);
  }

  .results-meta strong {
    color: var(--ink);
  }

  .reset-link {
    background: transparent;
    border: none;
    color: var(--proof);
    font-size: 10px;
    letter-spacing: 0.16em;
    cursor: pointer;
    text-decoration: underline;
    text-underline-offset: 3px;
  }

  /* ── Spotlight Bento Grid ──────────────────────────────────────── */
  .dir-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
    gap: 14px;
  }

  .dir-card {
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 14px;
    min-height: 196px;
    padding: 18px 18px 16px;
    border-radius: 14px;
    border: 1px solid rgba(122, 160, 210, 0.14);
    background: linear-gradient(160deg, rgba(13, 21, 32, 0.86), rgba(7, 11, 18, 0.82));
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    color: var(--ink);
    text-align: left;
    cursor: pointer;
    overflow: hidden;
    animation: hud-in 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
    animation-delay: calc(var(--i) * 28ms);
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.22s ease, box-shadow 0.22s ease;
  }

  .dir-card.is-featured {
    grid-column: span 2;
    min-height: 210px;
    background:
      radial-gradient(circle at 90% 10%, rgba(var(--c-rgb), 0.16), transparent 55%),
      linear-gradient(155deg, rgba(13, 21, 32, 0.94), rgba(7, 11, 18, 0.88));
    border-color: rgba(var(--c-rgb), 0.32);
  }

  .card-spot {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: radial-gradient(
      240px circle at var(--mx, 50%) var(--my, 50%),
      rgba(var(--c-rgb), 0.16),
      transparent 70%
    );
    opacity: 0;
    transition: opacity 0.25s ease;
  }

  .card-shimmer {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: linear-gradient(
      110deg,
      transparent 35%,
      rgba(var(--c-rgb), 0.08) 50%,
      transparent 65%
    );
    transform: translateX(-100%);
    opacity: 0;
  }

  .dir-card:hover {
    transform: translateY(-4px);
    border-color: rgba(var(--c-rgb), 0.56);
    box-shadow:
      0 14px 36px rgba(0, 0, 0, 0.42),
      0 0 28px rgba(var(--c-rgb), 0.16);
  }

  .dir-card:hover .card-spot {
    opacity: 1;
  }

  .dir-card:hover .card-shimmer {
    opacity: 1;
    animation: shimmer-x 0.85s ease forwards;
  }

  .dir-card:active {
    transform: translateY(-1px) scale(0.99);
  }

  .card-top {
    position: relative;
    z-index: 1;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }

  .card-icon-wrap {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: rgb(var(--c-rgb));
    background: rgba(var(--c-rgb), 0.12);
    border: 1px solid rgba(var(--c-rgb), 0.32);
    box-shadow: inset 0 0 14px rgba(var(--c-rgb), 0.14);
  }

  .card-icon {
    font-size: 18px;
    line-height: 1;
    filter: drop-shadow(0 0 6px rgba(var(--c-rgb), 0.65));
  }

  .card-badges {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 5px;
  }

  .access-tag {
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 3px 7px;
    border-radius: 4px;
    color: var(--ink-dim);
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(7, 11, 18, 0.6);
  }

  .st-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 3px 7px;
    border-radius: 4px;
    border: 1px solid var(--line);
  }

  .st-dot {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: currentColor;
  }

  .st-live {
    color: var(--intel);
    border-color: rgba(61, 240, 138, 0.35);
    background: rgba(61, 240, 138, 0.08);
  }

  .st-sim {
    color: var(--proof);
    border-color: rgba(74, 239, 247, 0.3);
    background: rgba(74, 239, 247, 0.07);
  }

  .st-local {
    color: var(--steel-violet);
    border-color: rgba(168, 85, 247, 0.35);
    background: rgba(168, 85, 247, 0.08);
  }

  .st-mock {
    color: var(--ink-faint);
    border-color: rgba(122, 160, 210, 0.2);
    background: rgba(122, 160, 210, 0.05);
  }

  .card-body {
    position: relative;
    z-index: 1;
    display: flex;
    flex-direction: column;
    gap: 6px;
    flex: 1;
  }

  .card-role {
    font-size: 9.5px;
    letter-spacing: 0.2em;
    color: rgb(var(--c-rgb));
  }

  .card-name {
    margin: 0;
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 0.05em;
    color: var(--ink);
  }

  .dir-card.is-featured .card-name {
    font-size: 22px;
  }

  .card-desc {
    margin: 0;
    font-size: 12px;
    line-height: 1.55;
    color: var(--ink-dim);
  }

  .card-foot {
    position: relative;
    z-index: 1;
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 8px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
    font-size: 10px;
    letter-spacing: 0.12em;
  }

  .card-path {
    color: var(--ink-faint);
  }

  .card-open {
    color: rgb(var(--c-rgb));
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }

  .open-arrow {
    display: inline-block;
    transition: transform 0.2s ease;
  }

  .dir-card:hover .open-arrow {
    transform: translateX(4px);
  }

  .card-rail {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 2px;
    background: linear-gradient(90deg, rgba(var(--c-rgb), 0.15), rgb(var(--c-rgb)), rgba(var(--c-rgb), 0.15));
    opacity: 0.5;
    transition: opacity 0.22s ease;
  }

  .dir-card:hover .card-rail {
    opacity: 1;
  }

  /* ── Compact Menu Table (INDEX mode) ───────────────────────────── */
  .dir-table-wrap {
    border-radius: 12px;
    overflow-x: auto;
    padding: 4px;
    background: rgba(11, 17, 25, 0.88);
  }

  .dir-table {
    width: 100%;
    border-collapse: collapse;
    min-width: 720px;
  }

  .dir-table th {
    text-align: left;
    padding: 12px 14px;
    font-size: 9.5px;
    letter-spacing: 0.18em;
    color: var(--ink-faint);
    border-bottom: 1px solid var(--line);
  }

  .dir-row {
    border-bottom: 1px solid rgba(122, 160, 210, 0.08);
    transition: background 0.16s ease;
  }

  .dir-row:hover {
    background: rgba(var(--c-rgb), 0.06);
  }

  .dir-row td {
    padding: 12px 14px;
    vertical-align: middle;
  }

  .cell-name {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .row-ico {
    width: 30px;
    height: 30px;
    flex: none;
    border-radius: 8px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: rgb(var(--c-rgb));
    background: rgba(var(--c-rgb), 0.12);
    border: 1px solid rgba(var(--c-rgb), 0.28);
  }

  .row-title {
    display: block;
    font-size: 13px;
    letter-spacing: 0.05em;
    color: var(--ink);
  }

  .row-desc {
    display: block;
    font-size: 11px;
    color: var(--ink-dim);
    max-width: 44ch;
  }

  .cell-role {
    font-size: 10px;
    letter-spacing: 0.14em;
    color: rgb(var(--c-rgb));
    white-space: nowrap;
  }

  .cell-path {
    font-size: 11px;
    color: var(--ink-faint);
    white-space: nowrap;
  }

  .col-act {
    text-align: right;
  }

  .row-go {
    padding: 6px 11px;
    border-radius: 6px;
    border: 1px solid rgba(var(--c-rgb), 0.42);
    background: rgba(var(--c-rgb), 0.1);
    color: rgb(var(--c-rgb));
    font-size: 10px;
    letter-spacing: 0.14em;
    cursor: pointer;
    white-space: nowrap;
    transition: transform 0.16s ease, box-shadow 0.16s ease;
  }

  .row-go:hover {
    transform: translateX(2px);
    box-shadow: 0 0 14px rgba(var(--c-rgb), 0.25);
  }

  /* ── Empty state ───────────────────────────────────────────────── */
  .empty-state {
    padding: 52px 24px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 12px;
  }

  .empty-glyph {
    font-size: 32px;
    color: var(--harmos);
  }

  .empty-title {
    margin: 0;
    font-size: 18px;
    letter-spacing: 0.1em;
  }

  .empty-sub {
    margin: 0;
    font-size: 12px;
    color: var(--ink-dim);
  }

  /* ── Notary extra route strip ───────────────────────────────────── */
  .dir-substrip {
    padding: 16px 20px;
    border-radius: 12px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    background: rgba(11, 17, 25, 0.8);
  }

  .substrip-meta {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .substrip-label {
    font-size: 10px;
    letter-spacing: 0.2em;
    color: var(--aegis);
  }

  .substrip-note {
    font-size: 10.5px;
    color: var(--ink-faint);
  }

  .substrip-links {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }

  .sub-chip {
    padding: 6px 11px;
    border-radius: 8px;
    border: 1px solid var(--line);
    background: rgba(7, 11, 18, 0.78);
    color: var(--ink);
    font-size: 10px;
    letter-spacing: 0.1em;
    cursor: pointer;
    transition: border-color 0.18s ease, transform 0.18s ease;
  }

  .sub-chip:hover {
    border-color: var(--aegis);
    transform: translateY(-1px);
  }

  .sub-path {
    color: var(--ink-faint);
    margin-left: 4px;
  }

  button:focus-visible,
  input:focus-visible {
    outline: 2px solid var(--harmos);
    outline-offset: 2px;
  }

  .mono {
    font-variant-numeric: tabular-nums;
  }

  @media (max-width: 1080px) {
    .dir-hero {
      grid-template-columns: 1fr;
    }
    .dir-card.is-featured {
      grid-column: span 1;
    }
  }

  @media (max-width: 640px) {
    .dir-page {
      padding: 20px 14px 120px;
    }
    .dir-hero {
      padding: 20px 18px;
    }
    .dir-grid {
      grid-template-columns: 1fr;
    }
    .stat-strip {
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 6px;
    }
    .stat-v {
      font-size: 15px;
    }
    .dir-controls {
      position: static;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .dir-aurora,
    .dir-orbit,
    .dir-hero,
    .dir-card,
    .prov-dot,
    .card-shimmer {
      animation: none !important;
      transition: none !important;
    }
  }
</style>
