<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import ProvChip from "../components/ProvChip.svelte";
  import PasskeySignIn from "../components/PasskeySignIn.svelte";
  import ThemeToggle from "../components/ThemeToggle.svelte";
  import ConfirmDialog from "../components/ConfirmDialog.svelte";
  import CopyChip from "../components/CopyChip.svelte";
  import ProfileSparkline from "../components/ProfileSparkline.svelte";
  import { gateway, api } from "../lib/api";
  import { askApi } from "../lib/ask.api";
  import { KUN_LAST_KNOWN, QUERY_CAP, KUN_LANE_SUMMARY, KUN_DERIVATION } from "../lib/kunNumbers";
  import { walkPath } from "../lib/rfc6962";
  import {
    toEip55,
    identiconFromSeed,
    maskApiKey,
    fmtAbsUtc,
    fmtRelAge,
    bucketLast14Days,
    computeKunThreeTerms,
  } from "../lib/profileHelpers";
  import { bzToken } from "../lib/bazar.svelte";
  import { link } from "../lib/live.svelte";
  import { liveStats } from "../lib/moduleStats.svelte";
  import { passkeysSupported } from "../lib/passkey";
  import { go, route } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";

  type Any = Record<string, unknown>;
  type ProvSource = "live" | "sim" | "mock" | "error";
  type SectionId = "identity" | "security" | "activity" | "reputation" | "preferences" | "labs";
  type ActivityTab = "all" | "deals" | "orders" | "receipts" | "disputes" | "trees" | "ask" | "votes";

  interface Me {
    tenant_id: string;
    role: string;
    plan: string;
    clearance: string;
    mfa_enabled: boolean;
    is_active: boolean;
    auth_method: string;
    display_name?: string;
    handle?: string;
    email?: string;
    email_verified?: boolean;
    evm_address?: string;
    wallet_address?: string;
    address?: string;
    passkey_enrolled?: boolean;
    webauthn_enrolled?: boolean;
    created_at?: number;
    elevated_clearance?: string;
    elevation_expires_in_seconds?: number;
  }
  interface ApiKey {
    key_id: string;
    label: string;
    fingerprint: string;
    scopes: string[];
    is_test: boolean;
    created_at: number;
    expires_at: number;
    last_used_at: number | null;
    is_active: boolean;
  }
  interface Session {
    session_id: string;
    client_ip: string;
    user_agent: string;
    created_at: number;
    last_active_at: number;
    is_revoked: boolean;
    is_current?: boolean;
  }
  interface Prefs {
    notifications: boolean;
    language: string;
    voiceAutoRead: boolean;
    voiceRate: string;
    density: "comfortable" | "compact";
    reducedMotion: boolean;
    simulationMode: boolean;
    expFlags: {
      rfc6962Trace: boolean;
      denseTelemetry: boolean;
    };
  }
  interface LabEntry {
    id: string;
    name: string;
    path: string;
    icon: string;
    accent: string;
    statKey?: string;
    desc: string;
    group: "Governance & Defense" | "Infrastructure & Security" | "Operations & Economy" | "Workbench & Proofs";
  }

  const PREFS_KEY = "harmos.profile.prefs";
  const DEFAULT_PREFS: Prefs = {
    notifications: true,
    language: "en",
    voiceAutoRead: false,
    voiceRate: "1.0",
    density: "comfortable",
    reducedMotion: false,
    simulationMode: false,
    expFlags: { rfc6962Trace: false, denseTelemetry: false },
  };
  const SECTION_META: readonly { id: SectionId; icon: string; label: string; key: string }[] = [
    { id: "identity", icon: "◈", label: "IDENTITY", key: "1" },
    { id: "security", icon: "▣", label: "SECURITY", key: "2" },
    { id: "activity", icon: "◊", label: "ACTIVITY", key: "3" },
    { id: "reputation", icon: "⟁", label: "REPUTATION", key: "4" },
    { id: "preferences", icon: "⚙", label: "PREFERENCES", key: "5" },
    { id: "labs", icon: "⊞", label: "LABS", key: "6" },
  ];
  const VALID_SECTIONS: readonly SectionId[] = SECTION_META.map((s) => s.id);
  const RING_R = 40;
  const RING_C = 2 * Math.PI * RING_R;

  const LAB_GROUPS: LabEntry["group"][] = [
    "Governance & Defense",
    "Infrastructure & Security",
    "Operations & Economy",
    "Workbench & Proofs",
  ];

  const LAB_ITEMS: LabEntry[] = [
    { id: "synod", name: "Synod", path: "/synod", icon: "◈", accent: "var(--harmos)", statKey: "synod", group: "Governance & Defense", desc: "Review council, quorum rules, and veto log." },
    { id: "oracle", name: "Oracle", path: "/oracle", icon: "◉", accent: "var(--steel-violet)", statKey: "oracle", group: "Governance & Defense", desc: "Policy engine, thresholds, and evaluation traces." },
    { id: "sentinel", name: "Sentinel", path: "/sentinel", icon: "◎", accent: "var(--alert)", statKey: "sentinel", group: "Governance & Defense", desc: "Threat monitoring, alerts, watchdogs, and holds." },
    { id: "verdict", name: "Verdict", path: "/verdict", icon: "⚖", accent: "var(--alert)", statKey: "verdict", group: "Governance & Defense", desc: "Dispute rulings, appeals, evidence pools, and precedents." },

    { id: "genesis", name: "Genesis", path: "/genesis", icon: "◆", accent: "var(--aegis)", statKey: "genesis", group: "Infrastructure & Security", desc: "Process-isolated agent runtime (WASM runtime IN BUILD)." },
    { id: "citadel", name: "Citadel", path: "/citadel", icon: "▣", accent: "var(--harmos)", statKey: "citadel", group: "Infrastructure & Security", desc: "Software key vault (hardware custody & PUF IN BUILD)." },
    { id: "conduit", name: "Conduit", path: "/conduit", icon: "◊", accent: "var(--steel-violet)", statKey: "conduit", group: "Infrastructure & Security", desc: "Service routing, transport policy, and traffic monitors." },
    { id: "custodian", name: "Custodian", path: "/custodian", icon: "⬡", accent: "var(--aegis)", statKey: "custodian", group: "Infrastructure & Security", desc: "Escrow holds, settlements, ledger statements, and payouts." },

    { id: "machina", name: "Machina", path: "/machina", icon: "⚙", accent: "var(--aegis)", statKey: "machina", group: "Operations & Economy", desc: "Compute metering, runtime quotas, and execution telemetry." },
    { id: "stamp", name: "Stamp", path: "/stamp", icon: "✦", accent: "var(--harmos)", statKey: "stamp", group: "Operations & Economy", desc: "Asset certificates and provenance (PUF binding IN BUILD)." },
    { id: "fleet", name: "Fleet", path: "/fleet", icon: "❖", accent: "var(--steel-violet)", statKey: "fleet", group: "Operations & Economy", desc: "Node health, rollouts, scheduling, and kill switches." },
    { id: "herald", name: "Herald", path: "/herald", icon: "⌁", accent: "var(--harmos)", statKey: "herald", group: "Operations & Economy", desc: "Alerts, published notices, and verification broadcasts." },
    { id: "marketplace", name: "Mandate Admin", path: "/marketplace", icon: "⊞", accent: "var(--aegis)", group: "Operations & Economy", desc: "Operator administration for marketplace lanes and queues." },

    { id: "studio", name: "Studio", path: "/studio", icon: "◇", accent: "var(--intel)", group: "Workbench & Proofs", desc: "Agent builder, draft rule previews, and test runs." },
    { id: "explorer", name: "Explorer", path: "/explorer", icon: "⌘", accent: "var(--intel)", group: "Workbench & Proofs", desc: "Receipt and event ledger explorer." },
    { id: "trees", name: "Trees", path: "/trees", icon: "⟁", accent: "var(--ok)", group: "Workbench & Proofs", desc: "Merkle tree list, consistency checks, and inclusion paths." },
    { id: "forge", name: "Proof Forge", path: "/forge", icon: "⬢", accent: "var(--harmos)", group: "Workbench & Proofs", desc: "Local SHA-512 digest and batch Merkle proof builder." },
    { id: "proofcheck", name: "Proof Check", path: "/proofcheck", icon: "✓", accent: "var(--ok)", group: "Workbench & Proofs", desc: "Direct receipt number lookup and revocation status check." },
    { id: "ask", name: "Ask", path: "/ask", icon: "◌", accent: "var(--intel)", group: "Workbench & Proofs", desc: "Public sourced question and answer surface." },
    { id: "watchtower", name: "Watchtower", path: "/watchtower", icon: "△", accent: "var(--aegis)", group: "Workbench & Proofs", desc: "Public Ask watches and appeal records." },
    { id: "codex", name: "Codex", path: "/codex", icon: "§", accent: "var(--steel-violet)", group: "Workbench & Proofs", desc: "Platform reference guide and architecture handbook." },
    { id: "cockpit", name: "Citadel", path: "/cockpit", icon: "⊞", accent: "var(--ok)", statKey: "realm", group: "Workbench & Proofs", desc: "Operator command deck and live telemetry rails." },
    { id: "waitlist", name: "Waitlist", path: "/waitlist", icon: "→", accent: "var(--intel)", group: "Workbench & Proofs", desc: "Early access request form." },
    { id: "modules", name: "Full Module Index", path: "/modules", icon: "☰", accent: "var(--ink-dim)", group: "Workbench & Proofs", desc: "Classic searchable directory table kept for deep links." },
  ];

  // Navigation, telemetry & feedback state
  let activeSection = $state<SectionId>("identity");
  let showAllSections = $state(false);
  let copyToast = $state("");
  let copiedKey = $state("");
  let utcClock = $state(formatUtcNow());
  let lastSynced = $state("not synced yet");
  let refreshing = $state(false);
  let labSearchEl = $state<HTMLInputElement | null>(null);

  // Arming guards for destructive actions
  let confirmLogoutAll = $state(false);
  let armedKeyRevoke = $state<string | null>(null);

  // Timer handles for clean teardown
  let clockTimer: ReturnType<typeof setInterval> | undefined;
  let toastTimer: ReturnType<typeof setTimeout> | undefined;
  let copyKeyTimer: ReturnType<typeof setTimeout> | undefined;
  let armLogoutTimer: ReturnType<typeof setTimeout> | undefined;
  let armKeyTimer: ReturnType<typeof setTimeout> | undefined;
  let prefsTimer: ReturnType<typeof setTimeout> | undefined;

  // Identity & Security state
  let me = $state<Me | null>(null);
  let bzProfile = $state<Any | null>(null);
  let bzProfileProv = $state<ProvSource>("mock");
  let bzProfileErr = $state("");
  let bzEngineStatus = $state("not reported");
  let bzEngineProv = $state<ProvSource>("mock");
  let bzSignedIn = $state(false);
  let keys = $state<ApiKey[]>([]);
  let sessions = $state<Session[]>([]);
  let loading = $state(true);
  let err = $state("");
  let expired = $state(false);
  let permissions = $state<string[]>([]);
  let auditRows = $state<Any[]>([]);
  let auditLoading = $state(false);
  let auditErr = $state("");
  let auditProv = $state<ProvSource>("mock");
  let auditQuery = $state("");
  let showPasskey = $state(false);
  let passkeySupportedNow = $state(false);

  // Password form
  let oldPass = $state("");
  let newPass = $state("");
  let confirmPass = $state("");
  let showOldPass = $state(false);
  let showNewPass = $state(false);
  let revokeOthersOnChange = $state(true);
  let passMsg = $state("");
  let passErr = $state("");
  let passBusy = $state(false);

  // MFA
  let mfaSetup = $state<{ secret: string; otpauth_url: string; backup_codes: string[] } | null>(null);
  let mfaCode = $state("");
  let mfaBusy = $state(false);
  let mfaMsg = $state("");

  // API keys
  let keyLabel = $state("");
  let keyTest = $state(false);
  let keyFilter = $state<"all" | "prod" | "dev">("all");
  let keyQuery = $state("");
  let newRawKey = $state("");
  let keyBusy = $state(false);
  let keyMsg = $state("");

  // Agent PoP attestation
  let popAgent = $state("");
  let popEnclave = $state("");
  let popNonce = $state("");
  let popPubkey = $state("");
  let popSig = $state("");
  let popMsg = $state("");
  let popBusy = $state(false);

  // Activity state
  let activityTab = $state<ActivityTab>("all");
  let activityQuery = $state("");
  let deals = $state<Any[]>([]);
  let dealsLoading = $state(false);
  let dealsErr = $state("");
  let dealsProv = $state<ProvSource>("mock");

  let orders = $state<Any[]>([]);
  let ordersLoading = $state(false);
  let ordersErr = $state("");
  let ordersProv = $state<ProvSource>("mock");

  let receipts = $state<Any[]>([]);
  let receiptsLoading = $state(false);
  let receiptsErr = $state("");
  let receiptsProv = $state<ProvSource>("mock");

  let disputes = $state<Any[]>([]);
  let disputesLoading = $state(false);
  let disputesErr = $state("");
  let disputesProv = $state<ProvSource>("mock");

  // Reputation
  let merkleInfo = $state<Any | null>(null);
  let merkleLoading = $state(false);
  let merkleErr = $state("");
  let merkleProv = $state<ProvSource>("mock");
  let proofSummary = $state<Any | null>(null);
  let proofSummaryErr = $state("");
  let proofSummaryProv = $state<ProvSource>("mock");
  let showAnchorJson = $state(false);

  // Preferences
  let prefs = $state<Prefs>({ ...DEFAULT_PREFS });
  let prefsMsg = $state("");

  // Labs interactive filters
  let labQuery = $state("");
  let labGroup = $state<string>("all");
  let labStatusFilter = $state<"all" | "live" | "sim">("all");
  let labView = $state<"grid" | "list">("grid");

  function formatUtcNow(): string {
    const d = new Date();
    const hh = String(d.getUTCHours()).padStart(2, "0");
    const mm = String(d.getUTCMinutes()).padStart(2, "0");
    const ss = String(d.getUTCSeconds()).padStart(2, "0");
    return `${hh}:${mm}:${ss}Z`;
  }

  function asList(raw: unknown, keysToTry: string[]): Any[] {
    if (Array.isArray(raw)) return raw.filter((x): x is Any => Boolean(x) && typeof x === "object");
    if (raw && typeof raw === "object") {
      const rec = raw as Any;
      for (const k of keysToTry) {
        if (Array.isArray(rec[k])) {
          return (rec[k] as unknown[]).filter((x): x is Any => Boolean(x) && typeof x === "object");
        }
      }
    }
    return [];
  }

  function asObj(raw: unknown): Any | null {
    return raw && typeof raw === "object" && !Array.isArray(raw) ? (raw as Any) : null;
  }

  function strField(obj: Any | null | undefined, keysToTry: string[]): string {
    if (!obj) return "";
    for (const k of keysToTry) {
      const v = obj[k];
      if (typeof v === "string" && v.trim().length > 0) return v.trim();
      if (typeof v === "number" && Number.isFinite(v)) return String(v);
    }
    return "";
  }

  function fmtTs(t: number | null | undefined): string {
    if (typeof t !== "number" || !Number.isFinite(t) || t <= 0) return "not reported";
    const ms = t > 1e12 ? t : t * 1000;
    return new Date(ms).toISOString().replace("T", " ").slice(0, 16);
  }

  function relAge(t: number | null | undefined): string {
    if (typeof t !== "number" || !Number.isFinite(t) || t <= 0) return "-";
    const ms = t > 1e12 ? t : t * 1000;
    const sec = Math.max(0, Math.floor((Date.now() - ms) / 1000));
    if (sec < 60) return `${sec}s ago`;
    const min = Math.floor(sec / 60);
    if (min < 60) return `${min}m ago`;
    const hr = Math.floor(min / 60);
    if (hr < 24) return `${hr}h ago`;
    return `${Math.floor(hr / 24)}d ago`;
  }

  function expiryBadge(t: number | null | undefined): { label: string; expired: boolean } {
    if (typeof t !== "number" || !Number.isFinite(t) || t <= 0) {
      return { label: "no expiry", expired: false };
    }
    const ms = t > 1e12 ? t : t * 1000;
    const diff = ms - Date.now();
    if (diff <= 0) return { label: "EXPIRED", expired: true };
    const days = Math.floor(diff / 86400000);
    if (days >= 1) return { label: `in ${days}d`, expired: false };
    const hrs = Math.max(1, Math.floor(diff / 3600000));
    return { label: `in ${hrs}h`, expired: false };
  }

  function parseUA(ua: string): string {
    if (!ua) return "Unknown client";
    const browser =
      /Edg\//i.test(ua) ? "Edge" :
      /Chrome\//i.test(ua) ? "Chrome" :
      /Firefox\//i.test(ua) ? "Firefox" :
      /Safari\//i.test(ua) ? "Safari" :
      /curl/i.test(ua) ? "curl" : "Client";
    const os =
      /Windows/i.test(ua) ? "Windows" :
      /Mac OS X|Macintosh/i.test(ua) ? "macOS" :
      /Android/i.test(ua) ? "Android" :
      /iPhone|iPad/i.test(ua) ? "iOS" :
      /Linux/i.test(ua) ? "Linux" : "OS";
    return `${browser} · ${os}`;
  }

  function chunkHex(val: string): string {
    const clean = val.trim();
    if (clean.length <= 24) return clean;
    const parts = clean.match(/.{1,8}/g);
    return parts ? parts.join(" ") : clean;
  }

  function accountAgeLabel(createdAt: number | undefined): string {
    if (typeof createdAt !== "number" || !Number.isFinite(createdAt) || createdAt <= 0) return "not reported";
    const ms = createdAt > 1e12 ? createdAt : createdAt * 1000;
    const days = Math.max(0, Math.floor((Date.now() - ms) / 86400000));
    return days === 0 ? "today" : `${days}d`;
  }

  function labStatus(entry: LabEntry): { source: ProvSource; badge: string } {
    const hasStat = entry.statKey ? Boolean((liveStats as Record<string, unknown>)[entry.statKey]) : false;
    if (hasStat) return { source: "live", badge: "LIVE" };
    return { source: link.gatewayUp ? "sim" : "mock", badge: "BETA · SIM" };
  }

  const LAB_GROUP_SHORT: Record<LabEntry["group"], string> = {
    "Governance & Defense": "GOVERNANCE",
    "Infrastructure & Security": "INFRASTRUCTURE",
    "Operations & Economy": "OPERATIONS",
    "Workbench & Proofs": "WORKBENCH",
  };

  function trackSpot(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement | null;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    el.style.setProperty("--mx", `${((e.clientX - rect.left) / rect.width) * 100}%`);
    el.style.setProperty("--my", `${((e.clientY - rect.top) / rect.height) * 100}%`);
  }

  function trackLabCard(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement | null;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    el.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
    el.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
    if (typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    el.style.setProperty("--rx", `${((0.5 - py) * 8).toFixed(2)}deg`);
    el.style.setProperty("--ry", `${((px - 0.5) * 9).toFixed(2)}deg`);
  }

  function resetLabCard(e: PointerEvent): void {
    const el = e.currentTarget as HTMLElement | null;
    if (!el) return;
    el.style.setProperty("--rx", "0deg");
    el.style.setProperty("--ry", "0deg");
  }

  // ── Patch 3: Micro-UI, Motion, Virtualization, KUN & RFC 6962 state ──
  const AUDIT_ROW_H = 38;
  const AUDIT_VIEW_H = 290;
  let auditScrollTop = $state(0);

  let toastLeaving = $state(false);
  let toastLeaveTimer: ReturnType<typeof setTimeout> | undefined;
  let toastDragX = $state(0);
  let toastStartX = 0;
  let toastDragging = false;

  let tabListEl = $state<HTMLElement | null>(null);
  let tabIndX = $state(0);
  let tabIndW = $state(0);
  let tabReady = $state(false);
  let tabRO: ResizeObserver | undefined;

  let confirmRevokeOthersOpen = $state(false);
  let revokeOthersBusy = $state(false);
  let revokeOthersErr = $state("");
  let sessionsProv = $state<ProvSource>("mock");
  let confirmRevokeKey = $state<ApiKey | null>(null);
  let revokeKeyBusy = $state(false);
  let identityErr = $state("");
  let keysErr = $state("");
  let keysProv = $state<ProvSource>("mock");

  // Extra Activity endpoints (trees + ask history)
  let treeRows = $state<Any[]>([]);
  let treesLoading = $state(false);
  let treesErr = $state("");
  let treesProv = $state<ProvSource>("mock");

  let askRows = $state<Any[]>([]);
  let askLoading = $state(false);
  let askErr = $state("");
  let askProv = $state<ProvSource>("mock");

  // KUN claim-status (GET /v1/kun/claim-status) - fallback strictly labelled with commit hash
  interface KunPanelData {
    end_to_end_bits: number | null;
    proximity_bits: number | null;
    fs_bits: number | null;
    commit_bits: number | null;
    num_queries: number | null;
    digest: string;
    claim_withdrawn: boolean;
    v4_measured_quantum_ceiling_bits: number | null;
    v4_digest_quantum_bits: number | null;
  }
  let kunData = $state<KunPanelData | null>(null);
  let kunLoading = $state(false);
  let kunErr = $state("");
  let kunProv = $state<ProvSource>("mock");

  // RFC 6962 epoch-log proof check (never reused on /v1/trees/proof/{id})
  let rfcBusy = $state(false);
  let rfcResult = $state<{ ok: boolean; msg: string; receiptId: string } | null>(null);
  let rfcProv = $state<ProvSource>("mock");

  // Exact 600ms numeric roll-ups (snap instantly when reduced motion active)
  let dispPosture = $state(0);
  let dispReceipts = $state(0);
  let dispProofs = $state(0);
  let dispKunBits = $state(0);
  let rollupRaf = 0;

  function isMotionReduced(): boolean {
    if (prefs.reducedMotion) return true;
    if (typeof window === "undefined") return true;
    return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
  }

  function applyReducedMotionAttr(on: boolean): void {
    if (typeof document === "undefined") return;
    document.documentElement.dataset.reducedMotion = on ? "true" : "false";
  }

  function asFiniteNum(v: unknown): number | null {
    return typeof v === "number" && Number.isFinite(v) ? v : null;
  }

  function asStr(obj: Any | null | undefined, keysList: string[]): string {
    if (!obj) return "";
    for (const k of keysList) {
      const v = obj[k];
      if (typeof v === "string" && v.trim()) return v.trim();
    }
    return "";
  }

  // Identity enhancements: EIP-55 EVM address, deterministic identicon, real verification badges
  const rawEvmAddress = $derived(
    asStr(me as unknown as Any | null, ["evm_address", "wallet_address", "address"]) ||
    asStr(bzProfile, ["evm_address", "wallet_address", "address"]),
  );
  const eip55Address = $derived(toEip55(rawEvmAddress));
  const emailVerifiedReal = $derived<boolean | null>(
    typeof me?.email_verified === "boolean"
      ? me.email_verified
      : typeof bzProfile?.email_verified === "boolean"
        ? (bzProfile.email_verified as boolean)
        : null,
  );
  const webauthnEnrolledReal = $derived<boolean | null>(
    typeof me?.passkey_enrolled === "boolean"
      ? me.passkey_enrolled
      : typeof me?.webauthn_enrolled === "boolean"
        ? me.webauthn_enrolled
        : null,
  );
  const isIdentityVerified = $derived(Boolean(me && (me.mfa_enabled || emailVerifiedReal === true)));

  const otherSessionCount = $derived(Math.max(0, sessions.length > 0 ? sessions.length - 1 : 0));


  // Extra Activity filters
  const filteredTrees = $derived.by(() => {
    const q = activityQuery.trim().toLowerCase();
    if (!q) return treeRows;
    return treeRows.filter((row) => JSON.stringify(row).toLowerCase().includes(q));
  });
  const filteredAsk = $derived.by(() => {
    const q = activityQuery.trim().toLowerCase();
    if (!q) return askRows;
    return askRows.filter((row) => JSON.stringify(row).toLowerCase().includes(q));
  });

  // Real 14-day UTC activity sparkline buckets
  const sparkData = $derived.by(() => {
    const ts: Array<number | string | null | undefined> = [];
    for (const d of deals) ts.push((d.created_at ?? d.updated_at ?? d.timestamp) as number | string | null);
    for (const o of orders) ts.push((o.created_at ?? o.updated_at ?? o.timestamp) as number | string | null);
    for (const rc of receipts) ts.push((rc.created_at ?? rc.timestamp ?? rc.sealed_at) as number | string | null);
    for (const dp of disputes) ts.push((dp.created_at ?? dp.timestamp) as number | string | null);
    for (const ak of askRows) ts.push((ak.created_at ?? ak.asked_at ?? ak.timestamp) as number | string | null);
    for (const tr of treeRows) ts.push((tr.created_at ?? tr.epoch_day_ts ?? tr.updated_at) as number | string | null);
    return bucketLast14Days(ts);
  });

  // Proofs count from live proofSummary (never invented)
  const proofsCountRaw = $derived.by(() => {
    if (!proofSummary) return null;
    for (const k of ["proof_count", "proofs_count", "total_proofs", "verified_proofs", "count"]) {
      const n = asFiniteNum(proofSummary[k]);
      if (n !== null) return n;
    }
    return null;
  });

  // KUN card resolved values (live API first; fallback strictly labelled with commit hash)
  const kunIsLive = $derived(kunProv === "live" && kunData !== null && kunData.end_to_end_bits !== null);
  const kunResolved = $derived<KunPanelData>(
    kunIsLive && kunData
      ? kunData
      : {
          end_to_end_bits: KUN_LAST_KNOWN.end_to_end_bits,
          proximity_bits: KUN_LAST_KNOWN.proximity_bits,
          fs_bits: KUN_LAST_KNOWN.fs_bits,
          commit_bits: KUN_LAST_KNOWN.commit_bits,
          num_queries: KUN_LAST_KNOWN.num_queries,
          digest: KUN_LAST_KNOWN.digest,
          claim_withdrawn: KUN_LAST_KNOWN.claim_withdrawn,
          v4_measured_quantum_ceiling_bits: KUN_LAST_KNOWN.v4_measured_quantum_ceiling_bits,
          v4_digest_quantum_bits: KUN_LAST_KNOWN.v4_digest_quantum_bits,
        },
  );
  const kunThreeTerms = $derived(computeKunThreeTerms(kunResolved));

  const tabTotalCount = (secId: SectionId): number | null => {
    if (secId === "security") return sessions.length + keys.length;
    if (secId === "activity") return deals.length + orders.length + receipts.length + disputes.length + treeRows.length + askRows.length;
    if (secId === "labs") return LAB_ITEMS.length;
    return null;
  };

  function dismissToast(): void {
    if (!copyToast) return;
    if (toastTimer) clearTimeout(toastTimer);
    if (isMotionReduced()) {
      copyToast = "";
      toastLeaving = false;
      toastDragX = 0;
      return;
    }
    toastLeaving = true;
    if (toastLeaveTimer) clearTimeout(toastLeaveTimer);
    toastLeaveTimer = setTimeout(() => {
      copyToast = "";
      toastLeaving = false;
      toastDragX = 0;
    }, 180);
  }

  function onToastPointerDown(e: PointerEvent): void {
    toastDragging = true;
    toastStartX = e.clientX;
    (e.currentTarget as HTMLElement | null)?.setPointerCapture?.(e.pointerId);
  }
  function onToastPointerMove(e: PointerEvent): void {
    if (!toastDragging) return;
    toastDragX = Math.max(0, e.clientX - toastStartX);
  }
  function onToastPointerUp(): void {
    if (!toastDragging) return;
    toastDragging = false;
    if (toastDragX > 64) {
      dismissToast();
    } else {
      toastDragX = 0;
    }
  }

  function updateTabIndicator(): void {
    if (!tabListEl || showAllSections) {
      tabIndW = 0;
      return;
    }
    const activeBtn = tabListEl.querySelector<HTMLButtonElement>('[aria-selected="true"]');
    if (!activeBtn) {
      tabIndW = 0;
      return;
    }
    tabIndX = activeBtn.offsetLeft;
    tabIndW = activeBtn.offsetWidth;
    tabReady = true;
  }

  function onTabKeydown(e: KeyboardEvent, idx: number): void {
    const n = SECTION_META.length;
    let next = idx;
    if (e.key === "ArrowRight") next = (idx + 1) % n;
    else if (e.key === "ArrowLeft") next = (idx - 1 + n) % n;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = n - 1;
    else return;
    e.preventDefault();
    const target = SECTION_META[next];
    selectSection(target.id);
    queueMicrotask(() => {
      const btn = tabListEl?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next];
      btn?.focus();
    });
  }

  function extractArray(res: unknown, keys: string[]): Any[] {
    if (Array.isArray(res)) return res as Any[];
    if (res && typeof res === "object") {
      const rec = res as Any;
      for (const k of keys) {
        if (Array.isArray(rec[k])) return rec[k] as Any[];
      }
    }
    return [];
  }

  async function loadKunStatus(): Promise<void> {
    kunLoading = true;
    kunErr = "";
    try {
      const res = await gateway.kun.claimStatus() as Any;
      const fig = (res?.figure && typeof res.figure === "object" ? res.figure : res) as Any;
      const ceil = (res?.ceilings && typeof res.ceilings === "object" ? res.ceilings : res) as Any;
      kunData = {
        end_to_end_bits: asFiniteNum(fig.end_to_end_bits),
        proximity_bits: asFiniteNum(fig.proximity_bits),
        fs_bits: asFiniteNum(fig.fs_bits),
        commit_bits: asFiniteNum(fig.commit_bits),
        num_queries: asFiniteNum(fig.num_queries),
        digest: asStr(fig, ["digest"]) || asStr(res, ["digest"]) || KUN_LAST_KNOWN.digest,
        claim_withdrawn: typeof res?.claim_withdrawn === "boolean" ? res.claim_withdrawn : KUN_LAST_KNOWN.claim_withdrawn,
        v4_measured_quantum_ceiling_bits: asFiniteNum(ceil.v4_measured_quantum_ceiling_bits),
        v4_digest_quantum_bits: asFiniteNum(ceil.v4_digest_quantum_bits),
      };
      kunProv = kunData.end_to_end_bits !== null ? "live" : "mock";
    } catch (e) {
      kunData = null;
      kunProv = "error";
      kunErr = e instanceof Error ? e.message : "KUN claim-status unavailable";
    } finally {
      kunLoading = false;
    }
  }

  async function loadExtraActivity(): Promise<void> {
    treesLoading = true;
    treesErr = "";
    try {
      const tr = await gateway.trees.list();
      treeRows = extractArray(tr, ["trees", "days", "checkpoints", "items"]);
      treesProv = "live";
    } catch (e) {
      treesProv = "error";
      treesErr = e instanceof Error ? e.message : "Trees feed unavailable";
    } finally {
      treesLoading = false;
    }

    askLoading = true;
    askErr = "";
    try {
      const ah = await askApi.history(20);
      askRows = extractArray(ah, ["items", "rows", "history", "queries"]);
      askProv = "live";
    } catch (e) {
      askProv = "error";
      askErr = e instanceof Error ? e.message : "Ask history requires sign-in or is offline";
    } finally {
      askLoading = false;
    }
  }

  async function verifyLatestEpochProof(): Promise<void> {
    const firstReceipt = receipts[0];
    const rid = firstReceipt ? asStr(firstReceipt, ["receipt_id", "id", "receipt_number"]) : "";
    if (!rid) {
      rfcResult = { ok: false, receiptId: "", msg: "No receipt available to verify against /v1/receipts/{id}/merkle-proof." };
      rfcProv = "mock";
      return;
    }
    rfcBusy = true;
    rfcResult = null;
    try {
      // Epoch-log path matches rfc6962.ts (0x00/0x01 SHA-512). Never call on /v1/trees/proof/{id}.
      const proof = await gateway.conclave.receiptsMerkleProof(rid) as Any;
      const digestHex = asStr(proof, ["leaf_digest", "digest_hex", "digest", "hash"]);
      const idx = asFiniteNum(proof?.index ?? proof?.leaf_index);
      const size = asFiniteNum(proof?.size ?? proof?.tree_size);
      const pathArr = Array.isArray(proof?.path) ? proof.path.filter((x): x is string => typeof x === "string") : [];
      const root = asStr(proof, ["root", "merkle_root"]);
      if (!digestHex || idx === null || size === null || !root) {
        rfcProv = "mock";
        rfcResult = { ok: false, receiptId: rid, msg: "API returned incomplete epoch proof fields; root not recomputed." };
        return;
      }
      const check = await walkPath(digestHex, idx, size, pathArr, root);
      rfcProv = "live";
      rfcResult = {
        ok: check.ok,
        receiptId: rid,
        msg: check.ok
          ? `RFC 6962 path verified (${pathArr.length} step${pathArr.length === 1 ? "" : "s"}) against API root.`
          : `Path mismatch: ${check.reason ?? "verification failed"}`,
      };
    } catch (e) {
      rfcProv = "error";
      rfcResult = { ok: false, receiptId: rid, msg: e instanceof Error ? e.message : "Epoch proof request failed" };
    } finally {
      rfcBusy = false;
    }
  }

  async function executeRevokeOthers(): Promise<void> {
    revokeOthersBusy = true;
    revokeOthersErr = "";
    try {
      await gateway.auth.revokeOthers();
      sessionsProv = "live";
      confirmRevokeOthersOpen = false;
      showToast(`Revoked ${otherSessionCount} other session${otherSessionCount === 1 ? "" : "s"}`);
      await loadAll();
    } catch (e) {
      sessionsProv = "error";
      revokeOthersErr = e instanceof Error ? e.message : "POST /v1/auth/sessions/revoke-others failed";
      confirmRevokeOthersOpen = false;
    } finally {
      revokeOthersBusy = false;
    }
  }

  async function executeRevokeKey(): Promise<void> {
    const target = confirmRevokeKey;
    if (!target) return;
    revokeKeyBusy = true;
    keysErr = "";
    try {
      await gateway.auth.deleteApiKey(target.key_id);
      keysProv = "live";
      confirmRevokeKey = null;
      showToast(`Revoked key ${target.label}`);
      await loadAll();
    } catch (e) {
      keysProv = "error";
      keysErr = e instanceof Error ? e.message : "Failed to revoke API key";
      confirmRevokeKey = null;
    } finally {
      revokeKeyBusy = false;
    }
  }

  function runNumericRollups(): void {
    const tPosture = postureScore;
    const tReceipts = verifiedReceiptsNum ?? 0;
    const tProofs = proofsCountRaw ?? 0;
    const tKun = kunResolved.end_to_end_bits ?? 0;
    if (rollupRaf) cancelAnimationFrame(rollupRaf);
    if (isMotionReduced()) {
      dispPosture = tPosture;
      dispReceipts = tReceipts;
      dispProofs = tProofs;
      dispKunBits = tKun;
      return;
    }
    const start = performance.now();
    const dur = 600;
    const step = (now: number) => {
      const p = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      dispPosture = Math.round(tPosture * eased);
      dispReceipts = Math.round(tReceipts * eased);
      dispProofs = Math.round(tProofs * eased);
      dispKunBits = Number((tKun * eased).toFixed(1));
      if (p < 1) {
        rollupRaf = requestAnimationFrame(step);
      } else {
        dispPosture = tPosture;
        dispReceipts = tReceipts;
        dispProofs = tProofs;
        dispKunBits = tKun;
      }
    };
    rollupRaf = requestAnimationFrame(step);
  }

  $effect(() => {
    applyReducedMotionAttr(prefs.reducedMotion);
  });

  $effect(() => {
    void activeSection;
    void showAllSections;
    void sessions.length;
    void keys.length;
    void deals.length;
    void orders.length;
    void receipts.length;
    void disputes.length;
    void treeRows.length;
    void askRows.length;
    queueMicrotask(updateTabIndicator);
  });

  $effect(() => {
    void postureScore;
    void verifiedReceiptsNum;
    void proofsCountRaw;
    void kunResolved.end_to_end_bits;
    void prefs.reducedMotion;
    runNumericRollups();
  });

  $effect(() => {
    if (!tabListEl || typeof ResizeObserver === "undefined") return;
    tabRO?.disconnect();
    tabRO = new ResizeObserver(() => updateTabIndicator());
    tabRO.observe(tabListEl);
    return () => tabRO?.disconnect();
  });

  onMount(() => {
    void loadKunStatus();
    void loadExtraActivity();
    applyReducedMotionAttr(prefs.reducedMotion);
  });

  onDestroy(() => {
    if (rollupRaf) cancelAnimationFrame(rollupRaf);
    if (toastLeaveTimer) clearTimeout(toastLeaveTimer);
    tabRO?.disconnect();
  });

  function showToast(msg: string): void {
    copyToast = msg;
    toastLeaving = false;
    toastDragX = 0;
    if (toastTimer) clearTimeout(toastTimer);
    if (toastLeaveTimer) clearTimeout(toastLeaveTimer);
    toastTimer = setTimeout(() => dismissToast(), 4000);
  }

  async function copyText(val: string, label: string, keyId = ""): Promise<void> {
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      if (keyId) {
        copiedKey = keyId;
        if (copyKeyTimer) clearTimeout(copyKeyTimer);
        copyKeyTimer = setTimeout(() => (copiedKey = ""), 1200);
      }
    } catch {
      showToast("Clipboard blocked - select manually");
    }
  }

  function handleKeyShortcut(e: KeyboardEvent): void {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target;
    if (
      t instanceof HTMLElement &&
      (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable)
    ) {
      return;
    }
    const k = e.key.toLowerCase();
    const numIdx = Number(k);
    if (Number.isInteger(numIdx) && numIdx >= 1 && numIdx <= SECTION_META.length) {
      e.preventDefault();
      selectSection(SECTION_META[numIdx - 1].id);
      return;
    }
    if (k === "r") {
      e.preventDefault();
      void refreshAll();
    } else if (k === "a") {
      e.preventDefault();
      showAllSections = !showAllSections;
      showToast(showAllSections ? "Showing all sections" : "Single-tab view");
    } else if (e.key === "/") {
      e.preventDefault();
      selectSection("labs");
      queueMicrotask(() => labSearchEl?.focus());
    }
  }

  const displayName = $derived(
    strField(me as unknown as Any, ["display_name", "name"]) ||
      strField(bzProfile, ["display_name", "name", "handle"]) ||
      (me?.tenant_id ? `Operator ${me.tenant_id.slice(0, 8)}` : "Guest Visitor"),
  );
  const handle = $derived(
    strField(me as unknown as Any, ["handle", "username"]) ||
      strField(bzProfile, ["handle", "username"]) ||
      (me ? me.tenant_id : "guest"),
  );
  const email = $derived(
    strField(me as unknown as Any, ["email"]) || strField(bzProfile, ["email"]) || "not reported",
  );
  const avatarInitials = $derived(
    displayName
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() ?? "")
      .join("") || "OP",
  );

  const authChips = $derived.by(() => {
    const chips: { label: string; active: boolean }[] = [
      { label: me?.auth_method ? me.auth_method.toUpperCase() : "SESSION", active: Boolean(me) },
      { label: "TOTP MFA", active: Boolean(me?.mfa_enabled) },
      { label: "PASSKEY", active: passkeySupportedNow },
      { label: "BAZAR OTP", active: bzSignedIn },
    ];
    return chips;
  });

  const postureChecks = $derived([
    { id: "session", label: "Operator Session", done: Boolean(me), action: "Sign in", target: "/auth" },
    { id: "mfa", label: "Two-Factor (TOTP)", done: Boolean(me?.mfa_enabled), action: "Enable MFA", section: "security" as SectionId },
    { id: "passkey", label: "Passkey Ready", done: passkeySupportedNow, action: "Add Passkey", passkey: true },
    { id: "bazar", label: "Notary Identity", done: bzSignedIn, action: "Link Notary", target: "/bazar/enter" },
  ]);
  const postureDoneCount = $derived(postureChecks.filter((c) => c.done).length);
  const postureScore = $derived(Math.round((postureDoneCount / postureChecks.length) * 100));
  const postureOffset = $derived(RING_C * (1 - postureScore / 100));
  const postureGrade = $derived(
    postureScore === 100 ? { label: "HARDENED", tone: "var(--ok)" } :
    postureScore >= 50 ? { label: "PARTIAL", tone: "var(--intel)" } :
    me ? { label: "BASIC", tone: "var(--amber)" } :
    { label: "GUEST", tone: "var(--ink-dim)" },
  );

  const pwRules = $derived([
    { id: "len8", label: "8+ characters", ok: newPass.length >= 8 },
    { id: "len12", label: "12+ characters", ok: newPass.length >= 12 },
    { id: "case", label: "Upper & lowercase", ok: /[A-Z]/.test(newPass) && /[a-z]/.test(newPass) },
    { id: "sym", label: "Number or symbol", ok: /\d/.test(newPass) || /[^A-Za-z0-9]/.test(newPass) },
  ]);
  const pwScore = $derived(pwRules.filter((r) => r.ok).length);
  const pwMeta = $derived(
    !newPass ? { label: "Enter password", tone: "var(--ink-faint)" } :
    pwScore <= 1 ? { label: "Weak", tone: "var(--alert)" } :
    pwScore === 2 ? { label: "Fair", tone: "var(--amber)" } :
    pwScore === 3 ? { label: "Strong", tone: "var(--intel)" } :
    { label: "Very strong", tone: "var(--ok)" },
  );
  const pwMatchState = $derived(
    !confirmPass ? "empty" : newPass === confirmPass ? "match" : "mismatch",
  );

  const prodKeyCount = $derived(keys.filter((k) => !k.is_test).length);
  const devKeyCount = $derived(keys.filter((k) => k.is_test).length);
  const filteredKeys = $derived.by(() => {
    const q = keyQuery.trim().toLowerCase();
    return keys.filter((k) => {
      if (keyFilter === "prod" && k.is_test) return false;
      if (keyFilter === "dev" && !k.is_test) return false;
      if (!q) return true;
      return k.label.toLowerCase().includes(q) || k.fingerprint.toLowerCase().includes(q);
    });
  });

  const filteredAudit = $derived.by(() => {
    const q = auditQuery.trim().toLowerCase();
    if (!q) return auditRows;
    return auditRows.filter((row) => JSON.stringify(row).toLowerCase().includes(q));
  });

  const filteredDeals = $derived(deals.filter((d) => !activityQuery.trim() || JSON.stringify(d).toLowerCase().includes(activityQuery.trim().toLowerCase())));
  const filteredOrders = $derived(orders.filter((o) => !activityQuery.trim() || JSON.stringify(o).toLowerCase().includes(activityQuery.trim().toLowerCase())));
  const filteredReceipts = $derived(receipts.filter((rc) => !activityQuery.trim() || JSON.stringify(rc).toLowerCase().includes(activityQuery.trim().toLowerCase())));
  const filteredDisputes = $derived(disputes.filter((dp) => !activityQuery.trim() || JSON.stringify(dp).toLowerCase().includes(activityQuery.trim().toLowerCase())));

  const liveLabsCount = $derived(LAB_ITEMS.filter((item) => labStatus(item).source === "live").length);
  const simLabsCount = $derived(LAB_ITEMS.length - liveLabsCount);
  const filteredLabs = $derived.by(() => {
    const q = labQuery.trim().toLowerCase();
    return LAB_ITEMS.filter((item) => {
      if (labGroup !== "all" && item.group !== labGroup) return false;
      const st = labStatus(item);
      if (labStatusFilter === "live" && st.source !== "live") return false;
      if (labStatusFilter === "sim" && st.source === "live") return false;
      if (!q) return true;
      return (
        item.name.toLowerCase().includes(q) ||
        item.desc.toLowerCase().includes(q) ||
        item.path.toLowerCase().includes(q) ||
        item.group.toLowerCase().includes(q)
      );
    });
  });

  const groupedLabs = $derived.by(() => {
    return LAB_GROUPS.map((group) => ({
      group,
      items: filteredLabs.filter((item) => item.group === group),
    })).filter((bucket) => bucket.items.length > 0);
  });
  const showGroupHeaders = $derived(labGroup === "all" && labView === "grid" && !labQuery.trim());

  const verifiedReceiptsNum = $derived.by(() => {
    if (proofSummary) {
      const n = proofSummary.verified_count ?? proofSummary.total_verified ?? proofSummary.total_receipts ?? proofSummary.count;
      if (typeof n === "number" && Number.isFinite(n)) return n;
    }
    return receiptsProv === "live" ? receipts.length : null;
  });
  const disputedNum = $derived(disputesProv === "live" ? disputes.length : null);
  const verifiedReceiptsCount = $derived(verifiedReceiptsNum !== null ? String(verifiedReceiptsNum) : "not reported");
  const disputedCount = $derived(disputedNum !== null ? String(disputedNum) : "not reported");
  const standingRatioPct = $derived.by(() => {
    const v = verifiedReceiptsNum ?? 0;
    const d = disputedNum ?? 0;
    if (v + d <= 0) return null;
    return Math.round((v / (v + d)) * 100);
  });
  const currentRoot = $derived(strField(merkleInfo, ["root", "root_hash", "merkle_root"]) || "");
  const prefSummary = $derived(
    `${prefs.language.toUpperCase()} · ${prefs.density === "compact" ? "Compact" : "Comfortable"} · Motion ${prefs.reducedMotion ? "Reduced" : "Full"} · ${prefs.voiceRate}× · Auto-read ${prefs.voiceAutoRead ? "ON" : "OFF"} · Alerts ${prefs.notifications ? "ON" : "OFF"}`,
  );

  function loadPrefs(): void {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as Partial<Prefs>;
      prefs = {
        notifications: typeof parsed.notifications === "boolean" ? parsed.notifications : DEFAULT_PREFS.notifications,
        language: typeof parsed.language === "string" && parsed.language ? parsed.language : DEFAULT_PREFS.language,
        voiceAutoRead: typeof parsed.voiceAutoRead === "boolean" ? parsed.voiceAutoRead : DEFAULT_PREFS.voiceAutoRead,
        voiceRate: typeof parsed.voiceRate === "string" && parsed.voiceRate ? parsed.voiceRate : DEFAULT_PREFS.voiceRate,
        density: (parsed as unknown as Record<string, unknown>).density === "compact" ? "compact" : DEFAULT_PREFS.density,
        reducedMotion: typeof (parsed as unknown as Record<string, unknown>).reducedMotion === "boolean" ? Boolean((parsed as unknown as Record<string, unknown>).reducedMotion) : DEFAULT_PREFS.reducedMotion,
        simulationMode: typeof (parsed as unknown as Record<string, unknown>).simulationMode === "boolean" ? Boolean((parsed as unknown as Record<string, unknown>).simulationMode) : DEFAULT_PREFS.simulationMode,
        expFlags: {
          rfc6962Trace: typeof ((parsed as unknown as Record<string, unknown>).expFlags as { rfc6962Trace?: unknown } | undefined)?.rfc6962Trace === "boolean"
            ? Boolean(((parsed as unknown as Record<string, unknown>).expFlags as { rfc6962Trace?: unknown }).rfc6962Trace)
            : DEFAULT_PREFS.expFlags.rfc6962Trace,
          denseTelemetry: typeof ((parsed as unknown as Record<string, unknown>).expFlags as { denseTelemetry?: unknown } | undefined)?.denseTelemetry === "boolean"
            ? Boolean(((parsed as unknown as Record<string, unknown>).expFlags as { denseTelemetry?: unknown }).denseTelemetry)
            : DEFAULT_PREFS.expFlags.denseTelemetry,
        },
      };
      if (typeof document !== "undefined") {
        document.documentElement.lang = prefs.language;
        document.documentElement.dataset.reducedMotion = prefs.reducedMotion ? "true" : "false";
      }
    } catch {
      prefs = { ...DEFAULT_PREFS };
    }
  }

  function savePrefs(): void {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
      if (typeof document !== "undefined") {
        document.documentElement.lang = prefs.language;
        document.documentElement.dataset.reducedMotion = prefs.reducedMotion ? "true" : "false";
      }
      prefsMsg = "Saved locally in this browser.";
      if (prefsTimer) clearTimeout(prefsTimer);
      prefsTimer = setTimeout(() => (prefsMsg = ""), 2000);
    } catch {
      prefsMsg = "Storage blocked - preferences not saved.";
    }
  }

  function resetPrefs(): void {
    prefs = { ...DEFAULT_PREFS };
    savePrefs();
    showToast("Preferences reset to defaults");
  }

  function resetLabFilters(): void {
    labQuery = "";
    labGroup = "all";
    labStatusFilter = "all";
  }

  function applyQuerySection(): void {
    const q = route.raw.split("?")[1] ?? "";
    const sec = new URLSearchParams(q).get("section");
    if (sec && (VALID_SECTIONS as readonly string[]).includes(sec)) {
      activeSection = sec as SectionId;
      showAllSections = false;
    }
  }

  $effect(() => {
    if (route.path === "/profile") {
      void route.raw;
      applyQuerySection();
    }
  });

  function selectSection(sec: SectionId): void {
    activeSection = sec;
    showAllSections = false;
    go(`/profile?section=${sec}`);
  }

  async function loadAll(): Promise<void> {
    if (!api.hasToken()) {
      expired = true;
      loading = false;
      return;
    }
    loading = true;
    err = "";
    expired = false;
    try {
      me = (await gateway.auth.me()) as unknown as Me;
      const k = (await gateway.auth.apiKeys()) as unknown;
      keys = asList(k, ["keys", "api_keys"]) as unknown as ApiKey[];
      const s = (await gateway.auth.sessions()) as Any;
      sessions = asList(s, ["sessions"]) as unknown as Session[];
    } catch (e) {
      if (!api.hasToken()) expired = true;
      else err = e instanceof Error ? e.message : "Could not load operator profile.";
    } finally {
      loading = false;
    }
  }

  async function loadExtras(): Promise<void> {
    if (!api.hasToken()) {
      permissions = [];
      auditRows = [];
      auditProv = "mock";
      return;
    }
    try {
      const p = await gateway.auth.permissions();
      const r = (p as Any)?.permissions;
      permissions = Array.isArray(r) ? r.map(String) : [];
    } catch {
      permissions = [];
    }
    auditLoading = true;
    auditErr = "";
    try {
      const a = await gateway.auth.auditLog();
      auditRows = asList(a, ["events", "logs", "items"]).slice(0, 30);
      auditProv = "live";
    } catch (e) {
      auditRows = [];
      auditProv = "mock";
      auditErr = e instanceof Error ? e.message : "Audit log unavailable.";
    } finally {
      auditLoading = false;
    }
  }

  async function loadBazarIdentityAndDeals(): Promise<void> {
    const t = bzToken();
    bzSignedIn = Boolean(t);
    if (!t) {
      bzProfile = null;
      bzProfileProv = "mock";
      deals = [];
      dealsProv = "mock";
      return;
    }
    bzProfileErr = "";
    try {
      bzProfile = asObj(await gateway.bazar.heraldMe(t));
      bzProfileProv = "live";
    } catch (e) {
      bzProfile = null;
      bzProfileProv = "mock";
      bzProfileErr = e instanceof Error ? e.message : "Notary profile unavailable.";
    }

    dealsLoading = true;
    dealsErr = "";
    try {
      deals = asList(await gateway.bazar.dealsInbox(t), ["deals", "items"]).slice(0, 20);
      dealsProv = "live";
    } catch (e) {
      deals = [];
      dealsProv = "mock";
      dealsErr = e instanceof Error ? e.message : "Notary deals unavailable.";
    } finally {
      dealsLoading = false;
    }
  }

  async function loadActivity(): Promise<void> {
    ordersLoading = true;
    ordersErr = "";
    try {
      orders = asList(await gateway.agora.orders(), ["orders", "items"]).slice(0, 20);
      ordersProv = "live";
    } catch (e) {
      orders = [];
      ordersProv = "mock";
      ordersErr = e instanceof Error ? e.message : "Mandate orders unavailable.";
    } finally {
      ordersLoading = false;
    }

    receiptsLoading = true;
    receiptsErr = "";
    try {
      receipts = asList(await gateway.conclave.receipts(), ["receipts", "items"]).slice(0, 20);
      receiptsProv = "live";
    } catch (e) {
      receipts = [];
      receiptsProv = "mock";
      receiptsErr = e instanceof Error ? e.message : "Receipts unavailable.";
    } finally {
      receiptsLoading = false;
    }

    disputesLoading = true;
    disputesErr = "";
    try {
      disputes = asList(await gateway.verdict.disputes(), ["disputes", "items"]).slice(0, 20);
      disputesProv = "live";
    } catch (e) {
      disputes = [];
      disputesProv = "mock";
      disputesErr = e instanceof Error ? e.message : "Disputes unavailable.";
    } finally {
      disputesLoading = false;
    }
  }

  async function loadReputation(): Promise<void> {
    merkleLoading = true;
    merkleErr = "";
    try {
      merkleInfo = asObj(await gateway.conclave.merkleStatus());
      merkleProv = "live";
    } catch (e) {
      merkleInfo = null;
      merkleProv = "mock";
      merkleErr = e instanceof Error ? e.message : "Merkle ledger status unavailable.";
    } finally {
      merkleLoading = false;
    }

    proofSummaryErr = "";
    try {
      proofSummary = asObj(await gateway.proof.summary());
      proofSummaryProv = "live";
    } catch (e) {
      proofSummary = null;
      proofSummaryProv = "mock";
      proofSummaryErr = e instanceof Error ? e.message : "Proof summary unavailable.";
    }

    try {
      const eng = asObj(await gateway.bazar.engineHealth());
      bzEngineStatus = strField(eng, ["status", "engine", "state"]) || "reachable";
      bzEngineProv = "live";
    } catch {
      bzEngineStatus = "unavailable";
      bzEngineProv = "mock";
    }
  }

  async function refreshAll(): Promise<void> {
    refreshing = true;
    await Promise.all([
      loadAll(),
      loadExtras(),
      loadBazarIdentityAndDeals(),
      loadActivity(),
      loadReputation(),
      loadKunStatus(),
      loadExtraActivity(),
    ]);
    lastSynced = formatUtcNow();
    refreshing = false;
  }

  async function onChangePassword(e: Event): Promise<void> {
    e.preventDefault();
    passErr = "";
    passMsg = "";
    if (newPass !== confirmPass) { passErr = "New passwords do not match."; return; }
    passBusy = true;
    try {
      await gateway.auth.changePassword({ old_password: oldPass, new_password: newPass });
      oldPass = ""; newPass = ""; confirmPass = "";
      passMsg = "Password updated.";
      if (revokeOthersOnChange) {
        await gateway.auth.logoutAll({}).catch(() => undefined);
        api.clearToken();
        gate.unlocked = false;
        expired = true;
        passMsg += " All sessions revoked - sign in again.";
      }
    } catch (ex) {
      passErr = ex instanceof Error ? ex.message : "Password change failed.";
    } finally {
      passBusy = false;
    }
  }

  async function onSignOut(): Promise<void> {
    await gateway.auth.logout({}).catch(() => undefined);
    api.clearToken();
    gate.unlocked = false;
    go("/auth");
  }

  async function setupMfa(): Promise<void> {
    mfaBusy = true; mfaMsg = "";
    try {
      const r = (await gateway.auth.mfaSetup()) as Any;
      mfaSetup = {
        secret: String(r.secret ?? ""),
        otpauth_url: String(r.otpauth_url ?? ""),
        backup_codes: Array.isArray(r.backup_codes) ? r.backup_codes.map(String) : [],
      };
    } catch (e) {
      mfaMsg = e instanceof Error ? e.message : "MFA setup failed.";
    } finally {
      mfaBusy = false;
    }
  }

  async function verifyMfa(): Promise<void> {
    if (mfaCode.trim().length !== 6) return;
    mfaBusy = true; mfaMsg = "";
    try {
      await gateway.auth.mfaVerify({ code: mfaCode.trim() });
      mfaSetup = null; mfaCode = ""; mfaMsg = "MFA active.";
      await loadAll();
    } catch (e) {
      mfaMsg = e instanceof Error ? e.message : "MFA verification failed.";
    } finally {
      mfaBusy = false;
    }
  }

  async function disableMfa(): Promise<void> {
    if (mfaCode.trim().length !== 6) { mfaMsg = "Enter a current code to disable."; return; }
    mfaBusy = true; mfaMsg = "";
    try {
      await gateway.auth.mfaDisable({ code: mfaCode.trim() });
      mfaCode = ""; mfaMsg = "MFA disabled.";
      await loadAll();
    } catch (e) {
      mfaMsg = e instanceof Error ? e.message : "MFA disable failed.";
    } finally {
      mfaBusy = false;
    }
  }

  async function createKey(): Promise<void> {
    keyBusy = true; keyMsg = ""; newRawKey = "";
    try {
      const r = (await gateway.auth.createApiKey({ label: keyLabel.trim() || undefined, is_test: keyTest, scopes: ["all"] })) as Any;
      newRawKey = String(r.api_key ?? "");
      keyLabel = "";
      keyMsg = "Key created - copy it now, it is shown once.";
      await loadAll();
    } catch (e) {
      keyMsg = e instanceof Error ? e.message : "Key create failed.";
    } finally {
      keyBusy = false;
    }
  }

  async function rotateKey(id: string): Promise<void> {
    keyBusy = true; keyMsg = ""; newRawKey = "";
    try {
      const r = (await gateway.auth.apiKeysRotate(id)) as Any;
      newRawKey = String(r.api_key ?? r.raw_key ?? "");
      keyMsg = "Key rotated - copy the new key now.";
      await loadAll();
    } catch (e) {
      keyMsg = e instanceof Error ? e.message : "Rotate failed.";
    } finally {
      keyBusy = false;
    }
  }

  function requestDeleteKey(id: string): void {
    if (armedKeyRevoke !== id) {
      armedKeyRevoke = id;
      if (armKeyTimer) clearTimeout(armKeyTimer);
      armKeyTimer = setTimeout(() => (armedKeyRevoke = null), 3500);
      return;
    }
    armedKeyRevoke = null;
    void deleteKey(id);
  }

  async function deleteKey(id: string): Promise<void> {
    keyBusy = true; keyMsg = "";
    try {
      await gateway.auth.deleteApiKey(id);
      keyMsg = "Key revoked.";
      await loadAll();
    } catch (e) {
      keyMsg = e instanceof Error ? e.message : "Revoke failed.";
    } finally {
      keyBusy = false;
    }
  }

  async function revokeSession(id: string): Promise<void> {
    err = "";
    try {
      await gateway.auth.deleteSession(id);
      showToast("Session revoked");
      await loadAll();
    } catch (e) {
      err = e instanceof Error ? e.message : "Session revoke failed.";
    }
  }

  async function refreshSession(): Promise<void> {
    err = "";
    try {
      const r = (await gateway.auth.refresh()) as Any;
      if (r.access_token) api.setToken(String(r.access_token));
      showToast("Session token refreshed");
      await loadAll();
    } catch (e) {
      if (!api.hasToken()) expired = true;
      else err = e instanceof Error ? e.message : "Refresh failed.";
    }
  }

  function requestLogoutAll(): void {
    if (!confirmLogoutAll) {
      confirmLogoutAll = true;
      if (armLogoutTimer) clearTimeout(armLogoutTimer);
      armLogoutTimer = setTimeout(() => (confirmLogoutAll = false), 3500);
      return;
    }
    confirmLogoutAll = false;
    void logoutAll();
  }

  async function logoutAll(): Promise<void> {
    try { await gateway.auth.logoutAll(); } catch { /* token may already be revoked */ }
    api.clearToken();
    gate.unlocked = false;
    expired = true;
  }

  async function popAttest(): Promise<void> {
    if (popPubkey.trim().length !== 5184) {
      popMsg = "Public key must be 5184 lowercase hex (ML-DSA-87).";
      return;
    }
    popBusy = true; popMsg = "";
    try {
      const r = (await gateway.auth.agentAttest({
        agent_id: popAgent.trim(),
        enclave_id: popEnclave.trim(),
        nonce: popNonce.trim(),
        public_key_hex: popPubkey.trim(),
        signature_hex: popSig.trim(),
        pqc_algorithm: "MLDSA87",
      })) as Any;
      popMsg = r.delegation_token || r.access_token ? "Attested - ephemeral delegation issued." : "Attested.";
    } catch (e) {
      popMsg = e instanceof Error ? e.message : "Attestation refused.";
    } finally {
      popBusy = false;
    }
  }

  onMount(() => {
    passkeySupportedNow = passkeysSupported();
    bzSignedIn = Boolean(bzToken());
    loadPrefs();
    applyQuerySection();
    void refreshAll();
    clockTimer = setInterval(() => {
      utcClock = formatUtcNow();
    }, 1000);
    window.addEventListener("keydown", handleKeyShortcut);
  });

  onDestroy(() => {
    if (clockTimer) clearInterval(clockTimer);
    if (toastTimer) clearTimeout(toastTimer);
    if (copyKeyTimer) clearTimeout(copyKeyTimer);
    if (armLogoutTimer) clearTimeout(armLogoutTimer);
    if (armKeyTimer) clearTimeout(armKeyTimer);
    if (prefsTimer) clearTimeout(prefsTimer);
    if (typeof window !== "undefined") {
      window.removeEventListener("keydown", handleKeyShortcut);
    }
  });
  const identicon = $derived(identiconFromSeed(eip55Address || me?.tenant_id || handle || "harmos-guest"));
  const auditTotalH = $derived(filteredAudit.length * AUDIT_ROW_H);
  const auditStartIdx = $derived(Math.max(0, Math.floor(auditScrollTop / AUDIT_ROW_H) - 4));
  const auditEndIdx = $derived(
    Math.min(filteredAudit.length, Math.ceil((auditScrollTop + AUDIT_VIEW_H) / AUDIT_ROW_H) + 5),
  );
  const visibleAudit = $derived(filteredAudit.slice(auditStartIdx, auditEndIdx));
</script>

<main
  class="pf-shell"
  class:is-compact={prefs.density === "compact"}
  class:is-rm={prefs.reducedMotion}
  data-density={prefs.density}
  aria-label="Harmos user profile and Labs console"
>
  <div class="pf-frame hud-in wipe-in">
    <!-- Open Editorial Hero Header -->
    <header class="pf-hero" onpointermove={trackSpot}>
      <div class="hero-id-block">
        <div class="avatar-ring-wrap">
          <svg class="avatar-ring" viewBox="0 0 96 96" aria-hidden="true">
            <circle class="ar-ticks" cx="48" cy="48" r="46" />
            <circle class="ar-bg" cx="48" cy="48" r={RING_R} />
            {#if isIdentityVerified}
              <circle
                class="ar-val"
                cx="48"
                cy="48"
                r={RING_R}
                stroke-dasharray={RING_C}
                stroke-dashoffset={postureOffset}
                transform="rotate(-90 48 48)"
              />
            {/if}
          </svg>
          <div class="avatar-core" aria-label="Deterministic identicon">
            <svg viewBox="0 0 5 5" class="identicon-svg" role="img" aria-label="Account identicon derived from address bytes">
              {#each identicon.cells as on, idx (idx)}
                {#if on}
                  <rect
                    x={idx % 5}
                    y={Math.floor(idx / 5)}
                    width="1"
                    height="1"
                    rx="0.14"
                    fill="hsl({(idx + Math.floor(idx / 5)) % 2 === 0 ? identicon.hue : identicon.accentHue} 78% 66%)"
                  />
                {/if}
              {/each}
            </svg>
          </div>
          <span
            class="avatar-dot"
            class:is-online={Boolean(me)}
            title={isIdentityVerified ? "Verified identity factor present" : me ? "Signed in (unverified)" : "Guest"}
            aria-hidden="true"
          ></span>
        </div>

        <div class="hero-meta">
          <div class="eyebrow-row mono">
            <span class="presence-dot" class:is-online={Boolean(me)} aria-hidden="true"></span>
            <span class="pf-eyebrow">{me ? "OPERATOR SESSION" : "GUEST OBSERVER"}</span>
            <span class="meta-sep" aria-hidden="true">·</span>
            <span class="grade-txt" style="color: {postureGrade.tone};">{postureGrade.label} {dispPosture}%</span>
            {#if isIdentityVerified}
              <span class="verified-chip mono">VERIFIED</span>
            {/if}
            <span class="meta-sep mb-hide-sm" aria-hidden="true">·</span>
            <span class="mb-dim mb-hide-sm">UTC {utcClock}</span>
            <span class="meta-sep mb-hide-md" aria-hidden="true">·</span>
            <span class="mb-dim mb-hide-md">SYNC {lastSynced}</span>
          </div>

          <h1 class="pf-title font-display">{displayName}</h1>

          <div class="hero-subline mono">
            <CopyChip value={`@${handle}`} label={`@${handle}`} ariaLabel="Copy handle" />
            {#if eip55Address}
              <CopyChip value={eip55Address} label={`${eip55Address.slice(0, 8)}…${eip55Address.slice(-6)}`} ariaLabel="Copy EIP-55 address" accent={true} />
            {:else}
              <span class="pill-muted">EVM address: not reported</span>
            {/if}
            {#if me?.tenant_id}
              <CopyChip value={me.tenant_id} label={`TENANT ${me.tenant_id.slice(0, 8)}…`} ariaLabel="Copy tenant ID" />
            {/if}
          </div>

          <div class="real-badges mono">
            <span class="m-chip" class:is-on={Boolean(me?.role)}>
              <i class="mc-dot" aria-hidden="true"></i>{me?.role ? `ROLE ${me.role}` : "ROLE GUEST"}
            </span>
            <span class="m-chip" class:is-on={emailVerifiedReal === true}>
              <i class="mc-dot" aria-hidden="true"></i>{emailVerifiedReal === true ? "EMAIL VERIFIED" : emailVerifiedReal === false ? "EMAIL UNVERIFIED" : "EMAIL NOT REPORTED"}
            </span>
            <span class="m-chip" class:is-on={webauthnEnrolledReal === true}>
              <i class="mc-dot" aria-hidden="true"></i>{webauthnEnrolledReal === true ? "WEBAUTHN ENROLLED" : webauthnEnrolledReal === false ? "WEBAUTHN NOT ENROLLED" : passkeySupportedNow ? "WEBAUTHN READY (UNREPORTED)" : "WEBAUTHN UNSUPPORTED"}
            </span>
          </div>
          <p class="harmos-plain-sub" data-plain-subtitle="1">Manage your identity, security controls, activity, ledger standing, preferences, and Labs modules.</p>
        </div>
      </div>

      <div class="hero-actions">
        <ProvChip source={loading ? "sim" : err ? "error" : expired ? "mock" : "live"} />
        <button
          type="button"
          class="pf-btn pf-btn-quiet mono"
          class:is-loading={refreshing}
          aria-busy={refreshing}
          disabled={refreshing}
          onclick={() => void refreshAll()}
        >
          {refreshing ? "SYNCING…" : "REFRESH"}
        </button>
        {#if me}
          <button type="button" class="pf-btn pf-btn-danger mono" onclick={() => void onSignOut()}>SIGN OUT</button>
        {:else if !loading}
          <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
        {/if}
      </div>
    </header>

    <!-- Full-Width Sticky Top Underline Tab Bar with sliding translateX indicator -->
    <div class="top-tabs-bar mono">
      <div bind:this={tabListEl} class="top-tabs" role="tablist" aria-label="Profile sections">
        {#each SECTION_META as sec, i (sec.id)}
          {@const count = tabTotalCount(sec.id)}
          {@const isSelected = !showAllSections && activeSection === sec.id}
          <button
            id={`tab-${sec.id}`}
            type="button"
            role="tab"
            class="top-tab"
            class:is-active={isSelected}
            aria-selected={isSelected}
            aria-controls={`prof-${sec.id}`}
            tabindex={isSelected || (showAllSections && i === 0) ? 0 : -1}
            onkeydown={(e) => onTabKeydown(e, i)}
            onclick={() => selectSection(sec.id)}
          >
            <span class="tt-icon" aria-hidden="true">{sec.icon}</span>
            <span>{sec.label}</span>
            {#if count !== null}<sup>{count}</sup>{/if}
          </button>
        {/each}
        {#if tabReady && tabIndW > 0 && !showAllSections}
          <span
            class="tab-slider"
            aria-hidden="true"
            style={`transform: translateX(${tabIndX}px) scaleX(${tabIndW});`}
          ></span>
        {/if}
      </div>
      <button
        type="button"
        class="all-toggle mono"
        class:is-active={showAllSections}
        aria-pressed={showAllSections}
        onclick={() => (showAllSections = !showAllSections)}
      >
        {showAllSections ? "SINGLE TAB" : "ALL SECTIONS"}
        <kbd class="ri-kbd mb-hide-sm">A</kbd>
      </button>
    </div>

    <!-- Open Hairline Telemetry Ribbon -->
    <div class="ribbon mono" role="region" aria-label="Account telemetry overview">
      <button type="button" class="rib-item" style="--rc: var(--intel);" onclick={() => selectSection("identity")} title="Computed from account posture checklist">
        <span class="rib-k">POSTURE</span>
        <strong class="rib-v tnum tone-intel">{dispPosture}%</strong>
        <span class="rib-sub">{postureDoneCount}/{postureChecks.length} ready</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--harmos);" onclick={() => selectSection("security")} title="Active sessions and API keys returned by /v1/auth">
        <span class="rib-k">SESSIONS</span>
        <strong class="rib-v tnum">{sessions.length}</strong>
        <span class="rib-sub">{keys.length} key{keys.length === 1 ? "" : "s"}</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--steel-violet);" onclick={() => selectSection("activity")} title="Loaded Notary deals and Mandate orders">
        <span class="rib-k">ACTIVITY</span>
        <strong class="rib-v tnum">{deals.length + orders.length + treeRows.length}</strong>
        <span class="rib-sub">{deals.length} deals · {orders.length} Mandate</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--ok);" onclick={() => selectSection("reputation")} title="Verified receipts returned by /v1/proof/summary">
        <span class="rib-k">RECEIPTS</span>
        <strong class="rib-v tnum tone-ok">{verifiedReceiptsNum !== null ? dispReceipts : "-"}</strong>
        <span class="rib-sub">{disputedCount} disputes</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--amber);" onclick={() => selectSection("labs")} title="Labs and simulation modules">
        <span class="rib-k">LABS</span>
        <strong class="rib-v tnum tone-amber">{LAB_ITEMS.length}</strong>
        <span class="rib-sub">{liveLabsCount} live · {simLabsCount} sim</span>
      </button>
    </div>

    <!-- Open Full-Width Workspace -->
    <div class="pf-workspace">
        <!-- 1 · IDENTITY -->
        {#if showAllSections || activeSection === "identity"}
          <section id="prof-identity" class="ws-sec op-sec" role="tabpanel" aria-labelledby="tab-identity" style="--stagger: 0;">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">01</span>
                <div>
                  <h2 class="sec-title font-display">IDENTITY</h2>
                  <span class="dim mono">Handle, identicon, EIP-55 address, member-since, and real badges.</span>
                </div>
              </div>
              <ProvChip source={loading ? "sim" : identityErr || err ? "error" : me ? "live" : bzProfileProv} />
            </div>

            {#if loading}
              <div class="skel-ledger" aria-busy="true" aria-label="Loading identity record">
                {#each [0, 1, 2, 3, 4, 5] as sk (sk)}
                  <div class="skel-row"><span class="skel w-30"></span><span class="skel w-65"></span></div>
                {/each}
              </div>
            {:else if err}
              <div class="err-card mono" role="alert">
                <span>{err}</span>
                <button type="button" class="mini-btn" onclick={() => void refreshAll()}>RETRY</button>
              </div>
            {/if}

            <div class="split-grid">
              <div class="split-col stagger-card" style="--stagger: 1;">
                <div class="band-head">
                  <h3 class="sub-t mono">ACCOUNT RECORD</h3>
                  <span class="state-tag mono" class:is-ok={isIdentityVerified}>{isIdentityVerified ? "VERIFIED" : me ? "SIGNED IN" : "GUEST"}</span>
                </div>
                {#if expired || !me}
                  <div class="empty-inline">
                    <p class="dim">Sign in to inspect your account record, tenant ID, and checksummed address.</p>
                    <div class="row-actions">
                      <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
                      <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/reset-password")}>RESET PASSWORD</button>
                    </div>
                  </div>
                {:else}
                  <dl class="kv-ledger mono">
                    <dt>DISPLAY NAME</dt><dd>{displayName}</dd>
                    <dt>HANDLE</dt><dd><CopyChip variant="inline" value={`@${handle}`} label={`@${handle}`} ariaLabel="Copy handle" /></dd>
                    <dt>TENANT</dt><dd><CopyChip variant="inline" value={me.tenant_id} label={me.tenant_id} ariaLabel="Copy tenant ID" /></dd>
                    <dt>EVM ADDRESS</dt>
                    <dd>
                      {#if eip55Address}
                        <CopyChip variant="inline" value={eip55Address} label={eip55Address} ariaLabel="Copy EIP-55 EVM address" accent={true} />
                      {:else}
                        <span class="is-dim">not reported by gateway</span>
                      {/if}
                    </dd>
                    <dt>EMAIL</dt>
                    <dd class:is-dim={email === "not reported"}>
                      {email}
                      {#if emailVerifiedReal === true}<span class="inline-badge is-ok">VERIFIED</span>{/if}
                    </dd>
                    <dt>ROLE · PLAN</dt><dd class="tone-proof">{me.role} · {me.plan}</dd>
                    <dt>CLEARANCE</dt><dd>{me.clearance}</dd>
                    <dt>AUTH METHOD</dt><dd>{me.auth_method}</dd>
                    <dt>MEMBER SINCE</dt>
                    <dd class:is-dim={!me.created_at} title={fmtAbsUtc(me.created_at)}>
                      {me.created_at ? `${accountAgeLabel(me.created_at)}` : "not reported"}
                    </dd>
                    {#if me.elevated_clearance}
                      <dt>ELEVATED</dt><dd class="tone-ok">{me.elevated_clearance} · {me.elevation_expires_in_seconds ?? 0}s</dd>
                    {/if}
                  </dl>
                {/if}
                {#if bzProfileErr}
                  <div class="err-card mono" role="alert">
                    <span>Notary identity: {bzProfileErr}</span>
                    <button type="button" class="mini-btn" onclick={() => void loadBazarIdentityAndDeals()}>RETRY</button>
                  </div>
                {/if}
              </div>

              <div class="split-col split-sep stagger-card" style="--stagger: 2;">
                <div class="band-head">
                  <h3 class="sub-t mono">SECURITY POSTURE</h3>
                  <span class="grade-txt mono tnum" style="color: {postureGrade.tone};">{postureGrade.label} · {dispPosture}%</span>
                </div>
                <div class="meter-4" aria-hidden="true">
                  {#each postureChecks as chk, i (chk.id)}
                    <span class="m-seg" class:is-on={i < postureDoneCount} style="--mc: {postureGrade.tone};"></span>
                  {/each}
                </div>
                <div class="row-list zebra-list">
                  {#each postureChecks as chk (chk.id)}
                    <div class="row-line" class:is-done={chk.done}>
                      <span class="p-dot" aria-hidden="true">{chk.done ? "✓" : "○"}</span>
                      <span class="p-lbl">{chk.label}</span>
                      {#if !chk.done}
                        <span class="row-acts">
                          {#if chk.target}
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go(chk.target!)}>{chk.action}</button>
                          {:else if chk.section}
                            <button type="button" class="mini-btn mono" onclick={() => selectSection(chk.section!)}>{chk.action}</button>
                          {:else if chk.passkey}
                            <button type="button" class="mini-btn mono" onclick={() => (showPasskey = true)}>{chk.action}</button>
                          {/if}
                        </span>
                      {:else}
                        <span class="done-tag mono">READY</span>
                      {/if}
                    </div>
                  {/each}
                </div>
              </div>
            </div>

            <div class="band band-top stagger-card" style="--stagger: 3;">
              <div class="band-head">
                <div>
                  <h3 class="sub-t mono">WEBAUTHN PASSKEY</h3>
                  <span class="dim mono">Hardware-bound or platform biometric credential</span>
                </div>
                <button type="button" class="pf-btn pf-btn-accent mono" onclick={() => (showPasskey = !showPasskey)}>
                  {showPasskey ? "HIDE PASSKEY" : "ADD A PASSKEY"}
                </button>
              </div>
              {#if showPasskey}
                <div class="passkey-wrap">
                  <PasskeySignIn />
                </div>
              {/if}
            </div>
          </section>
        {/if}

        <!-- 2 · SECURITY -->
        {#if showAllSections || activeSection === "security"}
          <section id="prof-security" class="ws-sec op-sec" role="tabpanel" aria-labelledby="tab-security" style="--stagger: 0;">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">02</span>
                <div>
                  <h2 class="sec-title font-display">SECURITY</h2>
                  <span class="dim mono">Sessions, credentials, passkeys, API keys, and virtualized audit log.</span>
                </div>
              </div>
              <ProvChip source={loading ? "sim" : err || sessionsProv === "error" || keysProv === "error" ? "error" : expired ? "mock" : "live"} />
            </div>

            {#if expired}
              <div class="empty-inline">
                <p class="dim">Sign in to manage sessions, passwords, passkeys, API keys, and your audit log.</p>
                <div class="row-actions">
                  <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
                  <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/reset-password")}>RESET PASSWORD</button>
                </div>
              </div>
            {:else if loading}
              <div class="skel-ledger" aria-busy="true" aria-label="Loading security controls">
                {#each [0, 1, 2, 3] as sk (sk)}
                  <div class="skel-row"><span class="skel w-25"></span><span class="skel w-55"></span><span class="skel w-20"></span></div>
                {/each}
              </div>
            {:else}
              <div class="split-grid">
                <div class="split-col stagger-card" style="--stagger: 1;">
                  <div class="band-head">
                    <h3 class="sub-t mono">TWO-FACTOR · TOTP</h3>
                    <span class="state-tag mono" class:is-ok={Boolean(me?.mfa_enabled)}>
                      {me?.mfa_enabled ? "ACTIVE" : "OFF"}
                    </span>
                  </div>
                  {#if me?.mfa_enabled}
                    <p class="dim">RFC 6238 authenticator active. Enter a current 6-digit code only if disabling.</p>
                    <div class="row-inline">
                      <input class="field field-code mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="current MFA code" />
                      <button type="button" class="pf-btn pf-btn-danger mono" class:is-loading={mfaBusy} aria-busy={mfaBusy} disabled={mfaBusy} onclick={disableMfa}>DISABLE</button>
                    </div>
                  {:else if mfaSetup}
                    <div class="mfa-steps mono" aria-label="Setup steps">
                      <span class="is-step-on">1 · SECRET</span>
                      <span class="is-step-on">2 · BACKUP</span>
                      <span class:is-step-on={mfaCode.length === 6}>3 · VERIFY</span>
                    </div>
                    <div class="copy-row">
                      <code class="secret-box mono">{mfaSetup.secret}</code>
                      <CopyChip value={mfaSetup.secret} label="COPY" ariaLabel="Copy TOTP secret" accent={true} />
                    </div>
                    <div class="url-box mono">{mfaSetup.otpauth_url}</div>
                    <div class="band-head">
                      <span class="tiny-lbl mono">RECOVERY CODES (SHOWN ONCE)</span>
                      <CopyChip value={(mfaSetup?.backup_codes ?? []).join("\n")} label="COPY ALL" ariaLabel="Copy backup codes" />
                    </div>
                    <div class="codes-grid mono">{#each mfaSetup.backup_codes as c (c)}<span>{c}</span>{/each}</div>
                    <div class="row-inline">
                      <input class="field field-code mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="MFA code" />
                      <button type="button" class="pf-btn pf-btn-accent mono" class:is-loading={mfaBusy} aria-busy={mfaBusy} disabled={mfaBusy || mfaCode.length !== 6} onclick={verifyMfa}>VERIFY</button>
                    </div>
                  {:else}
                    <p class="dim">Protect this operator identity with a time-based authenticator factor.</p>
                    <button type="button" class="pf-btn pf-btn-accent mono" class:is-loading={mfaBusy} aria-busy={mfaBusy} disabled={mfaBusy} onclick={setupMfa}>{mfaBusy ? "PREPARING…" : "SET UP TOTP"}</button>
                  {/if}
                  {#if mfaMsg}<div class="inline-msg mono">{mfaMsg}</div>{/if}
                </div>

                <div class="split-col split-sep stagger-card" style="--stagger: 2;">
                  <h3 class="sub-t mono">CHANGE PASSWORD</h3>
                  <form class="form-stack" onsubmit={onChangePassword}>
                    <div class="pw-input-wrap">
                      <input class="field mono" type={showOldPass ? "text" : "password"} bind:value={oldPass} placeholder="Current password" autocomplete="current-password" required />
                      <button type="button" class="pw-eye mono" onclick={() => (showOldPass = !showOldPass)} aria-label={showOldPass ? "Hide current password" : "Show current password"}>
                        {showOldPass ? "HIDE" : "SHOW"}
                      </button>
                    </div>
                    <div class="pw-input-wrap">
                      <input class="field mono" type={showNewPass ? "text" : "password"} bind:value={newPass} placeholder="New password" autocomplete="new-password" required />
                      <button type="button" class="pw-eye mono" onclick={() => (showNewPass = !showNewPass)} aria-label={showNewPass ? "Hide new password" : "Show new password"}>
                        {showNewPass ? "HIDE" : "SHOW"}
                      </button>
                    </div>
                    <div class="pw-strength-wrap" aria-live="polite">
                      <div class="meter-4" aria-hidden="true">
                        {#each [0, 1, 2, 3] as idx (idx)}
                          <span class="m-seg" class:is-on={idx < pwScore} style="--mc: {pwMeta.tone};"></span>
                        {/each}
                      </div>
                      <span class="mono pw-label" style="color: {pwMeta.tone};">{pwMeta.label}</span>
                    </div>
                    <div class="pw-rules mono">
                      {#each pwRules as rule (rule.id)}
                        <span class:is-ok={rule.ok}>{rule.ok ? "✓" : "·"} {rule.label}</span>
                      {/each}
                    </div>
                    <input class="field mono" type={showNewPass ? "text" : "password"} bind:value={confirmPass} placeholder="Confirm new password" autocomplete="new-password" required />
                    {#if pwMatchState !== "empty"}
                      <span class="mono tiny-lbl" class:tone-ok={pwMatchState === "match"} class:tone-alert={pwMatchState === "mismatch"}>
                        {pwMatchState === "match" ? "✓ Passwords match" : "✕ Passwords do not match"}
                      </span>
                    {/if}
                    <label class="check-row mono"><input type="checkbox" bind:checked={revokeOthersOnChange} /> Revoke other sessions on change</label>
                    {#if passErr}<div class="err-card mono" role="alert"><span>{passErr}</span></div>{/if}
                    {#if passMsg}<div class="inline-ok mono" role="status">{passMsg}</div>{/if}
                    <div class="row-actions">
                      <button type="submit" class="pf-btn pf-btn-accent mono" class:is-loading={passBusy} aria-busy={passBusy} disabled={passBusy}>{passBusy ? "SAVING…" : "UPDATE PASSWORD"}</button>
                      <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/reset-password")}>RESET LINK</button>
                    </div>
                  </form>
                </div>
              </div>

              <!-- Active Sessions -->
              <div class="band band-top stagger-card" style="--stagger: 3;">
                <div class="band-head">
                  <div>
                    <h3 class="sub-t mono">ACTIVE SESSIONS · {sessions.length}</h3>
                    <span class="tiny-lbl mono">Device, IP, last seen, and current-session marker when reported by the gateway.</span>
                  </div>
                  <div class="row-actions">
                    <ProvChip source={sessionsProv} />
                    <button type="button" class="pf-btn pf-btn-quiet mono" onclick={refreshSession}>REFRESH TOKEN</button>
                    <button
                      type="button"
                      class="pf-btn pf-btn-danger mono"
                      class:is-loading={revokeOthersBusy}
                      aria-busy={revokeOthersBusy}
                      disabled={sessions.length <= 1 || revokeOthersBusy}
                      title={sessions.length <= 1 ? "Only one active session exists" : "Revoke all sessions except this one"}
                      onclick={() => (confirmRevokeOthersOpen = true)}
                    >
                      Revoke {otherSessionCount} other session{otherSessionCount === 1 ? "" : "s"}
                    </button>
                    <button
                      type="button"
                      class="pf-btn pf-btn-danger mono"
                      class:is-armed={confirmLogoutAll}
                      onclick={requestLogoutAll}
                    >{confirmLogoutAll ? "CONFIRM LOG OUT ALL?" : "LOG OUT ALL"}</button>
                  </div>
                </div>
                {#if revokeOthersErr}
                  <div class="err-card mono" role="alert">
                    <span>{revokeOthersErr}</span>
                    <button type="button" class="mini-btn" onclick={() => (confirmRevokeOthersOpen = true)}>RETRY</button>
                  </div>
                {/if}
                <div class="sticky-table-wrap">
                  <div class="tbl-head mono">
                    <span>DEVICE</span><span>IP</span><span>LAST SEEN</span><span>ACTION</span>
                  </div>
                  <div class="row-list zebra-list">
                    {#each sessions as s (s.session_id)}
                      <div class="tbl-row mono">
                        <span class="ir-main">
                          {parseUA(s.user_agent)}
                          {#if s.is_current}<span class="inline-badge is-ok">CURRENT</span>{/if}
                        </span>
                        <span class="ir-pill">{s.client_ip}</span>
                        <span class="ir-ts tnum" title={fmtAbsUtc(s.last_active_at)}>{fmtRelAge(s.last_active_at)}</span>
                        <span class="row-acts">
                          <button type="button" class="mini-btn is-danger mono" onclick={() => revokeSession(s.session_id)}>REVOKE</button>
                        </span>
                      </div>
                    {:else}
                      <div class="empty-inline">
                        <p class="dim">No active sessions were returned for this account.</p>
                        <button type="button" class="mini-btn mono" onclick={() => void refreshAll()}>REFRESH SESSIONS</button>
                      </div>
                    {/each}
                  </div>
                </div>
              </div>

              <!-- Passkeys add / remove status -->
              <div class="band band-top stagger-card" style="--stagger: 4;">
                <div class="band-head">
                  <div>
                    <h3 class="sub-t mono">PASSKEYS</h3>
                    <span class="tiny-lbl mono">Add a biometric or security key; listing and removing enrolled keys awaits a gateway endpoint.</span>
                  </div>
                  <ProvChip source="sim" title="Enrollment works via /v1/auth; list/remove route not yet exposed" />
                </div>
                <div class="row-actions">
                  <button type="button" class="pf-btn pf-btn-accent mono" onclick={() => (showPasskey = !showPasskey)}>
                    {showPasskey ? "HIDE ENROLLMENT" : "ADD PASSKEY"}
                  </button>
                  <button type="button" class="pf-btn pf-btn-quiet mono" disabled title="No passkey list/remove endpoint in api-contract.ts">REMOVE PASSKEY (UNAVAILABLE)</button>
                </div>
              </div>

              <!-- API Key Vault -->
              <div class="band band-top stagger-card" style="--stagger: 5;">
                <div class="band-head">
                  <h3 class="sub-t mono">API KEY VAULT · {keys.length}</h3>
                  <div class="filter-row mono">
                    <ProvChip source={keysProv} />
                    <input type="search" class="field field-sm mono" bind:value={keyQuery} placeholder="Search label or fp…" aria-label="Search API keys" />
                    <div class="seg-group">
                      <button type="button" class="seg-btn" class:is-active={keyFilter === "all"} onclick={() => (keyFilter = "all")}>ALL ({keys.length})</button>
                      <button type="button" class="seg-btn" class:is-active={keyFilter === "prod"} onclick={() => (keyFilter = "prod")}>PROD ({prodKeyCount})</button>
                      <button type="button" class="seg-btn" class:is-active={keyFilter === "dev"} onclick={() => (keyFilter = "dev")}>DEV ({devKeyCount})</button>
                    </div>
                  </div>
                </div>
                {#if keysErr}
                  <div class="err-card mono" role="alert">
                    <span>{keysErr}</span>
                    <button type="button" class="mini-btn" onclick={() => void loadAll()}>RETRY</button>
                  </div>
                {/if}
                {#if newRawKey}
                  <div class="rawkey-box" role="alert">
                    <span class="mono">REVEALED ONCE - COPY NOW</span>
                    <code class="mono">{newRawKey}</code>
                    <CopyChip value={newRawKey} label="COPY KEY" ariaLabel="Copy new API key" accent={true} />
                  </div>
                {/if}
                <div class="row-inline">
                  <input class="field mono" type="text" bind:value={keyLabel} placeholder="New key label" aria-label="key label" />
                  <label class="check-row mono"><input type="checkbox" bind:checked={keyTest} /> DEV / TEST</label>
                  <button type="button" class="pf-btn pf-btn-accent mono" class:is-loading={keyBusy} aria-busy={keyBusy} disabled={keyBusy} onclick={createKey}>{keyBusy ? "CREATING…" : "CREATE KEY"}</button>
                </div>
                {#if keyMsg}<div class="inline-msg mono">{keyMsg}</div>{/if}
                <div class="sticky-table-wrap">
                  <div class="tbl-head tbl-head-5 mono">
                    <span>LABEL</span><span>MASKED KEY</span><span>CREATED</span><span>LAST USED</span><span>ACTIONS</span>
                  </div>
                  <div class="row-list zebra-list">
                    {#each filteredKeys as k (k.key_id)}
                      {@const exp = expiryBadge(k.expires_at)}
                      <div class="tbl-row tbl-row-5 mono">
                        <span class="ir-main">
                          <span class="badge" class:is-amber={k.is_test} class:is-ok={!k.is_test}>{k.is_test ? "DEV" : "PROD"}</span>
                          {k.label}
                        </span>
                        <CopyChip variant="inline" value={k.fingerprint} label={maskApiKey(k.fingerprint, k.key_id)} ariaLabel="Copy key fingerprint" />
                        <span class="ir-ts tnum" title={fmtAbsUtc(k.created_at)}>{fmtRelAge(k.created_at)}</span>
                        <span class="ir-ts tnum" title={k.last_used_at ? fmtAbsUtc(k.last_used_at) : "Never used"}>
                          {k.last_used_at ? fmtRelAge(k.last_used_at) : "never"}
                          {#if exp.expired}<span class="inline-badge is-alert">EXPIRED</span>{/if}
                        </span>
                        <span class="row-acts">
                          <button type="button" class="mini-btn mono" disabled={keyBusy} onclick={() => rotateKey(k.key_id)}>ROTATE</button>
                          <button type="button" class="mini-btn is-danger mono" disabled={keyBusy} onclick={() => (confirmRevokeKey = k)}>REVOKE</button>
                        </span>
                      </div>
                    {:else}
                      <div class="empty-inline">
                        <p class="dim">No API keys match this filter.</p>
                        <button type="button" class="mini-btn mono" onclick={() => { keyFilter = "all"; keyQuery = ""; }}>CLEAR FILTER</button>
                      </div>
                    {/each}
                  </div>
                </div>
              </div>

              <!-- Virtualized Audit Log -->
              <div class="band band-top stagger-card" style="--stagger: 6;">
                <div class="band-head">
                  <h3 class="sub-t mono">AUDIT LOG · {filteredAudit.length}</h3>
                  <div class="filter-row">
                    <input type="search" class="field field-sm mono" bind:value={auditQuery} placeholder="Filter events…" aria-label="Filter audit log" />
                    <ProvChip source={auditLoading ? "sim" : auditErr ? "error" : auditProv} />
                  </div>
                </div>
                <div class="scope-row mono">
                  <span class="tiny-lbl">SCOPES:</span>
                  {#if permissions.length}
                    {#each permissions as sc (sc)}<span class="ir-pill">{sc}</span>{/each}
                  {:else}
                    <span class="pill-muted">none reported</span>
                  {/if}
                </div>
                {#if auditLoading}
                  <div class="skel-ledger" aria-busy="true">
                    {#each [0, 1, 2, 3] as sk (sk)}<div class="skel-row"><span class="skel w-55"></span><span class="skel w-25"></span></div>{/each}
                  </div>
                {:else if auditErr}
                  <div class="err-card mono" role="alert">
                    <span>{auditErr}</span>
                    <button type="button" class="mini-btn" onclick={() => void loadExtras()}>RETRY</button>
                  </div>
                {:else if filteredAudit.length === 0}
                  <div class="empty-inline">
                    <p class="dim">No audit entries match your search.</p>
                    <button type="button" class="mini-btn mono" onclick={() => (auditQuery = "")}>CLEAR SEARCH</button>
                  </div>
                {:else}
                  <div
                    class="virt-scroll"
                    style="height: {AUDIT_VIEW_H}px;"
                    onscroll={(e) => (auditScrollTop = (e.currentTarget as HTMLDivElement).scrollTop)}
                    aria-label="Virtualized audit log"
                  >
                    <div class="tbl-head tbl-head-2 mono is-sticky"><span>EVENT</span><span>TIME</span></div>
                    <div style="height: {auditTotalH}px; position: relative;">
                      {#each visibleAudit as row, localIdx (auditStartIdx + localIdx)}
                        {@const absIdx = auditStartIdx + localIdx}
                        {@const rawTs = (row.timestamp ?? row.created_at) as number | string | null}
                        <div
                          class="virt-row mono"
                          class:is-zebra={absIdx % 2 === 1}
                          style="height: {AUDIT_ROW_H}px; transform: translateY({absIdx * AUDIT_ROW_H}px);"
                        >
                          <span class="ir-main">
                            <span class="event-dot" aria-hidden="true"></span>
                            {strField(row, ["action", "event_type"]) || "EVENT"}
                          </span>
                          <span class="ir-ts tnum" title={fmtAbsUtc(rawTs)}>{fmtRelAge(rawTs)}</span>
                        </div>
                      {/each}
                    </div>
                  </div>
                {/if}
              </div>

              <details class="band band-top pop-drawer">
                <summary class="sub-t mono clickable">ADVANCED · AGENT PROOF OF POSSESSION (ML-DSA-87)</summary>
                <div class="pop-body">
                  <p class="dim">Software key possession verification only; no hardware state is claimed.</p>
                  <div class="three-col">
                    <input class="field mono" type="text" bind:value={popAgent} placeholder="agent id" aria-label="agent id" />
                    <input class="field mono" type="text" bind:value={popEnclave} placeholder="enclave id" aria-label="enclave id" />
                    <input class="field mono" type="text" bind:value={popNonce} placeholder="nonce" aria-label="nonce" />
                  </div>
                  <textarea class="field mono" bind:value={popPubkey} placeholder="ML-DSA-87 public key: 5184 lowercase hex" rows="2" aria-label="public key"></textarea>
                  <textarea class="field mono" bind:value={popSig} placeholder="signature hex over agent:enclave:nonce" rows="2" aria-label="signature"></textarea>
                  <button type="button" class="pf-btn pf-btn-accent mono" class:is-loading={popBusy} aria-busy={popBusy} disabled={popBusy || popPubkey.length !== 5184} onclick={popAttest}>{popBusy ? "ATTESTING…" : "ATTEST AGENT"}</button>
                  {#if popMsg}<div class="inline-msg mono">{popMsg}</div>{/if}
                </div>
              </details>
            {/if}
          </section>
        {/if}

        <!-- 3 · ACTIVITY -->
        {#if showAllSections || activeSection === "activity"}
          <section id="prof-activity" class="ws-sec op-sec" role="tabpanel" aria-labelledby="tab-activity" style="--stagger: 0;">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">03</span>
                <div>
                  <h2 class="sec-title font-display">ACTIVITY</h2>
                  <span class="dim mono">Deals, proofs, receipts, trees touched, Ask queries, and governance votes.</span>
                </div>
              </div>
              <input type="search" class="field field-sm mono" bind:value={activityQuery} placeholder="Search activity…" aria-label="Search activity" />
            </div>

            <div class="band stagger-card" style="--stagger: 1;">
              <ProfileSparkline
                labels={sparkData.labels}
                counts={sparkData.counts}
                total={sparkData.total}
                reduced={prefs.reducedMotion}
              />
            </div>

            <div class="sub-tabs mono" role="group" aria-label="Filter activity">
              <button type="button" class="sub-tab" class:is-active={activityTab === "all"} onclick={() => (activityTab = "all")}>ALL</button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "deals"} onclick={() => (activityTab = "deals")}>DEALS <sup>{deals.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "orders"} onclick={() => (activityTab = "orders")}>AGORA <sup>{orders.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "receipts"} onclick={() => (activityTab = "receipts")}>RECEIPTS <sup>{receipts.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "trees"} onclick={() => (activityTab = "trees")}>TREES <sup>{treeRows.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "ask"} onclick={() => (activityTab = "ask")}>ASK <sup>{askRows.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "votes"} onclick={() => (activityTab = "votes")}>VOTES</button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "disputes"} onclick={() => (activityTab = "disputes")}>DISPUTES <sup>{disputes.length}</sup></button>
            </div>

            <div class="split-grid">
              {#if activityTab === "all" || activityTab === "deals"}
                <div class="split-col stagger-card" style="--stagger: 2;">
                  <div class="band-head">
                    <h3 class="sub-t mono">⬡ BAZAR DEALS</h3>
                    <ProvChip source={dealsLoading ? "sim" : dealsErr ? "error" : dealsProv} />
                  </div>
                  {#if !bzSignedIn}
                    <div class="empty-inline">
                      <p class="dim">Sign in to Notary to see your active deals.</p>
                      <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/bazar")}>OPEN BAZAR ↗</button>
                    </div>
                  {:else if dealsLoading}
                    <div class="skel-row"><span class="skel w-65"></span><span class="skel w-25"></span></div>
                  {:else if dealsErr}
                    <div class="err-card mono" role="alert"><span>{dealsErr}</span><button type="button" class="mini-btn" onclick={() => void loadBazarIdentityAndDeals()}>RETRY</button></div>
                  {:else if filteredDeals.length === 0}
                    <div class="empty-inline">
                      <p class="dim">No Notary deals found yet.</p>
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/bazar")}>BROWSE BAZAR ↗</button>
                    </div>
                  {:else}
                    <div class="row-list zebra-list">
                      {#each filteredDeals as d, i (i)}
                        {@const did = strField(d, ["deal_id", "id"])}
                        <div class="row-line mono">
                          <span class="ir-main">{strField(d, ["title", "listing_title", "deal_id", "id"]) || "Deal"}</span>
                          <span class="badge">{strField(d, ["state", "status"]) || "open"}</span>
                          <span class="row-acts">
                            {#if did}
                              <CopyChip variant="icon" value={did} ariaLabel="Copy deal ID" />
                              <button data-nav type="button" class="mini-btn mono" onclick={() => go(`/bazar/deal/${encodeURIComponent(did)}`)}>OPEN ↗</button>
                            {/if}
                          </span>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "receipts"}
                <div class="split-col stagger-card" style="--stagger: 3;">
                  <div class="band-head">
                    <h3 class="sub-t mono">◈ RECEIPTS & PROOFS</h3>
                    <ProvChip source={receiptsLoading ? "sim" : receiptsErr ? "error" : receiptsProv} />
                  </div>
                  {#if receiptsLoading}
                    <div class="skel-row"><span class="skel w-65"></span><span class="skel w-25"></span></div>
                  {:else if receiptsErr}
                    <div class="err-card mono" role="alert"><span>{receiptsErr}</span><button type="button" class="mini-btn" onclick={() => void loadActivity()}>RETRY</button></div>
                  {:else if filteredReceipts.length === 0}
                    <div class="empty-inline">
                      <p class="dim">No receipts recorded yet.</p>
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/forge")}>OPEN PROOF FORGE ↗</button>
                    </div>
                  {:else}
                    <div class="row-list zebra-list">
                      {#each filteredReceipts as rc, i (i)}
                        {@const rid = strField(rc, ["receipt_id", "id", "receipt_number"])}
                        <div class="row-line mono">
                          <span class="ir-main">{rid || "Receipt"}</span>
                          <span class="badge">{strField(rc, ["verdict", "status"]) || "recorded"}</span>
                          <span class="row-acts">
                            {#if rid}
                              <CopyChip variant="icon" value={rid} ariaLabel="Copy receipt ID" />
                              <button data-nav type="button" class="mini-btn mono" onclick={() => go(`/verify/${encodeURIComponent(rid)}`)}>VERIFY ↗</button>
                            {/if}
                          </span>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "trees"}
                <div class="split-col stagger-card" style="--stagger: 4;">
                  <div class="band-head">
                    <h3 class="sub-t mono">⑂ TREES TOUCHED</h3>
                    <ProvChip source={treesLoading ? "sim" : treesErr ? "error" : treesProv} />
                  </div>
                  {#if treesLoading}
                    <div class="skel-row"><span class="skel w-60"></span><span class="skel w-25"></span></div>
                  {:else if treesErr}
                    <div class="err-card mono" role="alert"><span>{treesErr}</span><button type="button" class="mini-btn" onclick={() => void loadExtraActivity()}>RETRY</button></div>
                  {:else if filteredTrees.length === 0}
                    <div class="empty-inline">
                      <p class="dim">No Merkle trees returned yet.</p>
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/trees")}>OPEN TREES ↗</button>
                    </div>
                  {:else}
                    <div class="row-list zebra-list">
                      {#each filteredTrees.slice(0, 12) as tr, i (i)}
                        <div class="row-line mono">
                          <span class="ir-main">{asStr(tr, ["tree", "name", "epoch_day", "id"]) || `Tree ${i + 1}`}</span>
                          <span class="ir-ts tnum">{asStr(tr, ["root", "day_root"]).slice(0, 12) || "-"}</span>
                          <span class="row-acts">
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go("/trees")}>OPEN ↗</button>
                          </span>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "ask"}
                <div class="split-col stagger-card" style="--stagger: 5;">
                  <div class="band-head">
                    <h3 class="sub-t mono">? ASK QUERIES</h3>
                    <ProvChip source={askLoading ? "sim" : askErr ? "error" : askProv} />
                  </div>
                  {#if askLoading}
                    <div class="skel-row"><span class="skel w-65"></span><span class="skel w-20"></span></div>
                  {:else if askErr}
                    <div class="err-card mono" role="alert"><span>{askErr}</span><button type="button" class="mini-btn" onclick={() => void loadExtraActivity()}>RETRY</button></div>
                  {:else if filteredAsk.length === 0}
                    <div class="empty-inline">
                      <p class="dim">No Ask queries recorded for this session yet.</p>
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/ask")}>OPEN ASK ↗</button>
                    </div>
                  {:else}
                    <div class="row-list zebra-list">
                      {#each filteredAsk.slice(0, 12) as ak, i (i)}
                        {@const qid = asStr(ak, ["query_id", "id"])}
                        <div class="row-line mono">
                          <span class="ir-main">{asStr(ak, ["question", "query", "prompt", "query_id"]) || "Query"}</span>
                          <span class="badge">{asStr(ak, ["verdict", "state"]) || "saved"}</span>
                          <span class="row-acts">
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go(qid ? `/ask/c/${encodeURIComponent(qid)}` : "/ask")}>OPEN ↗</button>
                          </span>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "orders"}
                <div class="split-col">
                  <div class="band-head">
                    <h3 class="sub-t mono">⬢ AGORA CONTRACTS</h3>
                    <ProvChip source={ordersLoading ? "sim" : ordersErr ? "error" : ordersProv} />
                  </div>
                  {#if ordersLoading}
                    <div class="skel-row"><span class="skel w-65"></span><span class="skel w-25"></span></div>
                  {:else if ordersErr}
                    <div class="err-card mono" role="alert"><span>{ordersErr}</span><button type="button" class="mini-btn" onclick={() => void loadActivity()}>RETRY</button></div>
                  {:else if filteredOrders.length === 0}
                    <div class="empty-inline">
                      <p class="dim">No Mandate contracts found yet.</p>
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/agora")}>OPEN AGORA ↗</button>
                    </div>
                  {:else}
                    <div class="row-list zebra-list">
                      {#each filteredOrders as o, i (i)}
                        <div class="row-line mono">
                          <span class="ir-main">{strField(o, ["title", "order_id", "id"]) || "Order"}</span>
                          <span class="badge">{strField(o, ["status", "state"]) || "active"}</span>
                          <span class="row-acts">
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go("/agora")}>VIEW ↗</button>
                          </span>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "votes"}
                <div class="split-col">
                  <div class="band-head">
                    <h3 class="sub-t mono">◈ CONCLAVE VOTES</h3>
                    <ProvChip source="sim" title="No per-user votes endpoint in api-contract.ts" />
                  </div>
                  <div class="empty-inline">
                    <p class="dim">Per-user conclave vote history has no gateway endpoint yet; review live deliberations directly.</p>
                    <div class="row-actions">
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/synod")}>OPEN SYNOD ↗</button>
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/verdict")}>OPEN VERDICT ↗</button>
                    </div>
                  </div>
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "disputes"}
                <div class="split-col">
                  <div class="band-head">
                    <h3 class="sub-t mono">⚖ DISPUTES</h3>
                    <ProvChip source={disputesLoading ? "sim" : disputesErr ? "error" : disputesProv} />
                  </div>
                  {#if disputesLoading}
                    <div class="skel-row"><span class="skel w-65"></span><span class="skel w-25"></span></div>
                  {:else if disputesErr}
                    <div class="err-card mono" role="alert"><span>{disputesErr}</span><button type="button" class="mini-btn" onclick={() => void loadActivity()}>RETRY</button></div>
                  {:else if filteredDisputes.length === 0}
                    <div class="empty-inline">
                      <p class="dim">No disputes recorded against your account.</p>
                      <button data-nav type="button" class="mini-btn mono" onclick={() => go("/verdict")}>OPEN VERDICT ↗</button>
                    </div>
                  {:else}
                    <div class="row-list zebra-list">
                      {#each filteredDisputes as dp, i (i)}
                        <div class="row-line mono">
                          <span class="ir-main">{strField(dp, ["title", "dispute_id", "id"]) || "Dispute"}</span>
                          <span class="badge is-amber">{strField(dp, ["status", "state"]) || "open"}</span>
                          <span class="row-acts">
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go("/verdict")}>OPEN ↗</button>
                          </span>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}
            </div>
          </section>
        {/if}

        <!-- 4 · REPUTATION + KUN FIGURE CARD -->
        {#if showAllSections || activeSection === "reputation"}
          <section id="prof-reputation" class="ws-sec op-sec" role="tabpanel" aria-labelledby="tab-reputation" style="--stagger: 0;">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">04</span>
                <div>
                  <h2 class="sec-title font-display">REPUTATION & STANDING</h2>
                  <span class="dim mono">Receipt counts, proofs, Merkle status, and live KUN claim-status card.</span>
                </div>
              </div>
              <ProvChip source={merkleLoading ? "sim" : merkleErr || proofSummaryErr ? "error" : merkleProv === "live" || proofSummaryProv === "live" ? "live" : "mock"} />
            </div>

            <div class="rep-strip mono stagger-card" style="--stagger: 1;">
              <div class="rep-col" title="Verified receipts from /v1/proof/summary">
                <span>VERIFIED RECEIPTS</span>
                <strong class="tnum" class:tone-ok={verifiedReceiptsNum !== null} class:is-dim={verifiedReceiptsNum === null}>
                  {verifiedReceiptsNum !== null ? dispReceipts : verifiedReceiptsCount}
                </strong>
              </div>
              <div class="rep-col" title="Proof count from /v1/proof/summary (not estimated)">
                <span>PROOFS COUNT</span>
                <strong class="tnum" class:tone-proof={proofsCountRaw !== null} class:is-dim={proofsCountRaw === null}>
                  {proofsCountRaw !== null ? dispProofs : "not reported"}
                </strong>
              </div>
              <div class="rep-col" title="Tree leaf count from /v1/merkle/status">
                <span>MERKLE TREE SIZE</span>
                <strong class="tnum">{strField(merkleInfo, ["tree_size", "size", "leaf_count", "leaves"]) || "not reported"}</strong>
              </div>
              <div class="rep-col" title="Anchor state from /v1/merkle/status">
                <span>LEDGER ANCHOR</span>
                <strong class="tone-intel">{strField(merkleInfo, ["anchor_status", "status", "anchored"]) || "not reported"}</strong>
              </div>
            </div>

            <!-- KUN Figure Card & Three-Term Binding Meter -->
            <div class="kun-card stagger-card" style="--stagger: 2;">
              <div class="band-head">
                <div>
                  <div class="kun-kicker-row mono">
                    <span class="sub-t">KUN CLAIM STATUS · figure {kunResolved.end_to_end_bits !== null ? kunResolved.end_to_end_bits.toFixed(1) : "-"}</span>
                    <span class="kun-flag is-warn">NOT_CERTIFIABLE</span>
                    {#if kunResolved.claim_withdrawn}
                      <span class="kun-flag is-alert">claim withdrawn</span>
                    {/if}
                  </div>
                  <div class="kun-meta mono">
                    <span>DIGEST <strong>{kunResolved.digest}</strong></span>
                    <span aria-hidden="true">·</span>
                    <span>CEILINGS <strong>{kunResolved.v4_measured_quantum_ceiling_bits ?? "-"} / {kunResolved.v4_digest_quantum_bits ?? "-"}</strong> bits</span>
                  </div>
                </div>
                <div class="row-actions">
                  <ProvChip
                    source={kunLoading ? "sim" : kunProv === "error" ? "error" : kunIsLive ? "live" : "mock"}
                    title={kunIsLive ? "Live GET /v1/kun/claim-status" : `Fallback snapshot from src/lib/kunNumbers.ts (${KUN_LAST_KNOWN.commit})`}
                  />
                  {#if !kunIsLive}
                    <span class="kun-fb mono">FALLBACK · {KUN_LAST_KNOWN.commit}</span>
                  {/if}
                  <button type="button" class="mini-btn mono" onclick={() => void loadKunStatus()}>RETRY</button>
                  <button data-nav type="button" class="mini-btn mono" onclick={() => go("/kun")}>OBSERVATORY ↗</button>
                </div>
              </div>

              {#if kunErr}
                <div class="err-card mono" role="alert">
                  <span>Live /v1/kun/claim-status unreachable ({kunErr}). Displaying clearly labelled offline fallback ({KUN_LAST_KNOWN.commit}).</span>
                </div>
              {/if}

              <div class="kun-derivation mono">
                <span>{KUN_DERIVATION}</span>
                <span class="kun-sep" aria-hidden="true">·</span>
                <span title="the largest query count any verifier accepts">QUERY_CAP = <strong>{QUERY_CAP}</strong> (the largest query count any verifier accepts)</span>
                <span class="kun-sep" aria-hidden="true">·</span>
                <span class="kun-lane">{KUN_LANE_SUMMARY}</span>
              </div>

              <div class="kun-headline mono">
                <div class="kun-big-wrap" title="Minimum of proximity, Fiat-Shamir, and commit terms from GET /v1/kun/claim-status">
                  <span class="kun-big-lbl">{kunIsLive ? "LIVE END-TO-END" : "HISTORICAL FALLBACK"}</span>
                  <strong class="kun-big tnum">{dispKunBits.toFixed(1)} <small>bits</small></strong>
                </div>
                <div class="kun-terms">
                  {#each kunThreeTerms.terms as term (term.key)}
                    {@const pct = term.value !== null ? Math.min(100, Math.max(8, (term.value / kunThreeTerms.maxBits) * 100)) : 0}
                    <div class="kt-row" class:is-binding={term.binding} title={term.tooltip}>
                      <div class="kt-head">
                        <span class="kt-name">{term.label}</span>
                        {#if term.binding}<span class="kt-bind">BINDING</span>{/if}
                        <strong class="kt-val tnum">{term.value !== null ? term.value.toFixed(3).replace(/\.?0+$/, (m) => (m === "" ? "" : term.value !== null && Number.isInteger(term.value) ? ".0" : m)) : "-"}</strong>
                      </div>
                      <div class="kt-track" aria-hidden="true">
                        <div class="kt-fill" style="transform: scaleX({pct / 100});"></div>
                      </div>
                    </div>
                  {/each}
                </div>
              </div>
            </div>

            <div class="band band-top stagger-card" style="--stagger: 3;">
              <div class="band-head">
                <h3 class="sub-t mono">CLEAN RECORD RATIO</h3>
                <span class="state-tag mono">{standingRatioPct !== null ? `${standingRatioPct}% CLEAN` : "AWAITING LIVE COUNTS"}</span>
              </div>
              <div class="ratio-track" aria-hidden="true">
                <div class="ratio-fill" style="transform: scaleX({(standingRatioPct ?? 0) / 100});"></div>
              </div>
              <span class="tiny-lbl mono">Computed strictly from verified receipts vs recorded disputes - no invented score.</span>
            </div>

            {#if merkleErr}
              <div class="err-card mono" role="alert"><span>Merkle status: {merkleErr}</span><button type="button" class="mini-btn" onclick={() => void loadReputation()}>RETRY</button></div>
            {/if}
            {#if proofSummaryErr}
              <div class="err-card mono" role="alert"><span>Proof summary: {proofSummaryErr}</span><button type="button" class="mini-btn" onclick={() => void loadReputation()}>RETRY</button></div>
            {/if}

            <div class="band band-top stagger-card" style="--stagger: 4;">
              <div class="band-head">
                <h3 class="sub-t mono">MERKLE ROOT & RFC 6962 CHECK</h3>
                <div class="row-actions">
                  <ProvChip source={rfcBusy ? "sim" : rfcProv} />
                  {#if currentRoot}
                    <CopyChip value={currentRoot} label="COPY ROOT" ariaLabel="Copy Merkle root" />
                  {/if}
                  <button
                    type="button"
                    class="mini-btn mono"
                    class:is-loading={rfcBusy}
                    aria-busy={rfcBusy}
                    disabled={rfcBusy}
                    onclick={() => void verifyLatestEpochProof()}
                  >{rfcBusy ? "CHECKING…" : "CHECK EPOCH PROOF"}</button>
                  <button type="button" class="mini-btn mono" onclick={() => (showAnchorJson = !showAnchorJson)}>
                    {showAnchorJson ? "HIDE JSON" : "SHOW JSON"}
                  </button>
                </div>
              </div>
              <code class="root-line mono">{currentRoot ? chunkHex(currentRoot) : "No live root returned."}</code>
              {#if rfcResult}
                <div class="mono" class:inline-ok={rfcResult.ok} class:inline-err={!rfcResult.ok} role="status">
                  {rfcResult.receiptId ? `[${rfcResult.receiptId.slice(0, 12)}] ` : ""}{rfcResult.msg}
                </div>
              {/if}
              {#if showAnchorJson}
                <div class="row-actions">
                  <CopyChip value={JSON.stringify({ merkleInfo, proofSummary }, null, 2)} label="COPY JSON" ariaLabel="Copy anchor JSON" />
                </div>
                <pre class="json-mini mono">{JSON.stringify({ merkleInfo, proofSummary }, null, 2)}</pre>
              {/if}
            </div>
          </section>
        {/if}

        <!-- 5 · PREFERENCES -->
        {#if showAllSections || activeSection === "preferences"}
          <section id="prof-preferences" class="ws-sec op-sec" aria-labelledby="tab-preferences" style="--stagger: 0;">
<div role="tabpanel" aria-labelledby="tab-preferences">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">05</span>
                <div>
                  <h2 class="sec-title font-display">PREFERENCES</h2>
                  <span class="dim mono">{prefSummary}</span>
                </div>
              </div>
              <ProvChip source="sim" title="Saved locally in this browser" />
            </div>

            <div class="prefs-col stagger-card" style="--stagger: 1;">
              <div class="pref-row">
                <div>
                  <div class="pref-name">Theme</div>
                  <div class="pref-sub mono">Deck appearance</div>
                </div>
                <ThemeToggle />
              </div>
              <div class="pref-row">
                <div>
                  <div class="pref-name">Density</div>
                  <div class="pref-sub mono">Spacing for lists and telemetry rows</div>
                </div>
                <div class="seg-group mono" role="group" aria-label="Interface density">
                  <button type="button" class="seg-btn" class:is-active={prefs.density === "comfortable"} onclick={() => { prefs.density = "comfortable"; savePrefs(); }}>COMFORTABLE</button>
                  <button type="button" class="seg-btn" class:is-active={prefs.density === "compact"} onclick={() => { prefs.density = "compact"; savePrefs(); }}>COMPACT</button>
                </div>
              </div>
              <div class="pref-row">
                <div>
                  <div class="pref-name">Reduced Motion</div>
                  <div class="pref-sub mono">Collapse animations, snap roll-ups, pre-draw sparkline</div>
                </div>
                <button type="button" class="switch" class:is-on={prefs.reducedMotion} role="switch" aria-checked={prefs.reducedMotion} aria-label="Toggle reduced motion" onclick={() => { prefs.reducedMotion = !prefs.reducedMotion; applyReducedMotionAttr(prefs.reducedMotion); savePrefs(); }}>
                  <span></span>
                </button>
              </div>
              <div class="pref-row">
                <div>
                  <div class="pref-name">Notifications</div>
                  <div class="pref-sub mono">In-browser alert badges</div>
                </div>
                <button type="button" class="switch" class:is-on={prefs.notifications} role="switch" aria-checked={prefs.notifications} aria-label="Toggle notifications" onclick={() => { prefs.notifications = !prefs.notifications; savePrefs(); }}>
                  <span></span>
                </button>
              </div>
              <div class="pref-row">
                <div>
                  <div class="pref-name">Voice Auto-Read</div>
                  <div class="pref-sub mono">Presenter reads replies aloud</div>
                </div>
                <button type="button" class="switch" class:is-on={prefs.voiceAutoRead} role="switch" aria-checked={prefs.voiceAutoRead} aria-label="Toggle voice auto-read" onclick={() => { prefs.voiceAutoRead = !prefs.voiceAutoRead; savePrefs(); }}>
                  <span></span>
                </button>
              </div>
              <div class="pref-row">
                <div>
                  <div class="pref-name">Language</div>
                  <div class="pref-sub mono">Interface locale</div>
                </div>
                <select class="field field-sm mono" bind:value={prefs.language} onchange={savePrefs} aria-label="Language">
                  <option value="en">English (en)</option>
                  <option value="ur">Urdu (ur - planned)</option>
                  <option value="ar">Arabic (ar - planned)</option>
                </select>
              </div>
              <div class="pref-row">
                <div>
                  <div class="pref-name">Speech Rate</div>
                  <div class="pref-sub mono">Voice readout speed</div>
                </div>
                <div class="seg-group mono">
                  {#each ["0.9", "1.0", "1.15", "1.3"] as rate (rate)}
                    <button type="button" class="seg-btn" class:is-active={prefs.voiceRate === rate} onclick={() => { prefs.voiceRate = rate; savePrefs(); }}>{rate}×</button>
                  {/each}
                </div>
              </div>
              <div class="pref-foot">
                <button type="button" class="pf-btn pf-btn-quiet mono" onclick={resetPrefs}>RESET DEFAULTS</button>
                {#if prefsMsg}<span class="inline-ok mono" role="status">{prefsMsg}</span>{/if}
              </div>
            </div>
          </div>
</section>
        {/if}

        <!-- Labs utility bar above untouched 7149bbcc Labs gallery -->
        {#if showAllSections || activeSection === "labs"}
          <div class="labs-meta-strip mono">
            <div class="lm-left">
              <span class="badge is-amber">BETA · SIM</span>
              <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/kun")}>KUN OBSERVATORY ↗</button>
            </div>
            <div class="lm-right">
              <label class="lm-toggle">
                <span>Simulation mode</span>
                <button type="button" class="switch switch-sm" class:is-on={prefs.simulationMode} role="switch" aria-checked={prefs.simulationMode} aria-label="Toggle simulation mode" onclick={() => { prefs.simulationMode = !prefs.simulationMode; savePrefs(); }}>
                  <span></span>
                </button>
              </label>
              <label class="lm-toggle">
                <span>RFC 6962 trace flag</span>
                <button type="button" class="switch switch-sm" class:is-on={Boolean(prefs.expFlags?.rfc6962Trace)} role="switch" aria-checked={Boolean(prefs.expFlags?.rfc6962Trace)} aria-label="Toggle RFC 6962 trace flag" onclick={() => { const cur = prefs.expFlags ?? { ...DEFAULT_PREFS.expFlags }; prefs.expFlags = { ...cur, rfc6962Trace: !cur.rfc6962Trace }; savePrefs(); }}>
                  <span></span>
                </button>
              </label>
              <label class="lm-toggle">
                <span>Dense telemetry flag</span>
                <button type="button" class="switch switch-sm" class:is-on={Boolean(prefs.expFlags?.denseTelemetry)} role="switch" aria-checked={Boolean(prefs.expFlags?.denseTelemetry)} aria-label="Toggle dense telemetry flag" onclick={() => { const cur = prefs.expFlags ?? { ...DEFAULT_PREFS.expFlags }; prefs.expFlags = { ...cur, denseTelemetry: !cur.denseTelemetry }; savePrefs(); }}>
                  <span></span>
                </button>
              </label>
            </div>
          </div>
        {/if}

        <!-- 6 · LABS / OPERATOR CONSOLE -->
        {#if showAllSections || activeSection === "labs"}
          <section id="prof-labs" class="ws-sec labs-sec" aria-label="Labs and Operator console">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">06</span>
                <div>
                  <h2 class="sec-title font-display">LABS · <span class="spectral-text">OPERATOR CONSOLE</span></h2>
                  <span class="dim mono">Secondary modules kept reachable by deep link.</span>
                </div>
              </div>
              <div class="filter-row">
                <span class="engine-chip mono" class:is-live={bzEngineProv === "live"}>Engine: {bzEngineStatus}</span>
                <ProvChip source={bzEngineProv} title="Notary engine health via /v1/bazar/meta/engine" />
              </div>
            </div>

            <div class="labs-deck mono">
              <div class="labs-toolbar">
                <div class="search-wrap">
                  <span class="search-glyph" aria-hidden="true">⌕</span>
                  <input
                    bind:this={labSearchEl}
                    type="search"
                    class="field lab-search mono"
                    bind:value={labQuery}
                    placeholder="Filter modules or routes…"
                    aria-label="Search Labs modules"
                  />
                  <kbd class="search-kbd">/</kbd>
                </div>

                <div class="labs-toolbar-right">
                  <div class="seg-group" role="group" aria-label="Filter by status">
                    <button type="button" class="seg-btn" class:is-active={labStatusFilter === "all"} aria-pressed={labStatusFilter === "all"} onclick={() => (labStatusFilter = "all")}>ALL <span>{LAB_ITEMS.length}</span></button>
                    <button type="button" class="seg-btn" class:is-active={labStatusFilter === "live"} aria-pressed={labStatusFilter === "live"} onclick={() => (labStatusFilter = "live")}>LIVE <span>{liveLabsCount}</span></button>
                    <button type="button" class="seg-btn" class:is-active={labStatusFilter === "sim"} aria-pressed={labStatusFilter === "sim"} onclick={() => (labStatusFilter = "sim")}>SIM <span>{simLabsCount}</span></button>
                  </div>

                  <div class="seg-group" role="group" aria-label="Layout mode">
                    <button type="button" class="seg-btn view-btn" class:is-active={labView === "grid"} aria-label="Grid view" aria-pressed={labView === "grid"} title="Showcase grid" onclick={() => (labView = "grid")}>⊞</button>
                    <button type="button" class="seg-btn view-btn" class:is-active={labView === "list"} aria-label="List view" aria-pressed={labView === "list"} title="Compact list" onclick={() => (labView = "list")}>☰</button>
                  </div>
                </div>
              </div>

              <div class="lab-tabs" role="group" aria-label="Filter by category">
                <button type="button" class="lab-tab" class:is-active={labGroup === "all"} aria-pressed={labGroup === "all"} onclick={() => (labGroup = "all")}>
                  ALL <sup>{LAB_ITEMS.length}</sup>
                </button>
                {#each LAB_GROUPS as g (g)}
                  <button type="button" class="lab-tab" class:is-active={labGroup === g} aria-pressed={labGroup === g} onclick={() => (labGroup = g)}>
                    {LAB_GROUP_SHORT[g]} <sup>{LAB_ITEMS.filter((i) => i.group === g).length}</sup>
                  </button>
                {/each}
              </div>
            </div>

            {#if filteredLabs.length === 0}
              <div class="box empty-labs mono">
                <span class="dim">No Labs modules match your current filter.</span>
                <button type="button" class="mini-btn mono" onclick={resetLabFilters}>RESET FILTERS</button>
              </div>
            {:else if showGroupHeaders}
              <div class="labs-clusters">
                {#each groupedLabs as bucket (bucket.group)}
                  <div class="lab-cluster">
                    <div class="cluster-head mono">
                      <span class="cluster-title">{bucket.group.toUpperCase()}</span>
                      <span class="cluster-line" aria-hidden="true"></span>
                      <span class="cluster-count">{bucket.items.length}</span>
                    </div>
                    <div class="labs-wrap">
                      {#each bucket.items as item (item.id)}
                        {@const st = labStatus(item)}
                        <button
                          data-nav
                          type="button"
                          class="lab-card"
                          style="--la: {item.accent};"
                          onpointermove={trackLabCard}
                          onpointerleave={resetLabCard}
                          onclick={() => go(item.path)}
                        >
                          <span class="lc-sheen" aria-hidden="true"></span>
                          <span class="lc-beam" aria-hidden="true"></span>
                          <span class="lc-corner c-tl" aria-hidden="true"></span>
                          <span class="lc-corner c-br" aria-hidden="true"></span>

                          <div class="lc-top">
                            <div class="lc-orb" aria-hidden="true">
                              <span class="lc-ring"></span>
                              <span class="lc-glyph">{item.icon}</span>
                            </div>
                            <span class="lc-badge mono" class:is-live={st.source === "live"}>
                              <i class="lc-dot breathe" aria-hidden="true"></i>
                              {st.badge}
                            </span>
                          </div>

                          <div class="lc-body">
                            <span class="lc-name font-display">{item.name}</span>
                            <p class="lc-desc">{item.desc}</p>
                          </div>

                          <div class="lc-foot mono">
                            <span class="lc-route">#{item.path}</span>
                            <span class="lc-launch">OPEN <i aria-hidden="true">→</i></span>
                          </div>
                        </button>
                      {/each}
                    </div>
                  </div>
                {/each}
              </div>
            {:else}
              <div class="labs-wrap" class:is-list={labView === "list"}>
                {#each filteredLabs as item (item.id)}
                  {@const st = labStatus(item)}
                  <button
                    data-nav
                    type="button"
                    class="lab-card"
                    style="--la: {item.accent};"
                    onpointermove={trackLabCard}
                    onpointerleave={resetLabCard}
                    onclick={() => go(item.path)}
                  >
                    <span class="lc-sheen" aria-hidden="true"></span>
                    <span class="lc-beam" aria-hidden="true"></span>
                    {#if labView !== "list"}
                      <span class="lc-corner c-tl" aria-hidden="true"></span>
                      <span class="lc-corner c-br" aria-hidden="true"></span>
                    {/if}

                    <div class="lc-top">
                      <div class="lc-orb" aria-hidden="true">
                        <span class="lc-ring"></span>
                        <span class="lc-glyph">{item.icon}</span>
                      </div>
                      {#if labView !== "list"}
                        <span class="lc-badge mono" class:is-live={st.source === "live"}>
                          <i class="lc-dot breathe" aria-hidden="true"></i>
                          {st.badge}
                        </span>
                      {/if}
                    </div>

                    <div class="lc-body">
                      <span class="lc-name font-display">{item.name}</span>
                      <p class="lc-desc">{item.desc}</p>
                    </div>

                    <div class="lc-foot mono">
                      {#if labView === "list"}
                        <span class="lc-badge mono" class:is-live={st.source === "live"}>
                          <i class="lc-dot breathe" aria-hidden="true"></i>
                          {st.badge}
                        </span>
                      {/if}
                      <span class="lc-route">#{item.path}</span>
                      <span class="lc-launch">OPEN <i aria-hidden="true">→</i></span>
                    </div>
                  </button>
                {/each}
              </div>
            {/if}
          </section>
        {/if}
    </div>

    <footer class="pf-foot mono">
      <span>USPTO #63/915,788 · HARMOS PROFILE CONSOLE</span>
      <span>1–6 JUMP · R REFRESH · / SEARCH LABS · A EXPAND ALL</span>
    </footer>
  </div>

  <ConfirmDialog
    open={confirmRevokeOthersOpen}
    title={`Revoke ${otherSessionCount} other session${otherSessionCount === 1 ? "" : "s"}?`}
    description={`This signs out ${otherSessionCount} other active session${otherSessionCount === 1 ? "" : "s"} via POST /v1/auth/sessions/revoke-others. Your current session stays open.`}
    confirmLabel={`Revoke ${otherSessionCount}`}
    tone="danger"
    busy={revokeOthersBusy}
    onCancel={() => (confirmRevokeOthersOpen = false)}
    onConfirm={executeRevokeOthers}
  />

  <ConfirmDialog
    open={confirmRevokeKey !== null}
    title={`Revoke API key "${confirmRevokeKey?.label ?? ""}"?`}
    description="Requests using this key will fail right away. This action cannot be undone."
    confirmLabel="Revoke key"
    tone="danger"
    busy={revokeKeyBusy}
    onCancel={() => (confirmRevokeKey = null)}
    onConfirm={executeRevokeKey}
  />

  {#if copyToast}
    <div
      class="float-toast mono"
      class:is-leaving={toastLeaving}
      role="status"
      aria-live="polite"
      style={toastDragX > 0 ? `transform: translateX(${toastDragX}px);` : ""}
      onpointerdown={onToastPointerDown}
      onpointermove={onToastPointerMove}
      onpointerup={onToastPointerUp}
      onpointercancel={onToastPointerUp}
    >
      <span>{copyToast}</span>
      <button type="button" class="toast-x" aria-label="Dismiss notification" onclick={dismissToast}>×</button>
    </div>
  {/if}
</main>

<style>
  .pf-shell {
    position: relative;
    min-height: 100vh;
    width: 100%;
    --pf-pad: clamp(18px, 2.6vh, 30px);
    --pf-row-py: 11px;
    --pf-gap: 36px;
    padding: var(--pf-pad) clamp(16px, 4vw, 48px) 108px;
    color: rgb(232, 236, 241);
    background:
      radial-gradient(circle at 50% 20%, transparent 290px, rgba(103, 232, 249, 0.04) 291px, transparent 292px),
      radial-gradient(circle at 50% 20%, transparent 450px, rgba(168, 85, 247, 0.03) 451px, transparent 452px),
      rgb(6, 10, 18);
    z-index: 0;
  }
  .pf-shell.is-compact { --pf-row-py: 6px; --pf-gap: 24px; }
  .pf-shell::before {
    content: "";
    position: fixed;
    inset: -20%;
    z-index: -2;
    pointer-events: none;
    filter: blur(95px);
    background:
      radial-gradient(38% 30% at 16% 18%, rgba(0, 229, 255, 0.12), transparent 70%),
      radial-gradient(34% 28% at 86% 22%, rgba(168, 85, 247, 0.1), transparent 70%),
      radial-gradient(40% 32% at 50% 96%, rgba(34, 197, 94, 0.07), transparent 70%);
  }
  .tnum { font-variant-numeric: tabular-nums; }

  .pf-frame { position: relative; max-width: 1200px; margin: 0 auto; display: flex; flex-direction: column; min-width: 0; }

  /* Open Editorial Hero Header */
  .pf-hero {
    --mx: 18%;
    --my: 40%;
    position: relative;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 20px;
    padding: 8px 4px 24px;
    background: radial-gradient(420px circle at var(--mx) var(--my), rgba(0, 229, 255, 0.065), transparent 70%);
    min-width: 0;
  }
  .hero-id-block { display: flex; align-items: center; gap: 20px; flex: 1 1 320px; min-width: 0; }
  .avatar-ring-wrap { position: relative; width: 82px; height: 82px; flex-shrink: 0; display: grid; place-items: center; }
  .avatar-ring { width: 100%; height: 100%; overflow: visible; }
  .ar-ticks { fill: none; stroke: rgba(103, 232, 249, 0.24); stroke-width: 1; stroke-dasharray: 1.5 6.8; }
  .ar-bg { fill: none; stroke: rgba(122, 160, 210, 0.16); stroke-width: 4.5; }
  .ar-val {
    fill: none;
    stroke: var(--ok);
    stroke-width: 4.5;
    stroke-linecap: round;
    transition: stroke-dashoffset 260ms cubic-bezier(0.2, 0.8, 0.2, 1);
    filter: drop-shadow(0 0 8px rgba(34, 197, 94, 0.42));
  }
  .avatar-core {
    position: absolute;
    width: 56px;
    height: 56px;
    border-radius: 14px;
    overflow: hidden;
    display: grid;
    place-items: center;
    padding: 8px;
    background: rgba(6, 10, 18, 0.92);
    border: 1px solid rgba(103, 232, 249, 0.36);
  }
  .identicon-svg { width: 100%; height: 100%; display: block; }
  .avatar-dot { position: absolute; right: 7px; bottom: 7px; width: 11px; height: 11px; border-radius: 50%; background: var(--amber); border: 2px solid rgba(8, 12, 22, 0.96); }
  .avatar-dot.is-online { background: var(--ok); }

  .hero-meta { min-width: 0; display: flex; flex-direction: column; gap: 6px; }
  .eyebrow-row { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; font-size: 9px; letter-spacing: 0.16em; color: var(--ink-dim); }
  .presence-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--amber); flex-shrink: 0; }
  .presence-dot.is-online { background: var(--ok); box-shadow: 0 0 8px rgba(34, 197, 94, 0.6); }
  .verified-chip { font-size: 8px; letter-spacing: 0.14em; padding: 1px 6px; border-radius: 999px; border: 1px solid rgba(34, 197, 94, 0.55); color: var(--ok); background: rgba(34, 197, 94, 0.1); }
  .meta-sep { opacity: 0.35; }
  .grade-txt { font-size: 9px; letter-spacing: 0.14em; font-weight: 600; }
  .mb-dim { color: var(--ink-faint); }
  .pf-title { margin: 0; font-size: clamp(22px, 3vw, 32px); letter-spacing: 0.05em; line-height: 1.1; overflow-wrap: anywhere; }
  .hero-subline { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 10px; }
  .pill-muted { font-size: 9.5px; color: var(--ink-faint); font-style: italic; }

  .real-badges { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 2px; }
  .m-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 8.5px; letter-spacing: 0.12em; color: var(--ink-faint); }
  .m-chip.is-on { color: var(--ink-hi, var(--ink)); }
  .mc-dot { width: 5px; height: 5px; border-radius: 50%; background: rgba(122, 160, 210, 0.3); display: inline-block; }
  .m-chip.is-on .mc-dot { background: var(--ok); box-shadow: 0 0 6px rgba(34, 197, 94, 0.5); }
  .hero-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }

  /* Sticky Top Underline Tabs with compositor translateX slider */
  .top-tabs-bar {
    position: sticky;
    top: 0;
    z-index: 25;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 0 2px;
    border-top: 1px solid rgba(122, 160, 210, 0.12);
    border-bottom: 1px solid rgba(122, 160, 210, 0.16);
    background: rgba(7, 10, 18, 0.86);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    min-width: 0;
  }
  .top-tabs { position: relative; display: flex; align-items: center; gap: 22px; overflow-x: auto; scrollbar-width: none; min-width: 0; flex: 1 1 auto; }
  .top-tabs::-webkit-scrollbar { display: none; }
  .top-tab {
    position: relative;
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font: inherit;
    font-size: 10px;
    letter-spacing: 0.15em;
    padding: 13px 2px;
    border: none;
    background: transparent;
    color: var(--ink-faint);
    cursor: pointer;
    white-space: nowrap;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .top-tab sup { font-size: 7.5px; opacity: 0.7; font-variant-numeric: tabular-nums; margin-left: -2px; }
  .top-tab:hover { color: var(--ink); opacity: 0.96; }
  .top-tab:active { transform: translateY(1px); opacity: 0.82; }
  .top-tab.is-active { color: var(--ink-hi, var(--ink)); }
  .tt-icon { font-size: 11px; color: var(--acc-soft, var(--intel)); opacity: 0.72; }
  .top-tab.is-active .tt-icon { opacity: 1; }
  .tab-slider {
    position: absolute;
    left: 0;
    bottom: 0;
    width: 1px;
    height: 2px;
    background: var(--acc);
    transform-origin: left center;
    pointer-events: none;
    transition: transform 240ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }

  .all-toggle {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8.5px;
    letter-spacing: 0.13em;
    padding: 5px 10px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: transparent;
    color: var(--ink-faint);
    cursor: pointer;
    white-space: nowrap;
    transition: opacity 160ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 160ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .all-toggle:hover, .all-toggle.is-active { color: var(--ink-hi, var(--ink)); border-color: var(--acc); background: rgba(0, 229, 255, 0.1); }
  .all-toggle:active { transform: scale(0.96); }
  .ri-kbd { font-family: inherit; font-size: 7.5px; padding: 1px 4px; border-radius: 3px; border: 1px solid var(--line-strong, var(--line)); color: var(--ink-dim); }

  /* Open Hairline Telemetry Ribbon */
  .ribbon { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); border-bottom: 1px solid rgba(122, 160, 210, 0.12); margin-bottom: 24px; min-width: 0; }
  .rib-item {
    position: relative;
    text-align: left;
    padding: 14px 16px;
    border: none;
    border-left: 1px solid rgba(122, 160, 210, 0.1);
    background: transparent;
    color: var(--ink);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
    transition: opacity 160ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 160ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .rib-item:first-child { border-left: none; padding-left: 4px; }
  .rib-item::after {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    bottom: -1px;
    height: 1.5px;
    background: var(--rc);
    transform: scaleX(0);
    transform-origin: left center;
    transition: transform 220ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .rib-item:hover { opacity: 0.94; background: rgba(122, 160, 210, 0.04); }
  .rib-item:hover::after { transform: scaleX(1); }
  .rib-item:active { transform: translateY(1px); }
  .rib-k { font-size: 8.5px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .rib-v { font-size: 20px; color: var(--ink-hi, var(--ink)); line-height: 1.2; overflow-wrap: anywhere; }
  .rib-sub { font-size: 9px; color: var(--ink-dim); }

  /* Workspace & 40ms Staggered Card Entry */
  .pf-workspace { display: flex; flex-direction: column; gap: var(--pf-gap); min-width: 0; max-width: 100%; }
  .ws-sec { display: flex; flex-direction: column; gap: 20px; min-width: 0; max-width: 100%; }
  .op-sec { padding-bottom: 10px; }
  .stagger-card {
    animation: pf-card-enter 240ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
    animation-delay: calc(var(--stagger, 0) * 40ms);
  }
  .sec-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 12px; border-bottom: 1px solid rgba(122, 160, 210, 0.14); }
  .sec-title-wrap { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .sec-idx { font-size: 9.5px; padding: 3px 7px; border-radius: 4px; border: 1px solid rgba(103, 232, 249, 0.32); color: var(--acc-soft, var(--intel)); background: rgba(0, 229, 255, 0.06); flex-shrink: 0; }
  .sec-title { margin: 0; font-size: 17px; letter-spacing: 0.12em; }
  .sub-t { margin: 0; font-size: 9.5px; letter-spacing: 0.18em; color: var(--ink-dim); }
  .tiny-lbl { font-size: 9.5px; color: var(--ink-faint); line-height: 1.45; }
  .clickable { cursor: pointer; }

  .split-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px 36px; align-items: start; }
  .split-col { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .split-sep { border-left: 1px solid rgba(122, 160, 210, 0.12); padding-left: 36px; }
  .band { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .band-top { padding-top: 20px; border-top: 1px solid rgba(122, 160, 210, 0.12); }
  .band-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
  .three-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; }

  .box { padding: 18px 20px; border-radius: 10px; border: 1px solid rgba(122, 160, 210, 0.16); background: rgba(10, 15, 26, 0.56); display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .dim { margin: 0; font-size: 11px; color: var(--ink-dim); line-height: 1.5; }
  .is-dim { color: var(--ink-faint); font-style: italic; }

  /* Shaped Skeletons */
  .skel-ledger { display: flex; flex-direction: column; gap: 8px; }
  .skel-row { display: flex; gap: 12px; align-items: center; padding: 6px 0; border-bottom: 1px solid rgba(122, 160, 210, 0.08); }
  .skel { height: 11px; border-radius: 5px; background: linear-gradient(90deg, rgba(122, 160, 210, 0.08), rgba(122, 160, 210, 0.2), rgba(122, 160, 210, 0.08)); display: inline-block; }
  .w-20 { width: 20%; } .w-25 { width: 25%; } .w-30 { width: 30%; } .w-55 { width: 55%; } .w-60 { width: 60%; } .w-65 { width: 65%; }

  /* Empty & Error Cards */
  .empty-inline { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 0; }
  .err-card { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 9px 12px; border-left: 2px solid var(--alert); background: rgba(255, 77, 94, 0.08); color: var(--alert); font-size: 10.5px; }

  /* Open Hairline Key-Value Ledger */
  .kv-ledger { margin: 0; display: grid; grid-template-columns: 126px minmax(0, 1fr); font-size: 11.5px; }
  .kv-ledger dt, .kv-ledger dd { margin: 0; padding: calc(var(--pf-row-py) - 2px) 0; border-bottom: 1px solid rgba(122, 160, 210, 0.09); min-width: 0; word-break: break-word; }
  .kv-ledger dt { font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); padding-top: calc(var(--pf-row-py)); }
  .kv-ledger dd { color: var(--ink-hi, var(--ink)); display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }

  .state-tag { font-size: 8.5px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .state-tag.is-ok { color: var(--ok); }
  .inline-badge { font-size: 7.5px; letter-spacing: 0.12em; padding: 1px 6px; border-radius: 999px; border: 1px solid rgba(122, 160, 210, 0.3); color: var(--ink-dim); margin-left: 6px; }
  .inline-badge.is-ok { border-color: rgba(34, 197, 94, 0.55); color: var(--ok); background: rgba(34, 197, 94, 0.1); }
  .inline-badge.is-alert { border-color: rgba(255, 77, 94, 0.55); color: var(--alert); background: rgba(255, 77, 94, 0.12); }

  .meter-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
  .m-seg { height: 4px; border-radius: 999px; background: rgba(122, 160, 210, 0.16); transition: opacity 180ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .m-seg.is-on { background: var(--mc); }

  /* Zebra Lists, Sticky Headers & Hover/Focus-Within Row Actions */
  .sticky-table-wrap { max-height: 300px; overflow-y: auto; border-top: 1px solid rgba(122, 160, 210, 0.12); min-width: 0; }
  .tbl-head {
    position: sticky;
    top: 0;
    z-index: 2;
    display: grid;
    grid-template-columns: minmax(140px, 1.5fr) minmax(90px, 1fr) 90px auto;
    gap: 10px;
    align-items: center;
    padding: 7px 8px;
    font-size: 8.5px;
    letter-spacing: 0.16em;
    color: var(--ink-faint);
    background: rgba(8, 12, 22, 0.96);
    border-bottom: 1px solid rgba(122, 160, 210, 0.16);
  }
  .tbl-head-5 { grid-template-columns: minmax(120px, 1.4fr) minmax(110px, 1fr) 74px 86px auto; }
  .tbl-head-2 { grid-template-columns: 1fr auto; }
  .tbl-row {
    display: grid;
    grid-template-columns: minmax(140px, 1.5fr) minmax(90px, 1fr) 90px auto;
    gap: 10px;
    align-items: center;
    padding: var(--pf-row-py) 8px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.08);
    font-size: 11px;
    min-width: 0;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .tbl-row-5 { grid-template-columns: minmax(120px, 1.4fr) minmax(110px, 1fr) 74px 86px auto; }

  .row-list { display: flex; flex-direction: column; min-width: 0; }
  .zebra-list > :nth-child(even) { background: rgba(122, 160, 210, 0.032); }
  .zebra-list > *:hover { background: rgba(0, 229, 255, 0.055); }
  .row-line {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    padding: var(--pf-row-py) 8px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.08);
    font-size: 11px;
    min-width: 0;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .row-line.is-done .p-dot { color: var(--ok); }
  .p-dot { color: var(--amber); font-weight: 700; width: 16px; text-align: center; flex-shrink: 0; }
  .p-lbl { flex: 1; min-width: 120px; }
  .done-tag { font-size: 8.5px; letter-spacing: 0.14em; color: var(--ok); }
  .passkey-wrap { padding-top: 8px; }

  /* Row actions revealed on hover (opacity only) AND keyboard focus-within */
  .row-acts { display: inline-flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-left: auto; opacity: 0.28; transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .row-line:hover .row-acts,
  .tbl-row:hover .row-acts,
  .row-line:focus-within .row-acts,
  .tbl-row:focus-within .row-acts { opacity: 1; }

  /* Virtualized Audit Log */
  .virt-scroll { overflow-y: auto; border: 1px solid rgba(122, 160, 210, 0.12); border-radius: 8px; position: relative; }
  .virt-row {
    position: absolute;
    left: 0;
    right: 0;
    top: 0;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 0 10px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.08);
    font-size: 10.5px;
    transition: opacity 140ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .virt-row.is-zebra { background: rgba(122, 160, 210, 0.032); }
  .virt-row:hover { background: rgba(0, 229, 255, 0.055); }

  /* KUN Figure Card & High-Contrast Three-Term Meter */
  .kun-card {
    padding: 18px 20px;
    border-radius: 12px;
    border: 1px solid rgba(103, 232, 249, 0.26);
    background: linear-gradient(180deg, rgba(10, 18, 30, 0.94), rgba(6, 10, 18, 0.98)), rgb(6, 10, 18);
    display: flex;
    flex-direction: column;
    gap: 14px;
    min-width: 0;
  }
  .kun-kicker-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .kun-flag { font-size: 8px; letter-spacing: 0.12em; padding: 2px 7px; border-radius: 999px; font-weight: 700; }
  .kun-flag.is-warn { color: var(--amber); border: 1px solid rgba(255, 176, 0, 0.55); background: rgba(255, 176, 0, 0.12); }
  .kun-flag.is-alert { color: var(--ink-hi, var(--ink)); border: 1px solid var(--alert); background: rgba(255, 77, 94, 0.24); }
  .kun-fb { font-size: 8px; letter-spacing: 0.12em; padding: 2px 7px; border-radius: 999px; border: 1px dashed rgba(255, 176, 0, 0.6); color: var(--amber); }
  .kun-meta { display: flex; flex-wrap: wrap; gap: 6px; font-size: 9.5px; color: var(--ink-dim); margin-top: 4px; }
  .kun-meta strong { color: var(--ink-hi, var(--ink)); }
  .kun-derivation { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; padding: 8px 10px; border-radius: 7px; border: 1px solid rgba(103, 232, 249, 0.16); background: rgba(6, 12, 22, 0.6); font-size: 9.5px; color: var(--ink-dim); }
  .kun-derivation strong { color: var(--ink-hi, var(--ink)); }
  .kun-sep { opacity: 0.4; }
  .kun-lane { color: var(--acc-soft, var(--intel)); }
  .kun-headline { display: grid; grid-template-columns: minmax(170px, 0.8fr) minmax(0, 1.6fr); gap: 20px; align-items: center; }
  .kun-big-wrap { display: flex; flex-direction: column; gap: 4px; }
  .kun-big-lbl { font-size: 8px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .kun-big { font-size: 32px; line-height: 1; color: var(--ink-hi, var(--ink)); }
  .kun-big small { font-size: 12px; color: var(--ink-dim); font-weight: 400; }
  .kun-terms { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .kt-row { display: flex; flex-direction: column; gap: 4px; }
  .kt-head { display: flex; align-items: center; gap: 8px; font-size: 9.5px; }
  .kt-name { letter-spacing: 0.14em; color: var(--ink-dim); }
  .kt-bind { font-size: 7.5px; font-weight: 700; letter-spacing: 0.14em; padding: 1px 6px; border-radius: 999px; background: rgba(255, 176, 0, 0.22); color: var(--amber); border: 1px solid rgba(255, 176, 0, 0.65); }
  .kt-val { margin-left: auto; color: var(--ink-hi, var(--ink)); }
  .kt-row.is-binding .kt-name, .kt-row.is-binding .kt-val { color: var(--amber); }
  .kt-track { height: 6px; border-radius: 999px; background: rgba(122, 160, 210, 0.14); overflow: hidden; }
  .kt-fill { height: 100%; width: 100%; transform-origin: left center; border-radius: 999px; background: var(--proof, var(--acc)); transition: transform 240ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .kt-row.is-binding .kt-fill { background: var(--amber); }

  /* Labs Utility Strip above untouched 7149bbcc gallery */
  .labs-meta-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px 18px;
    padding: 12px 14px;
    border-radius: 10px;
    border: 1px solid rgba(122, 160, 210, 0.18);
    background: rgba(8, 13, 24, 0.68);
  }
  .lm-left, .lm-right { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
  .lm-toggle { display: inline-flex; align-items: center; gap: 8px; font-size: 9.5px; letter-spacing: 0.08em; color: var(--ink-dim); cursor: pointer; }

  /* Activity Sub-tabs */
  .sub-tabs { display: flex; flex-wrap: wrap; gap: 6px 18px; border-bottom: 1px solid rgba(122, 160, 210, 0.1); }
  .sub-tab {
    position: relative;
    font: inherit;
    font-size: 9.5px;
    letter-spacing: 0.14em;
    padding: 8px 2px 10px;
    border: none;
    background: transparent;
    color: var(--ink-faint);
    cursor: pointer;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .sub-tab sup { font-size: 7.5px; opacity: 0.68; margin-left: 2px; font-variant-numeric: tabular-nums; }
  .sub-tab:hover { color: var(--ink); }
  .sub-tab:active { transform: translateY(1px); }
  .sub-tab.is-active { color: var(--ink-hi, var(--ink)); border-bottom: 2px solid var(--acc); margin-bottom: -1px; }

  /* 6-State Controls */
  .pf-btn {
    font-size: 9px;
    letter-spacing: 0.14em;
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.25);
    background: rgba(122, 160, 210, 0.06);
    color: var(--ink-hi, var(--ink));
    cursor: pointer;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .pf-btn:hover:not(:disabled) { border-color: var(--acc); transform: translateY(-1px); opacity: 0.94; }
  .pf-btn:active:not(:disabled) { transform: scale(0.97); opacity: 0.82; }
  .pf-btn-accent { border-color: var(--acc); background: rgba(0, 229, 255, 0.14); }
  .pf-btn-danger { border-color: rgba(255, 77, 94, 0.5); color: var(--alert); background: rgba(255, 77, 94, 0.08); }
  .pf-btn-danger.is-armed { background: rgba(255, 77, 94, 0.26); border-color: var(--alert); color: var(--ink-hi, var(--ink)); }
  .pf-btn-quiet { background: transparent; color: var(--ink-dim); border-color: rgba(122, 160, 210, 0.2); }
  .pf-btn:disabled { opacity: 0.42; cursor: not-allowed; }
  .pf-btn.is-loading { opacity: 0.72; cursor: wait; }

  .mini-btn {
    font-size: 8.5px;
    letter-spacing: 0.12em;
    padding: 4px 9px;
    border-radius: 999px;
    border: 1px solid rgba(103, 232, 249, 0.36);
    background: transparent;
    color: var(--acc-soft, var(--intel));
    cursor: pointer;
    flex-shrink: 0;
    transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1), transform 150ms cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .mini-btn:hover:not(:disabled) { background: rgba(0, 229, 255, 0.12); border-color: var(--acc); }
  .mini-btn:active:not(:disabled) { transform: scale(0.96); opacity: 0.8; }
  .mini-btn.is-danger { border-color: rgba(255, 77, 94, 0.48); color: var(--alert); }
  .mini-btn:disabled { opacity: 0.42; cursor: not-allowed; }
  .mini-btn.is-loading { opacity: 0.72; cursor: wait; }

  .field { width: 100%; padding: 9px 11px; border-radius: 7px; border: 1px solid rgba(122, 160, 210, 0.22); background: rgba(4, 8, 15, 0.72); color: var(--ink-hi, var(--ink)); font-size: 11.5px; transition: opacity 150ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .field:focus { border-color: var(--acc); }
  .field-sm { width: auto; min-width: 140px; max-width: 100%; padding: 6px 10px; font-size: 10.5px; }
  .field-code { letter-spacing: 0.28em; text-align: center; font-size: 14px; }
  .form-stack { display: flex; flex-direction: column; gap: 10px; }
  .row-inline { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .row-inline .field { flex: 1; min-width: 150px; }
  .row-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .check-row { display: inline-flex; gap: 7px; align-items: center; font-size: 10.5px; color: var(--ink-dim); cursor: pointer; }
  .filter-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; min-width: 0; max-width: 100%; }

  .pw-input-wrap { position: relative; display: flex; align-items: center; }
  .pw-input-wrap .field { padding-right: 54px; }
  .pw-eye { position: absolute; right: 6px; font-size: 8px; letter-spacing: 0.12em; padding: 3px 6px; border-radius: 4px; border: 1px solid rgba(122, 160, 210, 0.2); background: rgba(122, 160, 210, 0.08); color: var(--ink-dim); cursor: pointer; transition: opacity 150ms ease; }
  .pw-eye:active { opacity: 0.7; }
  .pw-strength-wrap { display: grid; grid-template-columns: 1fr auto; gap: 10px; align-items: center; }
  .pw-label { font-size: 9.5px; letter-spacing: 0.1em; }
  .pw-rules { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 3px 8px; font-size: 9.5px; color: var(--ink-faint); }
  .pw-rules .is-ok { color: var(--ok); }

  .mfa-steps { display: flex; gap: 8px; font-size: 8.5px; letter-spacing: 0.12em; }
  .mfa-steps span { flex: 1; text-align: center; padding: 5px 6px; border-bottom: 2px solid rgba(122, 160, 210, 0.16); color: var(--ink-faint); }
  .mfa-steps .is-step-on { border-bottom-color: var(--acc); color: var(--acc-soft, var(--intel)); }
  .copy-row { display: flex; gap: 8px; align-items: center; }
  .copy-row .secret-box { flex: 1; }

  .seg-group { display: inline-flex; flex-wrap: wrap; max-width: 100%; border: 1px solid rgba(122, 160, 210, 0.22); border-radius: 7px; overflow: hidden; flex-shrink: 1; }
  .seg-btn { font: inherit; font-size: 8.5px; letter-spacing: 0.11em; padding: 5px 10px; border: none; background: transparent; color: var(--ink-dim); cursor: pointer; transition: opacity 150ms ease, transform 150ms ease; }
  .seg-btn + .seg-btn { border-left: 1px solid rgba(122, 160, 210, 0.16); }
  .seg-btn:hover { color: var(--ink-hi, var(--ink)); }
  .seg-btn:active { transform: scale(0.97); }
  .seg-btn.is-active { background: rgba(0, 229, 255, 0.16); color: var(--ink-hi, var(--ink)); }

  .ir-pill { font-size: 9px; padding: 2px 7px; border-radius: 999px; background: rgba(122, 160, 210, 0.08); color: var(--ink-dim); }
  .ir-main { display: inline-flex; align-items: center; gap: 6px; font-weight: 600; color: var(--ink-hi, var(--ink)); min-width: 0; overflow-wrap: anywhere; }
  .ir-ts { color: var(--ink-faint); font-size: 9.5px; }
  .event-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--intel); flex-shrink: 0; }
  .scope-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .pop-drawer .pop-body { display: flex; flex-direction: column; gap: 10px; margin-top: 10px; }

  .badge { font-size: 8px; letter-spacing: 0.12em; padding: 2px 8px; border-radius: 999px; border: 1px solid rgba(122, 160, 210, 0.24); color: var(--ink-dim); }
  .badge.is-ok { border-color: rgba(34, 197, 94, 0.45); color: var(--ok); }
  .badge.is-amber { border-color: rgba(255, 176, 0, 0.55); color: var(--amber); background: rgba(255, 176, 0, 0.1); }

  .secret-box, .url-box, .root-line { padding: 10px 12px; border-radius: 7px; border: 1px solid rgba(122, 160, 210, 0.16); background: rgba(4, 7, 13, 0.65); font-size: 10.5px; word-break: break-all; color: var(--acc-soft, var(--intel)); }
  .codes-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 6px; font-size: 10.5px; }
  .codes-grid span { padding: 5px 8px; border-radius: 5px; border: 1px solid rgba(122, 160, 210, 0.16); text-align: center; }
  .rawkey-box { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 10px 14px; border-radius: 8px; border: 1px solid var(--amber); background: rgba(255, 176, 0, 0.08); font-size: 11px; }
  .rawkey-box code { flex: 1; word-break: break-all; color: var(--ink-hi, var(--ink)); }

  .inline-err { font-size: 10.5px; color: var(--alert); }
  .inline-ok { font-size: 10.5px; color: var(--ok); }
  .inline-msg { font-size: 10.5px; color: var(--intel); }

  /* Reputation Open Numeric Strip */
  .rep-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .rep-col { padding: 10px 18px 14px; border-left: 1px solid rgba(122, 160, 210, 0.12); display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .rep-col:first-child { border-left: none; padding-left: 0; }
  .rep-col span { font-size: 8.5px; letter-spacing: 0.16em; color: var(--ink-faint); }
  .rep-col strong { font-size: 22px; overflow-wrap: anywhere; }
  .ratio-track { width: 100%; height: 6px; border-radius: 999px; background: rgba(122, 160, 210, 0.12); overflow: hidden; }
  .ratio-fill { height: 100%; width: 100%; transform-origin: left center; border-radius: 999px; background: linear-gradient(90deg, var(--intel), var(--ok)); transition: transform 240ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .json-mini { margin: 0; padding: 12px; border-radius: 7px; background: rgba(4, 7, 13, 0.72); border: 1px solid rgba(122, 160, 210, 0.14); font-size: 10px; overflow-x: auto; max-height: 260px; color: var(--ink-dim); }

  /* Preferences & Optimistic Spring Switches (180ms) */
  .prefs-col { max-width: 720px; display: flex; flex-direction: column; }
  .pref-row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px 20px; padding: calc(var(--pf-row-py) + 4px) 0; border-bottom: 1px solid rgba(122, 160, 210, 0.1); }
  .pref-name { font-size: 13px; font-weight: 600; color: var(--ink-hi, var(--ink)); }
  .pref-sub { font-size: 9.5px; color: var(--ink-faint); margin-top: 2px; }
  .pref-foot { display: flex; align-items: center; gap: 12px; padding-top: 16px; }
  .switch { position: relative; width: 44px; height: 24px; border-radius: 999px; border: 1px solid rgba(122, 160, 210, 0.3); background: rgba(122, 160, 210, 0.14); cursor: pointer; flex-shrink: 0; transition: opacity 180ms cubic-bezier(0.2, 0.8, 0.2, 1); }
  .switch-sm { width: 38px; height: 20px; }
  .switch span { position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; border-radius: 50%; background: var(--ink-dim); transition: transform 180ms cubic-bezier(0.34, 1.56, 0.64, 1); }
  .switch-sm span { width: 12px; height: 12px; }
  .switch:hover { opacity: 0.92; border-color: var(--acc); }
  .switch:active span { transform: scale(0.9); }
  .switch.is-on { background: rgba(34, 197, 94, 0.25); border-color: var(--ok); }
  .switch.is-on span { transform: translateX(20px); background: var(--ok); }
  .switch-sm.is-on span { transform: translateX(18px); }

  /* Labs - Showcase Gallery & Fluid Interactive Cards */
  .labs-sec { gap: 18px; }
  .engine-chip {
    font-size: 9px;
    letter-spacing: 0.12em;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid var(--line);
    color: var(--ink-dim);
    background: rgba(122, 160, 210, 0.05);
  }
  .engine-chip.is-live { color: var(--ok); border-color: rgba(34, 197, 94, 0.42); background: rgba(34, 197, 94, 0.08); }

  .labs-deck {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 12px 14px 0;
    border-radius: 12px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    background: linear-gradient(180deg, rgba(12, 18, 30, 0.62), rgba(6, 10, 18, 0.56));
  }
  .labs-toolbar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; }
  .labs-toolbar-right { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .search-wrap { position: relative; flex: 1; min-width: 200px; max-width: 420px; display: flex; align-items: center; }
  .search-glyph { position: absolute; left: 11px; font-size: 13px; color: var(--ink-faint); pointer-events: none; }
  .lab-search { padding: 7px 30px 7px 30px; border-radius: 8px; background: rgba(4, 8, 15, 0.68); }
  .search-kbd { position: absolute; right: 9px; pointer-events: none; }
  .seg-btn span { opacity: 0.6; font-size: 8px; margin-left: 2px; }
  .view-btn { padding: 5px 10px; font-size: 12px; }

  .lab-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 18px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
    padding-top: 2px;
  }
  .lab-tab {
    position: relative;
    font: inherit;
    font-size: 9.5px;
    letter-spacing: 0.16em;
    padding: 9px 2px 10px;
    border: none;
    background: transparent;
    color: var(--ink-faint);
    cursor: pointer;
    transition: color 0.18s ease;
  }
  .lab-tab sup {
    font-size: 7.5px;
    margin-left: 2px;
    opacity: 0.65;
    font-variant-numeric: tabular-nums;
  }
  .lab-tab::after {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    bottom: -1px;
    height: 2px;
    border-radius: 2px;
    background: var(--acc);
    transform: scaleX(0);
    transform-origin: left center;
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .lab-tab:hover { color: var(--ink); }
  .lab-tab.is-active { color: var(--ink-hi, var(--ink)); }
  .lab-tab.is-active::after { transform: scaleX(1); }

  .empty-labs { flex-direction: row; justify-content: space-between; align-items: center; flex-wrap: wrap; }

  .labs-clusters { display: flex; flex-direction: column; gap: 26px; }
  .lab-cluster { display: flex; flex-direction: column; gap: 12px; }
  .cluster-head { display: flex; align-items: center; gap: 12px; padding: 0 2px; }
  .cluster-title { font-size: 9px; letter-spacing: 0.24em; color: var(--ink-dim); flex-shrink: 0; }
  .cluster-line { flex: 1; height: 1px; background: linear-gradient(90deg, rgba(103, 232, 249, 0.25), rgba(122, 160, 210, 0.06)); }
  .cluster-count {
    font-size: 8.5px;
    padding: 1px 7px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.2);
    color: var(--ink-faint);
    font-variant-numeric: tabular-nums;
  }

  .labs-wrap {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(268px, 1fr));
    gap: 16px;
    perspective: 1100px;
  }
  .labs-wrap.is-list {
    grid-template-columns: 1fr;
    gap: 10px;
  }

  .lab-card {
    --mx: 50%;
    --my: 15%;
    --rx: 0deg;
    --ry: 0deg;
    position: relative;
    overflow: hidden;
    isolation: isolate;
    text-align: left;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 16px;
    min-height: 176px;
    padding: 20px 20px 16px;
    border-radius: 14px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    background:
      radial-gradient(190px circle at 14% 0%, color-mix(in srgb, var(--la) 16%, transparent), transparent 70%),
      radial-gradient(280px circle at var(--mx) var(--my), color-mix(in srgb, var(--la) 20%, transparent), transparent 68%),
      linear-gradient(160deg, rgba(16, 22, 38, 0.82), rgba(7, 10, 20, 0.92));
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.05),
      0 6px 20px rgba(0, 0, 0, 0.26);
    color: var(--ink);
    cursor: pointer;
    transform: perspective(900px) rotateX(var(--rx)) rotateY(var(--ry)) translateZ(0);
    transition:
      transform 0.28s cubic-bezier(0.22, 1, 0.36, 1),
      border-color 0.26s ease,
      box-shadow 0.3s ease;
    will-change: transform;
  }
  .lab-card:hover,
  .lab-card:focus-visible {
    border-color: color-mix(in srgb, var(--la) 62%, transparent);
    box-shadow:
      inset 0 1px 0 color-mix(in srgb, var(--la) 35%, transparent),
      0 18px 38px rgba(0, 0, 0, 0.48),
      0 0 28px color-mix(in srgb, var(--la) 18%, transparent);
    outline: none;
  }
  .lab-card:active:not(:disabled) {
    transform: perspective(900px) rotateX(var(--rx)) rotateY(var(--ry)) scale(0.98);
    transition-duration: 0.1s;
  }

  /* Diagonal holographic glass sheen sweeping across on hover */
  .lc-sheen {
    position: absolute;
    inset: -20%;
    z-index: 0;
    pointer-events: none;
    background: linear-gradient(
      115deg,
      transparent 38%,
      rgba(255, 255, 255, 0.09) 48%,
      color-mix(in srgb, var(--la) 18%, transparent) 52%,
      transparent 62%
    );
    transform: translateX(-115%) skewX(-16deg);
    transition: transform 0.72s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .lab-card:hover .lc-sheen,
  .lab-card:focus-visible .lc-sheen {
    transform: translateX(115%) skewX(-16deg);
  }

  /* Luminous expanding bottom laser beam */
  .lc-beam {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 2px;
    z-index: 2;
    pointer-events: none;
    background: linear-gradient(90deg, transparent, var(--la), transparent);
    opacity: 0.35;
    transform: scaleX(0.22);
    transform-origin: center;
    box-shadow: 0 0 12px var(--la);
    transition: transform 0.38s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.28s ease;
  }
  .lab-card:hover .lc-beam,
  .lab-card:focus-visible .lc-beam {
    opacity: 1;
    transform: scaleX(1);
  }

  /* Drifting micro corner reticles */
  .lc-corner {
    position: absolute;
    width: 9px;
    height: 9px;
    border-style: solid;
    border-color: color-mix(in srgb, var(--la) 40%, transparent);
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.24s ease, transform 0.32s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .c-tl { top: 8px; left: 8px; border-width: 1.5px 0 0 1.5px; border-top-left-radius: 3px; transform: translate(3px, 3px); }
  .c-br { bottom: 8px; right: 8px; border-width: 0 1.5px 1.5px 0; border-bottom-right-radius: 3px; transform: translate(-3px, -3px); }
  .lab-card:hover .lc-corner,
  .lab-card:focus-visible .lc-corner {
    opacity: 1;
    transform: translate(0, 0);
  }

  .lc-top,
  .lc-body,
  .lc-foot { position: relative; z-index: 1; }

  .lc-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }

  /* Sculpted floating icon medallion + rotating orbital ring */
  .lc-orb {
    position: relative;
    width: 44px;
    height: 44px;
    border-radius: 12px;
    display: grid;
    place-items: center;
    background:
      radial-gradient(circle at 30% 25%, color-mix(in srgb, var(--la) 28%, transparent), rgba(8, 12, 24, 0.85) 75%);
    border: 1px solid color-mix(in srgb, var(--la) 35%, transparent);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      0 6px 14px rgba(0, 0, 0, 0.3);
    transition: transform 0.32s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.24s ease, box-shadow 0.3s ease;
  }
  .lc-ring {
    position: absolute;
    inset: -5px;
    border-radius: 15px;
    border: 1px dashed color-mix(in srgb, var(--la) 42%, transparent);
    opacity: 0;
    transform: rotate(-35deg) scale(0.86);
    transition: transform 0.55s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.26s ease;
    pointer-events: none;
  }
  .lc-glyph {
    font-size: 18px;
    line-height: 1;
    color: var(--la);
    filter: drop-shadow(0 0 8px color-mix(in srgb, var(--la) 45%, transparent));
    transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .lab-card:hover .lc-orb,
  .lab-card:focus-visible .lc-orb {
    transform: translateY(-3px) scale(1.06);
    border-color: color-mix(in srgb, var(--la) 78%, transparent);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.14),
      0 10px 22px color-mix(in srgb, var(--la) 24%, transparent);
  }
  .lab-card:hover .lc-ring,
  .lab-card:focus-visible .lc-ring {
    opacity: 1;
    transform: rotate(90deg) scale(1.05);
  }
  .lab-card:hover .lc-glyph,
  .lab-card:focus-visible .lc-glyph {
    transform: scale(1.1);
  }

  /* Quiet status pill with living pulse dot */
  .lc-badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 7.5px;
    letter-spacing: 0.15em;
    padding: 3px 8px;
    border-radius: 999px;
    border: 1px solid rgba(245, 158, 11, 0.28);
    background: rgba(245, 158, 11, 0.06);
    color: color-mix(in srgb, var(--amber) 82%, var(--ink-dim));
    opacity: 0.78;
    transition: opacity 0.22s ease, border-color 0.22s ease;
    flex-shrink: 0;
  }
  .lc-badge.is-live {
    border-color: rgba(34, 197, 94, 0.38);
    background: rgba(34, 197, 94, 0.08);
    color: var(--ok);
    opacity: 0.95;
  }
  .lab-card:hover .lc-badge,
  .lab-card:focus-visible .lc-badge {
    opacity: 1;
  }
  .lc-dot {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--amber);
    display: inline-block;
  }
  .lc-badge.is-live .lc-dot {
    background: var(--ok);
    box-shadow: 0 0 8px rgba(34, 197, 94, 0.75);
  }

  .lc-body { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .lc-name {
    font-size: 13.5px;
    letter-spacing: 0.09em;
    color: var(--ink-hi, var(--ink));
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), color 0.2s ease;
  }
  .lab-card:hover .lc-name { transform: translateX(2px); }
  .lc-desc {
    margin: 0;
    font-size: 11.5px;
    line-height: 1.5;
    color: var(--ink-dim);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .lc-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding-top: 10px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
  }
  .lc-route {
    font-size: 9px;
    letter-spacing: 0.08em;
    color: var(--ink-faint);
    transition: color 0.2s ease;
  }
  .lab-card:hover .lc-route { color: var(--ink-dim); }
  .lc-launch {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 8.5px;
    letter-spacing: 0.16em;
    color: var(--la);
    opacity: 0.55;
    transform: translateX(-4px);
    transition: opacity 0.24s ease, transform 0.28s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .lc-launch i { font-style: normal; display: inline-block; transition: transform 0.24s ease; }
  .lab-card:hover .lc-launch,
  .lab-card:focus-visible .lc-launch {
    opacity: 1;
    transform: translateX(0);
  }
  .lab-card:hover .lc-launch i { transform: translateX(3px); }

  /* Compact List Layout */
  .labs-wrap.is-list .lab-card {
    flex-direction: row;
    align-items: center;
    min-height: 0;
    padding: 13px 16px;
    gap: 16px;
    transform: translateX(0);
  }
  .labs-wrap.is-list .lab-card:hover,
  .labs-wrap.is-list .lab-card:focus-visible {
    transform: translateX(4px);
  }
  .labs-wrap.is-list .lc-orb { width: 38px; height: 38px; border-radius: 10px; }
  .labs-wrap.is-list .lc-glyph { font-size: 16px; }
  .labs-wrap.is-list .lc-body { flex: 1; gap: 2px; }
  .labs-wrap.is-list .lc-desc { -webkit-line-clamp: 1; line-clamp: 1; font-size: 11px; }
  .labs-wrap.is-list .lc-foot { padding-top: 0; border-top: none; flex-shrink: 0; gap: 12px; }
  .labs-wrap.is-list .lc-beam {
    left: 0;
    right: auto;
    top: 0;
    bottom: 0;
    width: 2px;
    height: auto;
    background: linear-gradient(180deg, transparent, var(--la), transparent);
    transform: scaleY(0.24);
  }
  .labs-wrap.is-list .lab-card:hover .lc-beam { transform: scaleY(1); }

  .tone-intel { color: var(--intel); }
  .tone-ok { color: var(--ok); }
  .tone-amber { color: var(--amber); }
  .tone-alert { color: var(--alert); }
  .tone-proof { color: var(--proof, var(--harmos)); }

  .pf-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
    font-size: 9px;
    letter-spacing: 0.18em;
    color: var(--ink-faint);
  }

  .float-toast {
    position: fixed;
    right: 22px;
    bottom: 22px;
    z-index: 320;
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 9px 12px 9px 16px;
    border-radius: 999px;
    border: 1px solid rgba(34, 197, 94, 0.55);
    background: rgba(6, 12, 18, 0.96);
    color: var(--ok);
    font-size: 10px;
    letter-spacing: 0.12em;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.52);
    cursor: grab;
    touch-action: pan-y;
    animation: pf-toast-in 180ms cubic-bezier(0.2, 0.8, 0.2, 1) both;
  }
  .float-toast.is-leaving { animation: pf-toast-out 180ms cubic-bezier(0.4, 0, 1, 1) both; }
  .toast-x {
    background: transparent;
    border: none;
    color: var(--ink-dim);
    font-size: 14px;
    line-height: 1;
    cursor: pointer;
    padding: 0 2px;
  }
  .toast-x:hover { color: var(--ink-hi, var(--ink)); }

  button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible, summary:focus-visible {
    outline: 2px solid var(--proof, var(--acc));
    outline-offset: 2px;
  }

  /* Registered in src/lib/motionRegistry.ts (PROFILE_MOTION) */
  @keyframes pf-card-enter {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes pf-toast-in {
    from { opacity: 0; transform: translateY(12px); }
    to { opacity: 1; transform: translateY(0); }
  }
  @keyframes pf-toast-out {
    from { opacity: 1; transform: translateY(0); }
    to { opacity: 0; transform: translateY(12px); }
  }

  @media (max-width: 960px) {
    .mb-hide-md { display: none; }
    .ribbon { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .rib-item:nth-child(4) { border-left: none; padding-left: 4px; }
    .split-grid { grid-template-columns: 1fr; gap: 22px; }
    .split-sep { border-left: none; padding-left: 0; border-top: 1px solid rgba(122, 160, 210, 0.12); padding-top: 20px; }
    .kun-headline { grid-template-columns: 1fr; }
    .rep-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 0; }
    .rep-col:nth-child(3) { border-left: none; padding-left: 0; }
    .top-tabs { gap: 16px; }
  }
  @media (max-width: 640px) {
    .mb-hide-sm { display: none; }
    .ribbon { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .rib-item:nth-child(odd) { border-left: none; padding-left: 4px; }
    .kv-ledger { grid-template-columns: 1fr; }
    .kv-ledger dt { border-bottom: none; padding-bottom: 0; }
    .kv-ledger dd { padding-top: 2px; }
    .tbl-head, .tbl-row, .tbl-head-5, .tbl-row-5 { grid-template-columns: 1fr; gap: 4px; }
    .row-acts { opacity: 1; margin-left: 0; }
    .rep-strip { grid-template-columns: 1fr; }
    .rep-col { border-left: none; padding-left: 0; border-bottom: 1px solid rgba(122, 160, 210, 0.09); }
    .pw-rules { grid-template-columns: 1fr; }
    .labs-wrap { grid-template-columns: 1fr; }
    .labs-wrap.is-list .lab-card { flex-direction: column; align-items: stretch; gap: 10px; }
    .labs-wrap.is-list .lc-foot { padding-top: 8px; border-top: 1px solid rgba(122, 160, 210, 0.1); }
    .float-toast { right: 12px; left: 12px; bottom: 12px; justify-content: space-between; }
  }

  /* Honour BOTH OS prefers-reduced-motion AND in-app toggle */
  @media (prefers-reduced-motion: reduce) {
    .stagger-card, .float-toast, .float-toast.is-leaving,
    .ar-val, .tab-slider, .top-tab, .all-toggle, .rib-item, .rib-item::after,
    .sub-tab, .row-line, .row-acts, .pf-btn, .mini-btn, .field, .seg-btn,
    .kt-fill, .ratio-fill, .switch, .switch span,
    .lab-tab, .lab-tab::after, .lab-card, .lc-sheen, .lc-beam, .lc-corner,
    .lc-orb, .lc-ring, .lc-glyph, .lc-badge, .lc-dot, .lc-name, .lc-route,
    .lc-launch, .lc-launch i {
      transition-duration: 0ms;
      animation: none;
    }
  }
  .pf-shell.is-rm .stagger-card,
  .pf-shell.is-rm .float-toast,
  .pf-shell.is-rm .float-toast.is-leaving,
  .pf-shell.is-rm *,
  .pf-shell.is-rm *::before,
  .pf-shell.is-rm *::after {
    transition-duration: 0ms !important;
    animation: none !important;
  }
</style>
