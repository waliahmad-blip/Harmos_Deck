<script lang="ts">
  import { onDestroy, onMount } from "svelte";
  import ProvChip from "../components/ProvChip.svelte";
  import PasskeySignIn from "../components/PasskeySignIn.svelte";
  import ThemeToggle from "../components/ThemeToggle.svelte";
  import { gateway, api } from "../lib/api";
  import { bzToken } from "../lib/bazar.svelte";
  import { link } from "../lib/live.svelte";
  import { liveStats } from "../lib/moduleStats.svelte";
  import { passkeysSupported } from "../lib/passkey";
  import { go, route } from "../lib/router.svelte";
  import { gate } from "../lib/gateState.svelte";

  type Any = Record<string, unknown>;
  type ProvSource = "live" | "sim" | "mock";
  type SectionId = "identity" | "security" | "activity" | "reputation" | "preferences" | "labs";
  type ActivityTab = "all" | "deals" | "orders" | "receipts" | "disputes";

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
  }
  interface Prefs {
    notifications: boolean;
    language: string;
    voiceAutoRead: boolean;
    voiceRate: string;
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
    { id: "oracle", name: "Oracle", path: "/oracle", icon: "◉", accent: "var(--noorix)", statKey: "oracle", group: "Governance & Defense", desc: "Policy engine, thresholds, and evaluation traces." },
    { id: "sentinel", name: "Sentinel", path: "/sentinel", icon: "◎", accent: "var(--alert)", statKey: "sentinel", group: "Governance & Defense", desc: "Threat monitoring, alerts, watchdogs, and holds." },
    { id: "verdict", name: "Verdict", path: "/verdict", icon: "⚖", accent: "var(--alert)", statKey: "verdict", group: "Governance & Defense", desc: "Dispute rulings, appeals, evidence pools, and precedents." },

    { id: "genesis", name: "Genesis", path: "/genesis", icon: "◆", accent: "var(--aegis)", statKey: "genesis", group: "Infrastructure & Security", desc: "Process-isolated agent runtime (WASM runtime IN BUILD)." },
    { id: "citadel", name: "Citadel", path: "/citadel", icon: "▣", accent: "var(--harmos)", statKey: "citadel", group: "Infrastructure & Security", desc: "Software key vault (hardware custody & PUF IN BUILD)." },
    { id: "conduit", name: "Conduit", path: "/conduit", icon: "◊", accent: "var(--noorix)", statKey: "conduit", group: "Infrastructure & Security", desc: "Service routing, transport policy, and traffic monitors." },
    { id: "custodian", name: "Custodian", path: "/custodian", icon: "⬡", accent: "var(--aegis)", statKey: "custodian", group: "Infrastructure & Security", desc: "Escrow holds, settlements, ledger statements, and payouts." },

    { id: "machina", name: "Machina", path: "/machina", icon: "⚙", accent: "var(--aegis)", statKey: "machina", group: "Operations & Economy", desc: "Compute metering, runtime quotas, and execution telemetry." },
    { id: "stamp", name: "Stamp", path: "/stamp", icon: "✦", accent: "var(--harmos)", statKey: "stamp", group: "Operations & Economy", desc: "Asset certificates and provenance (PUF binding IN BUILD)." },
    { id: "fleet", name: "Fleet", path: "/fleet", icon: "❖", accent: "var(--noorix)", statKey: "fleet", group: "Operations & Economy", desc: "Node health, rollouts, scheduling, and kill switches." },
    { id: "herald", name: "Herald", path: "/herald", icon: "⌁", accent: "var(--harmos)", statKey: "herald", group: "Operations & Economy", desc: "Alerts, published notices, and verification broadcasts." },
    { id: "marketplace", name: "Marketplace Admin", path: "/marketplace", icon: "⊞", accent: "var(--aegis)", group: "Operations & Economy", desc: "Operator administration for marketplace lanes and queues." },

    { id: "studio", name: "Studio", path: "/studio", icon: "◇", accent: "var(--intel)", group: "Workbench & Proofs", desc: "Agent builder, draft rule previews, and test runs." },
    { id: "explorer", name: "Explorer", path: "/explorer", icon: "⌘", accent: "var(--intel)", group: "Workbench & Proofs", desc: "Receipt and event ledger explorer." },
    { id: "trees", name: "Trees", path: "/trees", icon: "⟁", accent: "var(--ok)", group: "Workbench & Proofs", desc: "Merkle tree list, consistency checks, and inclusion paths." },
    { id: "forge", name: "Proof Forge", path: "/forge", icon: "⬢", accent: "var(--harmos)", group: "Workbench & Proofs", desc: "Local SHA-512 digest and batch Merkle proof builder." },
    { id: "proofcheck", name: "Proof Check", path: "/proofcheck", icon: "✓", accent: "var(--ok)", group: "Workbench & Proofs", desc: "Direct receipt number lookup and revocation status check." },
    { id: "ask", name: "Ask", path: "/ask", icon: "◌", accent: "var(--intel)", group: "Workbench & Proofs", desc: "Public sourced question and answer surface." },
    { id: "watchtower", name: "Watchtower", path: "/watchtower", icon: "△", accent: "var(--aegis)", group: "Workbench & Proofs", desc: "Public Ask watches and appeal records." },
    { id: "codex", name: "Codex", path: "/codex", icon: "§", accent: "var(--noorix)", group: "Workbench & Proofs", desc: "Platform reference guide and architecture handbook." },
    { id: "cockpit", name: "Q-Deck", path: "/cockpit", icon: "⊞", accent: "var(--ok)", statKey: "realm", group: "Workbench & Proofs", desc: "Operator command deck and live telemetry rails." },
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
    if (typeof t !== "number" || !Number.isFinite(t) || t <= 0) return "—";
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

  function showToast(msg: string): void {
    copyToast = msg;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (copyToast = ""), 2000);
  }

  async function copyText(val: string, label: string, keyId = ""): Promise<void> {
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      showToast(`${label} copied`);
      if (keyId) {
        copiedKey = keyId;
        if (copyKeyTimer) clearTimeout(copyKeyTimer);
        copyKeyTimer = setTimeout(() => (copiedKey = ""), 1600);
      }
    } catch {
      showToast("Clipboard blocked — select manually");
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
    { id: "bazar", label: "Bazar Identity", done: bzSignedIn, action: "Link Bazar", target: "/bazar/enter" },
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
    `${prefs.language.toUpperCase()} · ${prefs.voiceRate}× · Auto-read ${prefs.voiceAutoRead ? "ON" : "OFF"} · Alerts ${prefs.notifications ? "ON" : "OFF"}`,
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
      };
      if (typeof document !== "undefined") document.documentElement.lang = prefs.language;
    } catch {
      prefs = { ...DEFAULT_PREFS };
    }
  }

  function savePrefs(): void {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
      if (typeof document !== "undefined") document.documentElement.lang = prefs.language;
      prefsMsg = "Saved locally in this browser.";
      if (prefsTimer) clearTimeout(prefsTimer);
      prefsTimer = setTimeout(() => (prefsMsg = ""), 2000);
    } catch {
      prefsMsg = "Storage blocked — preferences not saved.";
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
      bzProfileErr = e instanceof Error ? e.message : "Bazar profile unavailable.";
    }

    dealsLoading = true;
    dealsErr = "";
    try {
      deals = asList(await gateway.bazar.dealsInbox(t), ["deals", "items"]).slice(0, 20);
      dealsProv = "live";
    } catch (e) {
      deals = [];
      dealsProv = "mock";
      dealsErr = e instanceof Error ? e.message : "Bazar deals unavailable.";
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
      ordersErr = e instanceof Error ? e.message : "Agora orders unavailable.";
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
        passMsg += " All sessions revoked — sign in again.";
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
      keyMsg = "Key created — copy it now, it is shown once.";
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
      keyMsg = "Key rotated — copy the new key now.";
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
      popMsg = r.delegation_token || r.access_token ? "Attested — ephemeral delegation issued." : "Attested.";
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
</script>

<main class="pf-shell" aria-label="Harmos user profile and Labs console">
  <div class="pf-frame hud-in wipe-in">
    <!-- Compact Editorial Hero Header (open surface, pointer-reactive sheen) -->
    <header class="pf-hero" onpointermove={trackSpot}>
      <div class="hero-id-block">
        <div class="avatar-ring-wrap">
          <svg class="avatar-ring" viewBox="0 0 96 96" aria-hidden="true">
            <circle class="ar-ticks" cx="48" cy="48" r="46" />
            <circle class="ar-bg" cx="48" cy="48" r={RING_R} />
            <circle
              class="ar-val"
              cx="48"
              cy="48"
              r={RING_R}
              stroke-dasharray={RING_C}
              stroke-dashoffset={postureOffset}
              transform="rotate(-90 48 48)"
            />
          </svg>
          <div class="avatar-core font-display">{avatarInitials}</div>
          <span class="avatar-dot" class:is-online={Boolean(me)} aria-hidden="true"></span>
        </div>

        <div class="hero-meta">
          <div class="eyebrow-row mono">
            <span class="presence-dot" class:is-online={Boolean(me)} aria-hidden="true"></span>
            <span class="pf-eyebrow">{me ? "OPERATOR SESSION" : "GUEST OBSERVER"}</span>
            <span class="meta-sep" aria-hidden="true">·</span>
            <span class="grade-txt" style="color: {postureGrade.tone};">{postureGrade.label} {postureScore}%</span>
            <span class="meta-sep mb-hide-sm" aria-hidden="true">·</span>
            <span class="mb-dim mb-hide-sm">UTC {utcClock}</span>
            <span class="meta-sep mb-hide-md" aria-hidden="true">·</span>
            <span class="mb-dim mb-hide-md">SYNC {lastSynced}</span>
          </div>

          <h1 class="pf-title font-display">{displayName}</h1>

          <div class="hero-subline mono">
            <button type="button" class="copy-chip" onclick={() => void copyText(handle, "Handle", "handle")}>
              @{handle}{copiedKey === "handle" ? " ✓" : ""}
            </button>
            {#if email !== "not reported"}
              <button type="button" class="copy-chip" onclick={() => void copyText(email, "Email", "email")}>
                {email}{copiedKey === "email" ? " ✓" : ""}
              </button>
            {:else}
              <span class="pill-muted">email: not reported</span>
            {/if}
            {#if me}
              <button type="button" class="copy-chip is-accent" onclick={() => void copyText(me?.tenant_id ?? "", "Tenant ID", "tenant")}>
                ID {me.tenant_id.slice(0, 8)}…{copiedKey === "tenant" ? " ✓" : ""}
              </button>
            {/if}
          </div>

          <div class="method-chips mono">
            {#each authChips as ch (ch.label)}
              <span class="m-chip" class:is-on={ch.active}>
                <i class="mc-dot" aria-hidden="true"></i>{ch.label}
              </span>
            {/each}
          </div>
          <p class="harmos-plain-sub" data-plain-subtitle="1">Manage your identity, security controls, activity, ledger standing, preferences, and Labs modules.</p>
        </div>
      </div>

      <div class="hero-actions">
        <ProvChip source={loading ? "sim" : expired || err ? "mock" : "live"} />
        <button type="button" class="pf-btn pf-btn-quiet mono" disabled={refreshing} onclick={() => void refreshAll()}>
          {refreshing ? "SYNCING…" : "REFRESH"}
        </button>
        <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/cockpit")}>← Q-DECK</button>
        {#if me}
          <button type="button" class="pf-btn pf-btn-danger mono" onclick={() => void onSignOut()}>SIGN OUT</button>
        {:else if !loading}
          <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
        {/if}
      </div>
    </header>

    <!-- Full-Width Sticky Top Underline Tab Bar (matches Labs deck language) -->
    <div class="top-tabs-bar mono">
      <nav class="top-tabs" aria-label="Profile sections">
        {#each SECTION_META as sec (sec.id)}
          {@const count =
            sec.id === "security"
              ? sessions.length + keys.length
              : sec.id === "activity"
                ? deals.length + orders.length + receipts.length + disputes.length
                : sec.id === "labs"
                  ? LAB_ITEMS.length
                  : null}
          <button
            type="button"
            class="top-tab"
            class:is-active={!showAllSections && activeSection === sec.id}
            aria-current={!showAllSections && activeSection === sec.id ? "page" : undefined}
            onclick={() => selectSection(sec.id)}
          >
            <span class="tt-icon" aria-hidden="true">{sec.icon}</span>
            <span>{sec.label}</span>
            {#if count !== null}<sup>{count}</sup>{/if}
          </button>
        {/each}
      </nav>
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
      <button type="button" class="rib-item" style="--rc: var(--intel);" onclick={() => selectSection("identity")}>
        <span class="rib-k">POSTURE</span>
        <strong class="rib-v tone-intel">{postureScore}%</strong>
        <span class="rib-sub">{postureDoneCount}/{postureChecks.length} ready</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--harmos);" onclick={() => selectSection("security")}>
        <span class="rib-k">SESSIONS</span>
        <strong class="rib-v">{sessions.length}</strong>
        <span class="rib-sub">{keys.length} key{keys.length === 1 ? "" : "s"}</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--noorix);" onclick={() => selectSection("activity")}>
        <span class="rib-k">ACTIVITY</span>
        <strong class="rib-v">{deals.length + orders.length}</strong>
        <span class="rib-sub">{deals.length} deals · {orders.length} Agora</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--ok);" onclick={() => selectSection("reputation")}>
        <span class="rib-k">RECEIPTS</span>
        <strong class="rib-v tone-ok">{verifiedReceiptsCount}</strong>
        <span class="rib-sub">{disputedCount} disputes</span>
      </button>
      <button type="button" class="rib-item" style="--rc: var(--amber);" onclick={() => selectSection("labs")}>
        <span class="rib-k">LABS</span>
        <strong class="rib-v tone-amber">{LAB_ITEMS.length}</strong>
        <span class="rib-sub">{liveLabsCount} live · {simLabsCount} sim</span>
      </button>
    </div>

    <!-- Open Full-Width Workspace -->
    <div class="pf-workspace">
        <!-- 1 · IDENTITY -->
        {#if showAllSections || activeSection === "identity"}
          <section id="prof-identity" class="ws-sec op-sec" aria-label="Identity">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">01</span>
                <div>
                  <h2 class="sec-title font-display">IDENTITY</h2>
                  <span class="dim mono">Operator record, sign-in posture, and WebAuthn passkeys.</span>
                </div>
              </div>
              <ProvChip source={loading ? "sim" : me ? "live" : bzProfileProv} />
            </div>

            {#if loading}
              <div class="band">
                <div class="skel w-60"></div>
                <div class="skel w-85"></div>
                <div class="skel w-45"></div>
              </div>
            {:else if err}
              <div class="inline-banner is-err mono" role="alert">{err}</div>
            {/if}

            <div class="split-grid">
              <div class="split-col">
                <div class="band-head">
                  <h3 class="sub-t mono">ACCOUNT RECORD</h3>
                  <span class="state-tag mono" class:is-ok={Boolean(me)}>{me ? "VERIFIED SESSION" : "GUEST"}</span>
                </div>
                {#if expired || !me}
                  <p class="dim mono">Not signed into an operator account yet. Preferences and Labs remain open.</p>
                  <div class="row-actions">
                    <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
                    <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/reset-password")}>RESET PASSWORD</button>
                  </div>
                {:else}
                  <dl class="kv-ledger mono">
                    <dt>DISPLAY NAME</dt><dd>{displayName}</dd>
                    <dt>HANDLE</dt>
                    <dd>
                      <button type="button" class="kv-copy" onclick={() => void copyText(handle, "Handle", "kv-handle")}>
                        @{handle} <span class="kv-copy-tag">{copiedKey === "kv-handle" ? "COPIED ✓" : "COPY"}</span>
                      </button>
                    </dd>
                    <dt>EMAIL</dt><dd class:is-dim={email === "not reported"}>{email}</dd>
                    <dt>ROLE · PLAN</dt><dd class="tone-proof">{me.role} · {me.plan}</dd>
                    <dt>CLEARANCE</dt><dd>{me.clearance}</dd>
                    <dt>AUTH METHOD</dt><dd>{me.auth_method}</dd>
                    <dt>ACCOUNT AGE</dt><dd class:is-dim={accountAgeLabel(me.created_at) === "not reported"}>{accountAgeLabel(me.created_at)}</dd>
                    {#if me.elevated_clearance}
                      <dt>ELEVATED</dt><dd class="tone-ok">{me.elevated_clearance} · {me.elevation_expires_in_seconds ?? 0}s</dd>
                    {/if}
                  </dl>
                {/if}
                {#if bzProfileErr}
                  <div class="inline-err mono" role="alert">Bazar identity: {bzProfileErr}</div>
                {/if}
              </div>

              <div class="split-col split-sep">
                <div class="band-head">
                  <h3 class="sub-t mono">SECURITY POSTURE</h3>
                  <span class="grade-txt mono" style="color: {postureGrade.tone};">{postureGrade.label} · {postureScore}%</span>
                </div>
                <div class="meter-4" aria-hidden="true">
                  {#each postureChecks as chk, i (chk.id)}
                    <span class="m-seg" class:is-on={i < postureDoneCount} style="--mc: {postureGrade.tone};"></span>
                  {/each}
                </div>
                <div class="row-list">
                  {#each postureChecks as chk (chk.id)}
                    <div class="row-line" class:is-done={chk.done}>
                      <span class="p-dot" aria-hidden="true">{chk.done ? "✓" : "○"}</span>
                      <span class="p-lbl">{chk.label}</span>
                      {#if !chk.done}
                        {#if chk.target}
                          <button data-nav type="button" class="mini-btn mono" onclick={() => go(chk.target!)}>{chk.action}</button>
                        {:else if chk.section}
                          <button type="button" class="mini-btn mono" onclick={() => selectSection(chk.section!)}>{chk.action}</button>
                        {:else if chk.passkey}
                          <button type="button" class="mini-btn mono" onclick={() => (showPasskey = true)}>{chk.action}</button>
                        {/if}
                      {:else}
                        <span class="done-tag mono">READY</span>
                      {/if}
                    </div>
                  {/each}
                </div>
              </div>
            </div>

            <div class="band band-top">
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
          <section id="prof-security" class="ws-sec op-sec" aria-label="Security">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">02</span>
                <div>
                  <h2 class="sec-title font-display">SECURITY</h2>
                  <span class="dim mono">Credentials, two-factor auth, active sessions, API keys, and audit log.</span>
                </div>
              </div>
              <ProvChip source={loading ? "sim" : expired || err ? "mock" : "live"} />
            </div>

            {#if expired}
              <div class="band">
                <p class="dim mono">Sign in to manage passwords, two-factor auth, sessions, API keys, and audit logs.</p>
                <div class="row-actions">
                  <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
                  <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/reset-password")}>FORGOT / RESET PASSWORD</button>
                </div>
              </div>
            {:else if loading}
              <div class="band">
                <div class="skel w-85"></div>
                <div class="skel w-60"></div>
              </div>
            {:else}
              <div class="split-grid">
                <div class="split-col">
                  <div class="band-head">
                    <h3 class="sub-t mono">TWO-FACTOR · TOTP</h3>
                    <span class="state-tag mono" class:is-ok={Boolean(me?.mfa_enabled)}>
                      {me?.mfa_enabled ? "ACTIVE" : "OFF"}
                    </span>
                  </div>
                  {#if me?.mfa_enabled}
                    <p class="dim mono">RFC 6238 authenticator active. Enter a current 6-digit code only if disabling.</p>
                    <div class="row-inline">
                      <input class="field field-code mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="current MFA code" />
                      <button type="button" class="pf-btn pf-btn-danger mono" disabled={mfaBusy} onclick={disableMfa}>DISABLE</button>
                    </div>
                  {:else if mfaSetup}
                    <div class="mfa-steps mono" aria-label="Setup steps">
                      <span class="is-step-on">1 · SECRET</span>
                      <span class="is-step-on">2 · BACKUP</span>
                      <span class:is-step-on={mfaCode.length === 6}>3 · VERIFY</span>
                    </div>
                    <div class="copy-row">
                      <code class="secret-box mono">{mfaSetup.secret}</code>
                      <button type="button" class="mini-btn mono" onclick={() => void copyText(mfaSetup?.secret ?? "", "TOTP secret", "mfa-sec")}>
                        {copiedKey === "mfa-sec" ? "COPIED ✓" : "COPY"}
                      </button>
                    </div>
                    <div class="url-box mono">{mfaSetup.otpauth_url}</div>
                    <div class="band-head">
                      <span class="tiny-lbl mono">RECOVERY CODES (SHOWN ONCE)</span>
                      <button type="button" class="mini-btn mono" onclick={() => void copyText((mfaSetup?.backup_codes ?? []).join("\n"), "Backup codes", "mfa-codes")}>
                        {copiedKey === "mfa-codes" ? "COPIED ✓" : "COPY ALL"}
                      </button>
                    </div>
                    <div class="codes-grid mono">{#each mfaSetup.backup_codes as c (c)}<span>{c}</span>{/each}</div>
                    <div class="row-inline">
                      <input class="field field-code mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="MFA code" />
                      <button type="button" class="pf-btn pf-btn-accent mono" disabled={mfaBusy || mfaCode.length !== 6} onclick={verifyMfa}>VERIFY</button>
                    </div>
                  {:else}
                    <p class="dim mono">Protect this operator identity with a time-based authenticator factor.</p>
                    <button type="button" class="pf-btn pf-btn-accent mono" disabled={mfaBusy} onclick={setupMfa}>{mfaBusy ? "PREPARING…" : "SET UP TOTP"}</button>
                  {/if}
                  {#if mfaMsg}<div class="inline-msg mono">{mfaMsg}</div>{/if}
                </div>

                <div class="split-col split-sep">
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
                    <label class="check-row mono"><input type="checkbox" bind:checked={revokeOthersOnChange} /> Revoke sessions on change</label>
                    {#if passErr}<div class="inline-err mono" role="alert">{passErr}</div>{/if}
                    {#if passMsg}<div class="inline-ok mono" role="status">{passMsg}</div>{/if}
                    <div class="row-actions">
                      <button type="submit" class="pf-btn pf-btn-accent mono" disabled={passBusy}>{passBusy ? "SAVING…" : "UPDATE PASSWORD"}</button>
                      <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/reset-password")}>RESET LINK</button>
                    </div>
                  </form>
                </div>
              </div>

              <div class="band band-top">
                <div class="band-head">
                  <div>
                    <h3 class="sub-t mono">ACTIVE SESSIONS · {sessions.length}</h3>
                    <span class="tiny-lbl mono">Individual revoke and logout-all are live; revoke-others awaits backend route.</span>
                  </div>
                  <div class="row-actions">
                    <button type="button" class="pf-btn pf-btn-quiet mono" onclick={refreshSession}>REFRESH TOKEN</button>
                    <button type="button" class="pf-btn pf-btn-quiet mono" disabled title="Awaiting backend route POST /v1/auth/sessions/revoke-others">REVOKE OTHERS (UNAVAILABLE)</button>
                    <button
                      type="button"
                      class="pf-btn pf-btn-danger mono"
                      class:is-armed={confirmLogoutAll}
                      onclick={requestLogoutAll}
                    >{confirmLogoutAll ? "CONFIRM LOG OUT ALL?" : "LOG OUT ALL"}</button>
                  </div>
                </div>
                <div class="row-list">
                  {#each sessions as s (s.session_id)}
                    <div class="row-line mono">
                      <span class="ir-main">{parseUA(s.user_agent)}</span>
                      <span class="ir-pill">{s.client_ip}</span>
                      <span class="ir-sub" title={s.user_agent}>{s.user_agent.slice(0, 48)}</span>
                      <span class="ir-ts" title={fmtTs(s.last_active_at)}>{relAge(s.last_active_at)}</span>
                      <button type="button" class="mini-btn is-danger mono" onclick={() => revokeSession(s.session_id)}>REVOKE</button>
                    </div>
                  {:else}
                    <p class="dim mono">No active sessions returned.</p>
                  {/each}
                </div>
              </div>

              <div class="band band-top">
                <div class="band-head">
                  <h3 class="sub-t mono">API KEY VAULT · {keys.length}</h3>
                  <div class="filter-row mono">
                    <input type="search" class="field field-sm mono" bind:value={keyQuery} placeholder="Search label or fp…" aria-label="Search API keys" />
                    <div class="seg-group">
                      <button type="button" class="seg-btn" class:is-active={keyFilter === "all"} onclick={() => (keyFilter = "all")}>ALL ({keys.length})</button>
                      <button type="button" class="seg-btn" class:is-active={keyFilter === "prod"} onclick={() => (keyFilter = "prod")}>PROD ({prodKeyCount})</button>
                      <button type="button" class="seg-btn" class:is-active={keyFilter === "dev"} onclick={() => (keyFilter = "dev")}>DEV ({devKeyCount})</button>
                    </div>
                  </div>
                </div>
                {#if newRawKey}
                  <div class="rawkey-box" role="alert">
                    <span class="mono">SHOWN ONCE — COPY NOW</span>
                    <code class="mono">{newRawKey}</code>
                    <button type="button" class="pf-btn pf-btn-accent mono" onclick={() => void copyText(newRawKey, "API key", "raw-key")}>
                      {copiedKey === "raw-key" ? "COPIED ✓" : "COPY"}
                    </button>
                  </div>
                {/if}
                <div class="row-inline">
                  <input class="field mono" type="text" bind:value={keyLabel} placeholder="New key label" aria-label="key label" />
                  <label class="check-row mono"><input type="checkbox" bind:checked={keyTest} /> DEV / TEST</label>
                  <button type="button" class="pf-btn pf-btn-accent mono" disabled={keyBusy} onclick={createKey}>{keyBusy ? "CREATING…" : "CREATE KEY"}</button>
                </div>
                {#if keyMsg}<div class="inline-msg mono">{keyMsg}</div>{/if}
                <div class="row-list">
                  {#each filteredKeys as k (k.key_id)}
                    {@const exp = expiryBadge(k.expires_at)}
                    <div class="row-line mono">
                      <span class="badge" class:is-amber={k.is_test} class:is-ok={!k.is_test}>{k.is_test ? "DEV" : "PROD"}</span>
                      <span class="ir-main">{k.label}</span>
                      <button type="button" class="kv-copy" onclick={() => void copyText(k.fingerprint, "Fingerprint", `fp-${k.key_id}`)}>
                        {k.fingerprint} <span class="kv-copy-tag">{copiedKey === `fp-${k.key_id}` ? "✓" : "COPY"}</span>
                      </button>
                      <span class="badge" class:is-alert={exp.expired} title={`Expires ${fmtTs(k.expires_at)}`}>{exp.label}</span>
                      <div class="row-actions">
                        <button type="button" class="mini-btn mono" disabled={keyBusy} onclick={() => rotateKey(k.key_id)}>ROTATE</button>
                        <button
                          type="button"
                          class="mini-btn is-danger mono"
                          class:is-armed={armedKeyRevoke === k.key_id}
                          disabled={keyBusy}
                          onclick={() => requestDeleteKey(k.key_id)}
                        >{armedKeyRevoke === k.key_id ? "CONFIRM?" : "REVOKE"}</button>
                      </div>
                    </div>
                  {:else}
                    <p class="dim mono">No matching API keys.</p>
                  {/each}
                </div>
              </div>

              <div class="band band-top">
                <div class="band-head">
                  <h3 class="sub-t mono">AUDIT LOG · {filteredAudit.length}</h3>
                  <div class="filter-row">
                    <input type="search" class="field field-sm mono" bind:value={auditQuery} placeholder="Filter events…" aria-label="Filter audit log" />
                    <ProvChip source={auditLoading ? "sim" : auditProv} />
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
                  <div class="skel w-85"></div>
                {:else if auditErr}
                  <div class="inline-err mono" role="alert">{auditErr}</div>
                {:else if filteredAudit.length === 0}
                  <p class="dim mono">No matching audit entries.</p>
                {:else}
                  <div class="row-list">
                    {#each filteredAudit as row, idx (idx)}
                      <div class="row-line mono">
                        <span class="event-dot" aria-hidden="true"></span>
                        <span class="ir-main">{strField(row, ["action", "event_type"]) || "EVENT"}</span>
                        <span class="ir-ts">{strField(row, ["timestamp", "created_at"]) || "not reported"}</span>
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>

              <details class="band band-top pop-drawer">
                <summary class="sub-t mono clickable">ADVANCED · AGENT PROOF OF POSSESSION (ML-DSA-87)</summary>
                <div class="pop-body">
                  <p class="dim mono">Software key possession verification only; no hardware state is claimed.</p>
                  <div class="three-col">
                    <input class="field mono" type="text" bind:value={popAgent} placeholder="agent id" aria-label="agent id" />
                    <input class="field mono" type="text" bind:value={popEnclave} placeholder="enclave id" aria-label="enclave id" />
                    <input class="field mono" type="text" bind:value={popNonce} placeholder="nonce" aria-label="nonce" />
                  </div>
                  <textarea class="field mono" bind:value={popPubkey} placeholder="ML-DSA-87 public key: 5184 lowercase hex" rows="2" aria-label="public key"></textarea>
                  <textarea class="field mono" bind:value={popSig} placeholder="signature hex over agent:enclave:nonce" rows="2" aria-label="signature"></textarea>
                  <button type="button" class="pf-btn pf-btn-accent mono" disabled={popBusy || popPubkey.length !== 5184} onclick={popAttest}>{popBusy ? "ATTESTING…" : "ATTEST AGENT"}</button>
                  {#if popMsg}<div class="inline-msg mono">{popMsg}</div>{/if}
                </div>
              </details>
            {/if}
          </section>
        {/if}

        <!-- 3 · ACTIVITY -->
        {#if showAllSections || activeSection === "activity"}
          <section id="prof-activity" class="ws-sec op-sec" aria-label="Activity">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">03</span>
                <div>
                  <h2 class="sec-title font-display">ACTIVITY</h2>
                  <span class="dim mono">Your Bazar deals, Agora contracts, sealed receipts, and disputes.</span>
                </div>
              </div>
              <input type="search" class="field field-sm mono" bind:value={activityQuery} placeholder="Search activity…" aria-label="Search activity" />
            </div>

            <div class="sub-tabs mono" role="group" aria-label="Filter activity">
              <button type="button" class="sub-tab" class:is-active={activityTab === "all"} onclick={() => (activityTab = "all")}>ALL</button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "deals"} onclick={() => (activityTab = "deals")}>DEALS <sup>{deals.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "orders"} onclick={() => (activityTab = "orders")}>AGORA <sup>{orders.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "receipts"} onclick={() => (activityTab = "receipts")}>RECEIPTS <sup>{receipts.length}</sup></button>
              <button type="button" class="sub-tab" class:is-active={activityTab === "disputes"} onclick={() => (activityTab = "disputes")}>DISPUTES <sup>{disputes.length}</sup></button>
            </div>

            <div class="split-grid">
              {#if activityTab === "all" || activityTab === "deals"}
                <div class="split-col">
                  <div class="band-head">
                    <h3 class="sub-t mono">⬡ BAZAR DEALS</h3>
                    <ProvChip source={dealsLoading ? "sim" : dealsProv} />
                  </div>
                  {#if !bzSignedIn}
                    <p class="dim mono">No Bazar session active.</p>
                    <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/bazar")}>OPEN BAZAR ↗</button>
                  {:else if dealsLoading}
                    <div class="skel w-70"></div>
                  {:else if dealsErr}
                    <div class="inline-err mono" role="alert">{dealsErr}</div>
                  {:else if filteredDeals.length === 0}
                    <p class="dim mono">No matching deals.</p>
                  {:else}
                    <div class="row-list">
                      {#each filteredDeals as d, i (i)}
                        {@const did = strField(d, ["deal_id", "id"])}
                        <div class="row-line mono">
                          <span class="ir-main">{strField(d, ["title", "listing_title", "deal_id", "id"]) || "Deal"}</span>
                          <span class="badge">{strField(d, ["state", "status"]) || "open"}</span>
                          {#if did}
                            <button type="button" class="kv-copy" onclick={() => void copyText(did, "Deal ID", `deal-${i}`)}>{copiedKey === `deal-${i}` ? "✓" : "ID"}</button>
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go(`/bazar/deal/${encodeURIComponent(did)}`)}>OPEN ↗</button>
                          {/if}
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
                    <ProvChip source={ordersLoading ? "sim" : ordersProv} />
                  </div>
                  {#if ordersLoading}
                    <div class="skel w-70"></div>
                  {:else if ordersErr}
                    <div class="inline-err mono" role="alert">{ordersErr}</div>
                  {:else if filteredOrders.length === 0}
                    <p class="dim mono">No matching contracts.</p>
                    <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/agora")}>OPEN AGORA ↗</button>
                  {:else}
                    <div class="row-list">
                      {#each filteredOrders as o, i (i)}
                        {@const oid = strField(o, ["order_id", "id"])}
                        <div class="row-line mono">
                          <span class="ir-main">{strField(o, ["title", "order_id", "id"]) || "Order"}</span>
                          <span class="badge">{strField(o, ["status", "state"]) || "active"}</span>
                          {#if oid}
                            <button type="button" class="kv-copy" onclick={() => void copyText(oid, "Order ID", `ord-${i}`)}>{copiedKey === `ord-${i}` ? "✓" : "ID"}</button>
                          {/if}
                          <button data-nav type="button" class="mini-btn mono" onclick={() => go("/agora")}>VIEW ↗</button>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "receipts"}
                <div class="split-col">
                  <div class="band-head">
                    <h3 class="sub-t mono">◈ RECEIPTS</h3>
                    <ProvChip source={receiptsLoading ? "sim" : receiptsProv} />
                  </div>
                  {#if receiptsLoading}
                    <div class="skel w-70"></div>
                  {:else if receiptsErr}
                    <div class="inline-err mono" role="alert">{receiptsErr}</div>
                  {:else if filteredReceipts.length === 0}
                    <p class="dim mono">No matching receipts.</p>
                    <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/verify")}>OPEN VERIFY ↗</button>
                  {:else}
                    <div class="row-list">
                      {#each filteredReceipts as rc, i (i)}
                        {@const rid = strField(rc, ["receipt_id", "id", "receipt_number"])}
                        <div class="row-line mono">
                          <span class="ir-main">{rid || "Receipt"}</span>
                          <span class="badge">{strField(rc, ["verdict", "status"]) || "recorded"}</span>
                          {#if rid}
                            <button type="button" class="kv-copy" onclick={() => void copyText(rid, "Receipt ID", `rc-${i}`)}>{copiedKey === `rc-${i}` ? "✓" : "ID"}</button>
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go(`/verify/${encodeURIComponent(rid)}`)}>VERIFY ↗</button>
                          {/if}
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "disputes"}
                <div class="split-col">
                  <div class="band-head">
                    <h3 class="sub-t mono">⚖ DISPUTES</h3>
                    <ProvChip source={disputesLoading ? "sim" : disputesProv} />
                  </div>
                  {#if disputesLoading}
                    <div class="skel w-70"></div>
                  {:else if disputesErr}
                    <div class="inline-err mono" role="alert">{disputesErr}</div>
                  {:else if filteredDisputes.length === 0}
                    <p class="dim mono">No matching disputes.</p>
                  {:else}
                    <div class="row-list">
                      {#each filteredDisputes as dp, i (i)}
                        <div class="row-line mono">
                          <span class="ir-main">{strField(dp, ["title", "dispute_id", "id"]) || "Dispute"}</span>
                          <span class="badge is-amber">{strField(dp, ["status", "state"]) || "open"}</span>
                          <button data-nav type="button" class="mini-btn mono" onclick={() => go("/verdict")}>OPEN ↗</button>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}
            </div>
          </section>
        {/if}

        <!-- 4 · REPUTATION -->
        {#if showAllSections || activeSection === "reputation"}
          <section id="prof-reputation" class="ws-sec op-sec" aria-label="Reputation and standing">
            <div class="sec-head">
              <div class="sec-title-wrap">
                <span class="sec-idx mono">04</span>
                <div>
                  <h2 class="sec-title font-display">REPUTATION & STANDING</h2>
                  <span class="dim mono">Verified counts and live Merkle anchor status.</span>
                </div>
              </div>
              <ProvChip source={merkleLoading ? "sim" : merkleProv === "live" || proofSummaryProv === "live" ? "live" : "mock"} />
            </div>

            <div class="rep-strip mono">
              <div class="rep-col"><span>VERIFIED RECEIPTS</span><strong class:tone-ok={verifiedReceiptsNum !== null} class:is-dim={verifiedReceiptsNum === null}>{verifiedReceiptsCount}</strong></div>
              <div class="rep-col"><span>DISPUTES RECORDED</span><strong class:tone-amber={disputedNum !== null} class:is-dim={disputedNum === null}>{disputedCount}</strong></div>
              <div class="rep-col"><span>MERKLE TREE SIZE</span><strong>{strField(merkleInfo, ["tree_size", "size", "leaf_count", "leaves"]) || "not reported"}</strong></div>
              <div class="rep-col"><span>LEDGER ANCHOR</span><strong class="tone-intel">{strField(merkleInfo, ["anchor_status", "status", "anchored"]) || "not reported"}</strong></div>
            </div>

            <div class="band band-top">
              <div class="band-head">
                <h3 class="sub-t mono">CLEAN RECORD RATIO</h3>
                <span class="state-tag mono">{standingRatioPct !== null ? `${standingRatioPct}% CLEAN` : "AWAITING LIVE COUNTS"}</span>
              </div>
              <div class="ratio-track" aria-hidden="true">
                <div class="ratio-fill" style="width: {standingRatioPct ?? 0}%;"></div>
              </div>
              <span class="tiny-lbl mono">Computed live from verified receipts vs recorded disputes only — never estimated.</span>
            </div>

            {#if merkleErr}<div class="inline-err mono" role="alert">Merkle status: {merkleErr}</div>{/if}
            {#if proofSummaryErr}<div class="inline-err mono" role="alert">Proof summary: {proofSummaryErr}</div>{/if}

            <div class="band band-top">
              <div class="band-head">
                <h3 class="sub-t mono">LEDGER ROOT INSPECTOR</h3>
                <div class="row-actions">
                  {#if currentRoot}
                    <button type="button" class="mini-btn mono" onclick={() => void copyText(currentRoot, "Merkle root", "mroot")}>
                      {copiedKey === "mroot" ? "COPIED ✓" : "COPY ROOT"}
                    </button>
                  {/if}
                  <button type="button" class="mini-btn mono" onclick={() => (showAnchorJson = !showAnchorJson)}>
                    {showAnchorJson ? "HIDE JSON" : "SHOW JSON"}
                  </button>
                </div>
              </div>
              <code class="root-line mono">{currentRoot ? chunkHex(currentRoot) : "No live root returned."}</code>
              {#if showAnchorJson}
                <div class="row-actions">
                  <button type="button" class="mini-btn mono" onclick={() => void copyText(JSON.stringify({ merkleInfo, proofSummary }, null, 2), "Anchor JSON", "ajson")}>
                    {copiedKey === "ajson" ? "COPIED ✓" : "COPY JSON"}
                  </button>
                </div>
                <pre class="json-mini mono">{JSON.stringify({ merkleInfo, proofSummary }, null, 2)}</pre>
              {/if}
            </div>
          </section>
        {/if}

        <!-- 5 · PREFERENCES -->
        {#if showAllSections || activeSection === "preferences"}
          <section id="prof-preferences" class="ws-sec op-sec" aria-label="Preferences">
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

            <div class="prefs-col">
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
                  <div class="pref-name">Theme</div>
                  <div class="pref-sub mono">Deck appearance</div>
                </div>
                <ThemeToggle />
              </div>
              <div class="pref-row">
                <div>
                  <div class="pref-name">Language</div>
                  <div class="pref-sub mono">Interface locale</div>
                </div>
                <select class="field field-sm mono" bind:value={prefs.language} onchange={savePrefs} aria-label="Language">
                  <option value="en">English (en)</option>
                  <option value="ur">Urdu (ur — planned)</option>
                  <option value="ar">Arabic (ar — planned)</option>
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
          </section>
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
                <ProvChip source={bzEngineProv} title="Bazar engine health via /v1/bazar/meta/engine" />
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

  {#if copyToast}
    <div class="float-toast mono" role="status" aria-live="polite">{copyToast}</div>
  {/if}
</main>

<style>
  .pf-shell {
    position: relative;
    min-height: 100vh;
    width: 100%;
    padding: clamp(20px, 3vh, 38px) clamp(16px, 4vw, 48px) 108px;
    color: var(--ink-hi, var(--ink));
    background:
      radial-gradient(circle at 50% 20%, transparent 290px, rgba(103, 232, 249, 0.04) 291px, transparent 292px),
      radial-gradient(circle at 50% 20%, transparent 450px, rgba(168, 85, 247, 0.03) 451px, transparent 452px);
    z-index: 0;
  }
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

  .pf-frame {
    position: relative;
    max-width: 1200px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 0;
    min-width: 0;
  }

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
    padding: 8px 4px 26px;
    background: radial-gradient(420px circle at var(--mx) var(--my), rgba(0, 229, 255, 0.065), transparent 70%);
    min-width: 0;
  }
  .hero-id-block { display: flex; align-items: center; gap: 20px; flex: 1 1 320px; min-width: 0; }
  .avatar-ring-wrap {
    position: relative;
    width: 82px;
    height: 82px;
    flex-shrink: 0;
    display: grid;
    place-items: center;
    transition: transform 0.22s ease;
  }
  .avatar-ring-wrap:hover { transform: scale(1.03); }
  .avatar-ring { width: 100%; height: 100%; overflow: visible; }
  .ar-ticks { fill: none; stroke: rgba(103, 232, 249, 0.24); stroke-width: 1; stroke-dasharray: 1.5 6.8; }
  .ar-bg { fill: none; stroke: rgba(122, 160, 210, 0.16); stroke-width: 4.5; }
  .ar-val {
    fill: none;
    stroke: var(--intel);
    stroke-width: 4.5;
    stroke-linecap: round;
    transition: stroke-dashoffset 0.55s cubic-bezier(0.22, 1, 0.36, 1);
    filter: drop-shadow(0 0 8px rgba(0, 229, 255, 0.42));
  }
  .avatar-core {
    position: absolute;
    width: 56px;
    height: 56px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    font-size: 18px;
    background: linear-gradient(135deg, rgba(0, 229, 255, 0.2), rgba(168, 85, 247, 0.22));
    border: 1px solid rgba(103, 232, 249, 0.45);
  }
  .avatar-dot {
    position: absolute;
    right: 7px;
    bottom: 7px;
    width: 11px;
    height: 11px;
    border-radius: 50%;
    background: var(--amber);
    border: 2px solid rgba(8, 12, 22, 0.96);
  }
  .avatar-dot.is-online { background: var(--ok); }

  .hero-meta { min-width: 0; display: flex; flex-direction: column; gap: 6px; }
  .eyebrow-row { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; font-size: 9px; letter-spacing: 0.18em; color: var(--ink-dim); }
  .presence-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--amber); box-shadow: 0 0 8px rgba(245, 158, 11, 0.5); flex-shrink: 0; }
  .presence-dot.is-online { background: var(--ok); box-shadow: 0 0 8px rgba(34, 197, 94, 0.68); }
  .pf-eyebrow { color: var(--ink-dim); }
  .meta-sep { opacity: 0.35; }
  .grade-txt { font-size: 9px; letter-spacing: 0.16em; font-weight: 600; }
  .mb-dim { color: var(--ink-faint); }
  .pf-title { margin: 0; font-size: clamp(22px, 3vw, 32px); letter-spacing: 0.05em; line-height: 1.1; overflow-wrap: anywhere; }
  .hero-subline { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 10.5px; }
  .copy-chip {
    font: inherit;
    font-size: 9.5px;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(122, 160, 210, 0.05);
    color: var(--ink-dim);
    cursor: pointer;
    transition: border-color 0.16s ease, color 0.16s ease;
  }
  .copy-chip:hover { border-color: var(--acc); color: var(--ink-hi, var(--ink)); }
  .copy-chip.is-accent { color: var(--acc-soft, var(--intel)); border-color: rgba(103, 232, 249, 0.32); }
  .pill-muted { font-size: 9.5px; color: var(--ink-faint); font-style: italic; }

  .method-chips { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 2px; }
  .m-chip { display: inline-flex; align-items: center; gap: 5px; font-size: 8.5px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .m-chip.is-on { color: var(--ink); }
  .mc-dot { width: 5px; height: 5px; border-radius: 50%; background: rgba(122, 160, 210, 0.3); display: inline-block; }
  .m-chip.is-on .mc-dot { background: var(--ok); box-shadow: 0 0 6px rgba(34, 197, 94, 0.55); }
  .hero-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }

  /* Full-Width Sticky Top Underline Tab Bar */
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
    background: rgba(7, 10, 18, 0.82);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    min-width: 0;
  }
  .top-tabs {
    display: flex;
    align-items: center;
    gap: 24px;
    overflow-x: auto;
    scrollbar-width: none;
    min-width: 0;
    flex: 1 1 auto;
  }
  .top-tabs::-webkit-scrollbar { display: none; }
  .top-tab {
    position: relative;
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font: inherit;
    font-size: 10px;
    letter-spacing: 0.16em;
    padding: 14px 2px;
    border: none;
    background: transparent;
    color: var(--ink-faint);
    cursor: pointer;
    white-space: nowrap;
    transition: color 0.18s ease;
  }
  .top-tab sup { font-size: 7.5px; opacity: 0.65; font-variant-numeric: tabular-nums; margin-left: -2px; }
  .top-tab::after {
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
  .top-tab:hover { color: var(--ink); }
  .top-tab.is-active { color: var(--ink-hi, var(--ink)); }
  .top-tab.is-active::after { transform: scaleX(1); }
  .tt-icon { font-size: 11px; color: var(--acc-soft, var(--intel)); opacity: 0.72; }
  .top-tab.is-active .tt-icon { opacity: 1; }

  .all-toggle {
    flex: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 5px 10px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.2);
    background: transparent;
    color: var(--ink-faint);
    cursor: pointer;
    white-space: nowrap;
    transition: border-color 0.18s ease, color 0.18s ease, background 0.18s ease;
  }
  .all-toggle:hover, .all-toggle.is-active { color: var(--ink-hi, var(--ink)); border-color: var(--acc); background: rgba(0, 229, 255, 0.1); }
  .ri-kbd {
    font-family: inherit;
    font-size: 7.5px;
    padding: 1px 4px;
    border-radius: 3px;
    border: 1px solid var(--line-strong, var(--line));
    color: var(--ink-dim);
  }

  /* Open Hairline Telemetry Ribbon */
  .ribbon {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    border-bottom: 1px solid rgba(122, 160, 210, 0.12);
    margin-bottom: 28px;
    min-width: 0;
  }
  .rib-item {
    position: relative;
    text-align: left;
    padding: 16px 18px;
    border: none;
    border-left: 1px solid rgba(122, 160, 210, 0.1);
    background: transparent;
    color: var(--ink);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
    transition: background 0.18s ease;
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
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .rib-item:hover { background: rgba(122, 160, 210, 0.04); }
  .rib-item:hover::after { transform: scaleX(1); }
  .rib-k { font-size: 8.5px; letter-spacing: 0.2em; color: var(--ink-faint); }
  .rib-v { font-size: 20px; color: var(--ink-hi, var(--ink)); font-variant-numeric: tabular-nums; line-height: 1.2; overflow-wrap: anywhere; }
  .rib-sub { font-size: 9px; color: var(--ink-dim); }

  /* Full-Width Workspace */
  .pf-workspace { display: flex; flex-direction: column; gap: 40px; min-width: 0; max-width: 100%; }
  .ws-sec { display: flex; flex-direction: column; gap: 22px; min-width: 0; max-width: 100%; }
  .op-sec { padding-bottom: 12px; }
  .sec-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 14px; border-bottom: 1px solid rgba(122, 160, 210, 0.14); }
  .sec-title-wrap { display: flex; align-items: center; gap: 12px; min-width: 0; }
  .sec-idx {
    font-size: 9.5px;
    padding: 3px 7px;
    border-radius: 4px;
    border: 1px solid rgba(103, 232, 249, 0.32);
    color: var(--acc-soft, var(--intel));
    background: rgba(0, 229, 255, 0.06);
    flex-shrink: 0;
  }
  .sec-title { margin: 0; font-size: 17px; letter-spacing: 0.12em; }
  .sub-t { margin: 0; font-size: 9.5px; letter-spacing: 0.2em; color: var(--ink-dim); }
  .tiny-lbl { font-size: 9.5px; color: var(--ink-faint); line-height: 1.45; }
  .clickable { cursor: pointer; }

  /* Open Unboxed Split Grid & Hairline Bands */
  .split-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 28px 36px; align-items: start; }
  .split-col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .split-sep { border-left: 1px solid rgba(122, 160, 210, 0.12); padding-left: 36px; }
  .band { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
  .band-top { padding-top: 22px; border-top: 1px solid rgba(122, 160, 210, 0.12); }
  .band-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
  .three-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; }
  .inline-banner { padding: 10px 14px; border-left: 2px solid var(--alert); background: rgba(239, 68, 68, 0.06); color: var(--alert); font-size: 11px; }

  /* Shared box class retained for Labs empty state */
  .box {
    padding: 18px 20px;
    border-radius: 10px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    background: rgba(10, 15, 26, 0.56);
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
  }
  .dim { margin: 0; font-size: 11px; color: var(--ink-dim); line-height: 1.5; }
  .is-dim { color: var(--ink-faint); font-style: italic; }

  .skel {
    height: 11px;
    border-radius: 5px;
    background: linear-gradient(90deg, rgba(122, 160, 210, 0.09), rgba(122, 160, 210, 0.18), rgba(122, 160, 210, 0.09));
  }
  .w-45 { width: 45%; }
  .w-60 { width: 60%; }
  .w-70 { width: 70%; }
  .w-85 { width: 85%; }

  /* Open Hairline Key-Value Ledger */
  .kv-ledger { margin: 0; display: grid; grid-template-columns: 126px minmax(0, 1fr); font-size: 11.5px; }
  .kv-ledger dt, .kv-ledger dd {
    margin: 0;
    padding: 9px 0;
    border-bottom: 1px solid rgba(122, 160, 210, 0.09);
    min-width: 0;
    word-break: break-word;
  }
  .kv-ledger dt { font-size: 9px; letter-spacing: 0.14em; color: var(--ink-faint); padding-top: 11px; }
  .kv-ledger dd { color: var(--ink-hi, var(--ink)); }
  .kv-copy {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font: inherit;
    font-size: 10.5px;
    color: var(--ink);
    background: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 1px 6px;
    cursor: pointer;
    transition: border-color 0.15s ease, background 0.15s ease;
  }
  .kv-copy:hover { border-color: rgba(103, 232, 249, 0.45); background: rgba(0, 229, 255, 0.06); }
  .kv-copy-tag { font-size: 8px; letter-spacing: 0.12em; color: var(--acc-soft, var(--intel)); }

  .state-tag { font-size: 8.5px; letter-spacing: 0.15em; color: var(--ink-faint); }
  .state-tag.is-ok { color: var(--ok); }

  .meter-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
  .m-seg { height: 4px; border-radius: 999px; background: rgba(122, 160, 210, 0.16); transition: background 0.25s ease; }
  .m-seg.is-on { background: var(--mc); box-shadow: 0 0 8px rgba(0, 229, 255, 0.2); }

  /* Borderless Hairline Rows */
  .row-list { display: flex; flex-direction: column; min-width: 0; }
  .row-line {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    padding: 11px 6px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.09);
    font-size: 11px;
    min-width: 0;
    transition: background 0.15s ease;
  }
  .row-line:hover { background: rgba(122, 160, 210, 0.035); }
  .row-line.is-done .p-dot { color: var(--ok); }
  .p-dot { color: var(--amber); font-weight: 700; width: 16px; text-align: center; flex-shrink: 0; }
  .p-lbl { flex: 1; min-width: 120px; }
  .done-tag { font-size: 8.5px; letter-spacing: 0.14em; color: var(--ok); }
  .passkey-wrap { padding-top: 8px; }

  /* Activity Sub-tabs */
  .sub-tabs { display: flex; flex-wrap: wrap; gap: 6px 20px; border-bottom: 1px solid rgba(122, 160, 210, 0.1); }
  .sub-tab {
    position: relative;
    font: inherit;
    font-size: 9.5px;
    letter-spacing: 0.15em;
    padding: 8px 2px 10px;
    border: none;
    background: transparent;
    color: var(--ink-faint);
    cursor: pointer;
    transition: color 0.16s ease;
  }
  .sub-tab sup { font-size: 7.5px; opacity: 0.65; margin-left: 2px; font-variant-numeric: tabular-nums; }
  .sub-tab::after {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    bottom: -1px;
    height: 1.5px;
    background: var(--acc);
    transform: scaleX(0);
    transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .sub-tab:hover { color: var(--ink); }
  .sub-tab.is-active { color: var(--ink-hi, var(--ink)); }
  .sub-tab.is-active::after { transform: scaleX(1); }

  /* Controls */
  .pf-btn {
    font-size: 9px;
    letter-spacing: 0.15em;
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.25);
    background: rgba(122, 160, 210, 0.06);
    color: var(--ink-hi, var(--ink));
    cursor: pointer;
    transition: border-color 0.18s ease, background 0.18s ease, transform 0.14s ease, box-shadow 0.18s ease;
  }
  .pf-btn:hover:not(:disabled) { border-color: var(--acc); transform: translateY(-1px); }
  .pf-btn-accent { border-color: var(--acc); background: rgba(0, 229, 255, 0.14); }
  .pf-btn-accent:hover:not(:disabled) { box-shadow: 0 0 16px rgba(0, 229, 255, 0.22); }
  .pf-btn-danger { border-color: rgba(239, 68, 68, 0.45); color: var(--alert); background: rgba(239, 68, 68, 0.06); }
  .pf-btn-danger.is-armed, .mini-btn.is-danger.is-armed {
    background: rgba(239, 68, 68, 0.26);
    border-color: var(--alert);
    color: var(--ink-hi, var(--ink));
  }
  .pf-btn-quiet { background: transparent; color: var(--ink-dim); border-color: rgba(122, 160, 210, 0.18); }
  .pf-btn:disabled { opacity: 0.45; cursor: not-allowed; }

  .mini-btn {
    font-size: 8.5px;
    letter-spacing: 0.13em;
    padding: 4px 9px;
    border-radius: 999px;
    border: 1px solid rgba(103, 232, 249, 0.35);
    background: transparent;
    color: var(--acc-soft, var(--intel));
    cursor: pointer;
    flex-shrink: 0;
    transition: background 0.16s ease, border-color 0.16s ease;
  }
  .mini-btn:hover:not(:disabled) { background: rgba(0, 229, 255, 0.1); border-color: var(--acc); }
  .mini-btn.is-danger { border-color: rgba(239, 68, 68, 0.42); color: var(--alert); }
  .mini-btn:disabled { opacity: 0.45; cursor: not-allowed; }

  .field {
    width: 100%;
    padding: 9px 11px;
    border-radius: 7px;
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(4, 8, 15, 0.72);
    color: var(--ink-hi, var(--ink));
    font-size: 11.5px;
    transition: border-color 0.16s ease;
  }
  .field:focus { border-color: var(--acc); }
  .field-sm { width: auto; min-width: 150px; max-width: 100%; padding: 6px 10px; font-size: 10.5px; }
  .field-code { letter-spacing: 0.28em; text-align: center; font-size: 14px; }
  .form-stack { display: flex; flex-direction: column; gap: 10px; }
  .row-inline { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .row-inline .field { flex: 1; min-width: 150px; }
  .row-actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .check-row { display: inline-flex; gap: 7px; align-items: center; font-size: 10.5px; color: var(--ink-dim); cursor: pointer; }
  .filter-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; min-width: 0; max-width: 100%; }

  .pw-input-wrap { position: relative; display: flex; align-items: center; }
  .pw-input-wrap .field { padding-right: 54px; }
  .pw-eye {
    position: absolute;
    right: 6px;
    font-size: 8px;
    letter-spacing: 0.12em;
    padding: 3px 6px;
    border-radius: 4px;
    border: 1px solid rgba(122, 160, 210, 0.2);
    background: rgba(122, 160, 210, 0.08);
    color: var(--ink-dim);
    cursor: pointer;
  }
  .pw-strength-wrap { display: grid; grid-template-columns: 1fr auto; gap: 10px; align-items: center; }
  .pw-label { font-size: 9.5px; letter-spacing: 0.1em; }
  .pw-rules { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 3px 8px; font-size: 9.5px; color: var(--ink-faint); }
  .pw-rules .is-ok { color: var(--ok); }

  .mfa-steps { display: flex; gap: 8px; font-size: 8.5px; letter-spacing: 0.12em; }
  .mfa-steps span { flex: 1; text-align: center; padding: 5px 6px; border-bottom: 2px solid rgba(122, 160, 210, 0.16); color: var(--ink-faint); }
  .mfa-steps .is-step-on { border-bottom-color: var(--acc); color: var(--acc-soft, var(--intel)); }
  .copy-row { display: flex; gap: 8px; align-items: center; }
  .copy-row .secret-box { flex: 1; }

  .seg-group { display: inline-flex; flex-wrap: wrap; max-width: 100%; border: 1px solid rgba(122, 160, 210, 0.2); border-radius: 7px; overflow: hidden; flex-shrink: 1; }
  .seg-btn {
    font: inherit;
    font-size: 8.5px;
    letter-spacing: 0.11em;
    padding: 5px 10px;
    border: none;
    background: transparent;
    color: var(--ink-dim);
    cursor: pointer;
    transition: background 0.15s ease, color 0.15s ease;
  }
  .seg-btn + .seg-btn { border-left: 1px solid rgba(122, 160, 210, 0.16); }
  .seg-btn.is-active { background: rgba(0, 229, 255, 0.16); color: var(--ink-hi, var(--ink)); }

  .ir-pill { font-size: 9px; padding: 2px 7px; border-radius: 999px; background: rgba(122, 160, 210, 0.08); color: var(--ink-dim); }
  .ir-main { font-weight: 600; color: var(--ink-hi, var(--ink)); min-width: 0; overflow-wrap: anywhere; }
  .ir-sub { flex: 1; color: var(--ink-dim); min-width: 100px; word-break: break-word; font-size: 10px; }
  .ir-ts { color: var(--ink-faint); font-size: 9.5px; margin-left: auto; }
  .event-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--intel); flex-shrink: 0; }
  .scope-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .pop-drawer .pop-body { display: flex; flex-direction: column; gap: 10px; margin-top: 10px; }

  .badge { font-size: 8px; letter-spacing: 0.13em; padding: 2px 8px; border-radius: 999px; border: 1px solid rgba(122, 160, 210, 0.24); color: var(--ink-dim); }
  .badge.is-ok { border-color: rgba(34, 197, 94, 0.45); color: var(--ok); }
  .badge.is-amber { border-color: rgba(245, 158, 11, 0.45); color: var(--amber); }
  .badge.is-alert { border-color: rgba(239, 68, 68, 0.5); color: var(--alert); }

  .secret-box, .url-box, .root-line {
    padding: 10px 12px;
    border-radius: 7px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    background: rgba(4, 7, 13, 0.65);
    font-size: 10.5px;
    word-break: break-all;
    color: var(--acc-soft, var(--intel));
  }
  .codes-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 6px; font-size: 10.5px; }
  .codes-grid span { padding: 5px 8px; border-radius: 5px; border: 1px solid rgba(122, 160, 210, 0.16); text-align: center; }
  .rawkey-box {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    padding: 10px 14px;
    border-radius: 8px;
    border: 1px solid var(--amber);
    background: rgba(245, 158, 11, 0.08);
    font-size: 11px;
  }
  .rawkey-box code { flex: 1; word-break: break-all; color: var(--ink-hi, var(--ink)); }

  .inline-err { font-size: 10.5px; color: var(--alert); }
  .inline-ok { font-size: 10.5px; color: var(--ok); }
  .inline-msg { font-size: 10.5px; color: var(--intel); }

  /* Reputation Open Numeric Strip */
  .rep-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .rep-col { padding: 10px 18px 14px; border-left: 1px solid rgba(122, 160, 210, 0.12); display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .rep-col:first-child { border-left: none; padding-left: 0; }
  .rep-col span { font-size: 8.5px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .rep-col strong { font-size: 22px; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
  .ratio-track { width: 100%; height: 6px; border-radius: 999px; background: rgba(122, 160, 210, 0.12); overflow: hidden; }
  .ratio-fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, var(--intel), var(--ok)); transition: width 0.4s ease; }
  .json-mini { margin: 0; padding: 12px; border-radius: 7px; background: rgba(4, 7, 13, 0.72); border: 1px solid rgba(122, 160, 210, 0.14); font-size: 10px; overflow-x: auto; max-height: 260px; color: var(--ink-dim); }

  /* Preferences Open Settings Ledger */
  .prefs-col { max-width: 720px; display: flex; flex-direction: column; }
  .pref-row { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px 20px; padding: 16px 0; border-bottom: 1px solid rgba(122, 160, 210, 0.1); }
  .pref-name { font-size: 13px; font-weight: 600; color: var(--ink-hi, var(--ink)); }
  .pref-sub { font-size: 9.5px; color: var(--ink-faint); margin-top: 2px; }
  .pref-foot { display: flex; align-items: center; gap: 12px; padding-top: 18px; }
  .switch {
    position: relative;
    width: 44px;
    height: 24px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.3);
    background: rgba(122, 160, 210, 0.14);
    cursor: pointer;
    flex-shrink: 0;
    transition: background 0.2s ease, border-color 0.2s ease;
  }
  .switch span {
    position: absolute;
    top: 3px;
    left: 3px;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: var(--ink-dim);
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), background 0.2s ease;
  }
  .switch.is-on { background: rgba(34, 197, 94, 0.25); border-color: var(--ok); }
  .switch.is-on span { transform: translateX(20px); background: var(--ok); }

  /* Labs — Showcase Gallery & Fluid Interactive Cards */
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
    left: 50%;
    bottom: 22px;
    transform: translateX(-50%);
    z-index: 300;
    padding: 8px 16px;
    border-radius: 999px;
    border: 1px solid rgba(34, 197, 94, 0.55);
    background: rgba(6, 12, 18, 0.94);
    color: var(--ok);
    font-size: 10px;
    letter-spacing: 0.14em;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.5);
    pointer-events: none;
  }

  button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible, summary:focus-visible {
    outline: 2px solid var(--acc);
    outline-offset: 2px;
  }

  @media (max-width: 960px) {
    .mb-hide-md { display: none; }
    .ribbon { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .rib-item:nth-child(4) { border-left: none; padding-left: 4px; }
    .split-grid { grid-template-columns: 1fr; gap: 24px; }
    .split-sep { border-left: none; padding-left: 0; border-top: 1px solid rgba(122, 160, 210, 0.12); padding-top: 22px; }
    .rep-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 0; }
    .rep-col:nth-child(3) { border-left: none; padding-left: 0; }
    .top-tabs { gap: 18px; }
  }
  @media (max-width: 640px) {
    .mb-hide-sm { display: none; }
    .ribbon { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .rib-item:nth-child(odd) { border-left: none; padding-left: 4px; }
    .kv-ledger { grid-template-columns: 1fr; }
    .kv-ledger dt { border-bottom: none; padding-bottom: 0; }
    .kv-ledger dd { padding-top: 2px; }
    .rep-strip { grid-template-columns: 1fr; }
    .rep-col { border-left: none; padding-left: 0; border-bottom: 1px solid rgba(122, 160, 210, 0.09); }
    .pw-rules { grid-template-columns: 1fr; }
    .labs-wrap { grid-template-columns: 1fr; }
    .labs-wrap.is-list .lab-card { flex-direction: column; align-items: stretch; gap: 10px; }
    .labs-wrap.is-list .lc-foot { padding-top: 8px; border-top: 1px solid rgba(122, 160, 210, 0.1); }
  }
  @media (prefers-reduced-motion: reduce) {
    .avatar-ring-wrap, .ar-val, .top-tab, .top-tab::after, .all-toggle, .rib-item, .rib-item::after, .sub-tab, .sub-tab::after, .row-line, .pf-btn, .mini-btn, .copy-chip, .kv-copy, .m-seg, .field, .seg-btn, .item-row, .ratio-fill, .switch, .switch span, .lab-tab, .lab-tab::after, .lab-card, .lc-sheen, .lc-beam, .lc-corner, .lc-orb, .lc-ring, .lc-glyph, .lc-badge, .lc-dot, .lc-name, .lc-route, .lc-launch, .lc-launch i {
      transition: none;
      animation: none;
    }
  }
</style>
