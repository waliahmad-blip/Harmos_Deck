<script lang="ts">
  import { onMount } from "svelte";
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
  const VALID_SECTIONS: readonly SectionId[] = ["identity", "security", "activity", "reputation", "preferences", "labs"];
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

  // Navigation & view state
  let activeSection = $state<SectionId>("identity");
  let showAllSections = $state(false);
  let copyToast = $state("");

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
    return new Date(t * 1000).toISOString().replace("T", " ").slice(0, 16);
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

  function showToast(msg: string): void {
    copyToast = msg;
    setTimeout(() => (copyToast = ""), 1800);
  }

  async function copyText(val: string, label: string): Promise<void> {
    if (!val) return;
    try {
      await navigator.clipboard.writeText(val);
      showToast(`${label} copied.`);
    } catch {
      showToast("Clipboard blocked.");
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

  const postureChecks = $derived([
    { id: "session", label: "Operator Session", done: Boolean(me), action: "Sign in", target: "/auth" },
    { id: "mfa", label: "Two-Factor (TOTP)", done: Boolean(me?.mfa_enabled), action: "Open Security", section: "security" as SectionId },
    { id: "passkey", label: "Passkey Ready", done: passkeySupportedNow, action: "Add Passkey", passkey: true },
    { id: "bazar", label: "Bazar Identity", done: bzSignedIn, action: "Open Bazar", target: "/bazar/enter" },
  ]);
  const postureScore = $derived(
    Math.round((postureChecks.filter((c) => c.done).length / postureChecks.length) * 100),
  );
  const postureOffset = $derived(RING_C * (1 - postureScore / 100));

  const pwStrength = $derived.by(() => {
    const p = newPass;
    if (!p) return { score: 0, label: "Enter password", tone: "var(--ink-faint)" };
    let pts = 0;
    if (p.length >= 8) pts += 1;
    if (p.length >= 12) pts += 1;
    if (/[A-Z]/.test(p) && /[a-z]/.test(p)) pts += 1;
    if (/\d/.test(p) || /[^A-Za-z0-9]/.test(p)) pts += 1;
    if (pts <= 1) return { score: 25, label: "Weak", tone: "var(--alert)" };
    if (pts === 2) return { score: 50, label: "Fair", tone: "var(--amber)" };
    if (pts === 3) return { score: 75, label: "Strong", tone: "var(--intel)" };
    return { score: 100, label: "Very strong", tone: "var(--ok)" };
  });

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
    return auditRows.filter((row) =>
      JSON.stringify(row).toLowerCase().includes(q),
    );
  });

  const filteredDeals = $derived.by(() => {
    const q = activityQuery.trim().toLowerCase();
    return deals.filter((d) => !q || JSON.stringify(d).toLowerCase().includes(q));
  });
  const filteredOrders = $derived.by(() => {
    const q = activityQuery.trim().toLowerCase();
    return orders.filter((o) => !q || JSON.stringify(o).toLowerCase().includes(q));
  });
  const filteredReceipts = $derived.by(() => {
    const q = activityQuery.trim().toLowerCase();
    return receipts.filter((rc) => !q || JSON.stringify(rc).toLowerCase().includes(q));
  });
  const filteredDisputes = $derived.by(() => {
    const q = activityQuery.trim().toLowerCase();
    return disputes.filter((dp) => !q || JSON.stringify(dp).toLowerCase().includes(q));
  });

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

  const verifiedReceiptsCount = $derived.by(() => {
    if (proofSummary) {
      const n = proofSummary.verified_count ?? proofSummary.total_verified ?? proofSummary.total_receipts ?? proofSummary.count;
      if (typeof n === "number" && Number.isFinite(n)) return String(n);
    }
    if (receiptsProv === "live") return String(receipts.length);
    return "not reported";
  });
  const disputedCount = $derived(disputesProv === "live" ? String(disputes.length) : "not reported");
  const liveLabsCount = $derived(LAB_ITEMS.filter((item) => labStatus(item).source === "live").length);
  const currentRoot = $derived(strField(merkleInfo, ["root", "root_hash", "merkle_root"]) || "");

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
      setTimeout(() => (prefsMsg = ""), 2000);
    } catch {
      prefsMsg = "Storage blocked — preferences not saved.";
    }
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
      const raw = await gateway.bazar.dealsInbox(t);
      deals = asList(raw, ["deals", "items"]).slice(0, 20);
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
    await Promise.all([
      loadAll(),
      loadExtras(),
      loadBazarIdentityAndDeals(),
      loadActivity(),
      loadReputation(),
    ]);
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
      await loadAll();
    } catch (e) {
      if (!api.hasToken()) expired = true;
      else err = e instanceof Error ? e.message : "Refresh failed.";
    }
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
  });
</script>

<main class="pf-shell" aria-label="Harmos user profile and Labs console">
  <div class="pf-card hud-panel hud-in spectral-border wipe-in">
    <!-- Hero Identity Console -->
    <header class="pf-hero">
      <div class="hero-id-block">
        <div class="avatar-ring-wrap">
          <svg class="avatar-ring" viewBox="0 0 96 96" aria-hidden="true">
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
        </div>
        <div class="hero-meta">
          <p class="pf-eyebrow mono">OPERATOR CONSOLE · PROFILE &amp; LABS</p>
          <h1 class="pf-title font-display">{displayName}</h1>
          <div class="hero-subline mono">
            <span>@{handle}</span>
            <span class="dot-sep">·</span>
            <span>{email}</span>
            {#if me}
              <button type="button" class="copy-chip mono" onclick={() => void copyText(me?.tenant_id ?? "", "Tenant ID")}>
                ID {me.tenant_id.slice(0, 8)}…
              </button>
            {/if}
          </div>
          <p class="harmos-plain-sub" data-plain-subtitle="1">Manage your identity, security controls, activity, ledger standing, preferences, and Labs modules.</p>
        </div>
      </div>

      <div class="hero-actions">
        <ProvChip source={loading ? "sim" : expired || err ? "mock" : "live"} />
        {#if copyToast}<span class="toast mono">{copyToast}</span>{/if}
        <button type="button" class="pf-btn mono" onclick={() => void refreshAll()}>REFRESH</button>
        <button data-nav type="button" class="pf-btn pf-btn-quiet mono" onclick={() => go("/cockpit")}>← Q-DECK</button>
        {#if me}
          <button type="button" class="pf-btn pf-btn-danger mono" onclick={() => void onSignOut()}>SIGN OUT</button>
        {:else if !loading}
          <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
        {/if}
      </div>
    </header>

    <!-- Live Telemetry KPI Strip -->
    <div class="kpi-strip mono">
      <button type="button" class="kpi" onclick={() => selectSection("identity")}>
        <span class="kpi-k">POSTURE</span>
        <strong class="kpi-v tone-intel">{postureScore}%</strong>
      </button>
      <button type="button" class="kpi" onclick={() => selectSection("security")}>
        <span class="kpi-k">SESSIONS</span>
        <strong class="kpi-v">{sessions.length}</strong>
      </button>
      <button type="button" class="kpi" onclick={() => selectSection("security")}>
        <span class="kpi-k">API KEYS</span>
        <strong class="kpi-v">{keys.length}</strong>
      </button>
      <button type="button" class="kpi" onclick={() => selectSection("reputation")}>
        <span class="kpi-k">RECEIPTS</span>
        <strong class="kpi-v tone-ok">{verifiedReceiptsCount}</strong>
      </button>
      <button type="button" class="kpi" onclick={() => selectSection("labs")}>
        <span class="kpi-k">LABS MODULES</span>
        <strong class="kpi-v tone-amber">{LAB_ITEMS.length} <small>({liveLabsCount} live)</small></strong>
      </button>
    </div>

    <!-- Layout: Interactive Sidebar Rail + Workspace -->
    <div class="pf-body">
      <nav class="pf-rail mono" aria-label="Profile sections">
        {#each [
          ["identity", "◈", "IDENTITY"],
          ["security", "▣", "SECURITY"],
          ["activity", "◊", "ACTIVITY"],
          ["reputation", "⟁", "REPUTATION"],
          ["preferences", "⚙", "PREFERENCES"],
          ["labs", "⊞", "LABS"],
        ] as [id, icon, label] (id)}
          <button
            type="button"
            class="rail-item"
            class:is-active={!showAllSections && activeSection === id}
            onclick={() => selectSection(id as SectionId)}
          >
            <span class="ri-icon" aria-hidden="true">{icon}</span>
            <span>{label}</span>
          </button>
        {/each}
        <button
          type="button"
          class="rail-item rail-toggle"
          class:is-active={showAllSections}
          onclick={() => (showAllSections = !showAllSections)}
        >
          <span class="ri-icon" aria-hidden="true">{showAllSections ? "−" : "+"}</span>
          <span>{showAllSections ? "SINGLE TAB" : "SHOW ALL"}</span>
        </button>
      </nav>

      <div class="pf-workspace">
        <!-- 1 · IDENTITY -->
        {#if showAllSections || activeSection === "identity"}
          <section id="prof-identity" class="ws-sec" aria-label="Identity">
            <div class="sec-head">
              <h2 class="sec-title font-display">IDENTITY</h2>
              <ProvChip source={loading ? "sim" : me ? "live" : bzProfileProv} />
            </div>

            {#if loading}
              <div class="box mono">Loading identity profile…</div>
            {:else if err}
              <div class="box is-err mono" role="alert">{err}</div>
            {/if}

            <div class="two-col">
              <div class="box">
                <h3 class="sub-t mono">ACCOUNT DETAILS</h3>
                {#if expired || !me}
                  <p class="dim mono">Not signed into an operator account yet. Preferences and Labs remain open.</p>
                  <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
                {:else}
                  <dl class="kv-grid mono">
                    <dt>DISPLAY NAME</dt><dd>{displayName}</dd>
                    <dt>HANDLE</dt><dd>@{handle}</dd>
                    <dt>EMAIL</dt><dd>{email}</dd>
                    <dt>ROLE · PLAN</dt><dd class="tone-proof">{me.role} · {me.plan}</dd>
                    <dt>CLEARANCE</dt><dd>{me.clearance}</dd>
                    <dt>AUTH METHOD</dt><dd>{me.auth_method}</dd>
                    <dt>ACCOUNT AGE</dt><dd>{accountAgeLabel(me.created_at)}</dd>
                    {#if me.elevated_clearance}
                      <dt>ELEVATED</dt><dd class="tone-ok">{me.elevated_clearance} · {me.elevation_expires_in_seconds ?? 0}s</dd>
                    {/if}
                  </dl>
                {/if}
                {#if bzProfileErr}
                  <div class="inline-err mono" role="alert">Bazar identity: {bzProfileErr}</div>
                {/if}
              </div>

              <div class="box">
                <div class="box-head">
                  <h3 class="sub-t mono">SIGN-IN POSTURE</h3>
                  <span class="badge mono">{postureScore}%</span>
                </div>
                <div class="posture-list">
                  {#each postureChecks as chk (chk.id)}
                    <div class="posture-row" class:is-done={chk.done}>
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

            <div class="box">
              <div class="box-head">
                <h3 class="sub-t mono">PASSKEY ENROLMENT</h3>
                <button type="button" class="pf-btn mono" onclick={() => (showPasskey = !showPasskey)}>
                  {showPasskey ? "HIDE PASSKEY" : "ADD A PASSKEY"}
                </button>
              </div>
              {#if showPasskey}
                <PasskeySignIn />
              {:else}
                <p class="dim mono">Register or sign in with a WebAuthn browser passkey without leaving this page.</p>
              {/if}
            </div>
          </section>
        {/if}

        <!-- 2 · SECURITY -->
        {#if showAllSections || activeSection === "security"}
          <section id="prof-security" class="ws-sec" aria-label="Security">
            <div class="sec-head">
              <h2 class="sec-title font-display">SECURITY</h2>
              <ProvChip source={loading ? "sim" : expired || err ? "mock" : "live"} />
            </div>

            {#if expired}
              <div class="box">
                <p class="dim mono">Sign in to manage password, MFA, sessions, API keys, and audit logs.</p>
                <div class="row-actions">
                  <button data-nav type="button" class="pf-btn pf-btn-accent mono" onclick={() => go("/auth")}>SIGN IN</button>
                  <button data-nav type="button" class="pf-btn mono" onclick={() => go("/reset-password")}>FORGOT / RESET PASSWORD</button>
                </div>
              </div>
            {:else if loading}
              <div class="box mono">Loading security controls…</div>
            {:else}
              <div class="two-col">
                <div class="box">
                  <h3 class="sub-t mono">TWO-FACTOR · TOTP</h3>
                  {#if me?.mfa_enabled}
                    <span class="badge is-ok mono">MFA ACTIVE · RFC 6238</span>
                    <div class="row-inline">
                      <input class="field mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="current MFA code" />
                      <button type="button" class="pf-btn pf-btn-danger mono" disabled={mfaBusy} onclick={disableMfa}>DISABLE</button>
                    </div>
                  {:else if mfaSetup}
                    <p class="dim mono">Add this secret to your authenticator, then enter the code to activate.</p>
                    <div class="secret-box mono">{mfaSetup.secret}</div>
                    <div class="url-box mono">{mfaSetup.otpauth_url}</div>
                    <div class="codes-grid mono">{#each mfaSetup.backup_codes as c (c)}<span>{c}</span>{/each}</div>
                    <div class="row-inline">
                      <input class="field mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="MFA code" />
                      <button type="button" class="pf-btn pf-btn-accent mono" disabled={mfaBusy || mfaCode.length !== 6} onclick={verifyMfa}>VERIFY</button>
                    </div>
                  {:else}
                    <p class="dim mono">Add a time-based second factor to harden sign-in.</p>
                    <button type="button" class="pf-btn pf-btn-accent mono" disabled={mfaBusy} onclick={setupMfa}>{mfaBusy ? "PREPARING…" : "SET UP TOTP"}</button>
                  {/if}
                  {#if mfaMsg}<div class="inline-msg mono">{mfaMsg}</div>{/if}
                </div>

                <div class="box">
                  <h3 class="sub-t mono">CHANGE PASSWORD</h3>
                  <form class="form-stack" onsubmit={onChangePassword}>
                    <input class="field mono" type="password" bind:value={oldPass} placeholder="Current password" autocomplete="current-password" required />
                    <input class="field mono" type="password" bind:value={newPass} placeholder="New password" autocomplete="new-password" required />
                    <div class="pw-meter" aria-live="polite">
                      <div class="pw-track"><div class="pw-fill" style="width: {pwStrength.score}%; background: {pwStrength.tone};"></div></div>
                      <span class="mono" style="color: {pwStrength.tone};">{pwStrength.label}</span>
                    </div>
                    <input class="field mono" type="password" bind:value={confirmPass} placeholder="Confirm new password" autocomplete="new-password" required />
                    <label class="check-row mono"><input type="checkbox" bind:checked={revokeOthersOnChange} /> Revoke sessions on change</label>
                    {#if passErr}<div class="inline-err mono" role="alert">{passErr}</div>{/if}
                    {#if passMsg}<div class="inline-ok mono" role="status">{passMsg}</div>{/if}
                    <div class="row-actions">
                      <button type="submit" class="pf-btn pf-btn-accent mono" disabled={passBusy}>{passBusy ? "SAVING…" : "UPDATE PASSWORD"}</button>
                      <button data-nav type="button" class="pf-btn mono" onclick={() => go("/reset-password")}>RESET LINK</button>
                    </div>
                  </form>
                </div>
              </div>

              <div class="box">
                <div class="box-head">
                  <h3 class="sub-t mono">ACTIVE SESSIONS · {sessions.length}</h3>
                  <div class="row-actions">
                    <button type="button" class="pf-btn mono" onclick={refreshSession}>REFRESH</button>
                    <button type="button" class="pf-btn mono" disabled title="Awaiting backend route POST /v1/auth/sessions/revoke-others">REVOKE OTHERS (UNAVAILABLE)</button>
                    <button type="button" class="pf-btn pf-btn-danger mono" onclick={logoutAll}>LOG OUT ALL</button>
                  </div>
                </div>
                <div class="list-stack">
                  {#each sessions as s (s.session_id)}
                    <div class="item-row mono">
                      <span class="ir-main">{s.client_ip}</span>
                      <span class="ir-sub">{s.user_agent.slice(0, 54)}</span>
                      <span class="ir-ts">active {fmtTs(s.last_active_at)}</span>
                      <button type="button" class="mini-btn is-danger mono" onclick={() => revokeSession(s.session_id)}>REVOKE</button>
                    </div>
                  {:else}
                    <p class="dim mono">No active sessions returned.</p>
                  {/each}
                </div>
              </div>

              <div class="box">
                <div class="box-head">
                  <h3 class="sub-t mono">API KEY VAULT</h3>
                  <div class="filter-row mono">
                    <input type="search" class="field field-sm mono" bind:value={keyQuery} placeholder="Search keys…" aria-label="Search API keys" />
                    <div class="seg-group">
                      {#each [["all", "ALL"], ["prod", "PROD"], ["dev", "DEV"]] as [f, lbl] (f)}
                        <button type="button" class="seg-btn" class:is-active={keyFilter === f} onclick={() => (keyFilter = f as "all" | "prod" | "dev")}>{lbl}</button>
                      {/each}
                    </div>
                  </div>
                </div>
                {#if newRawKey}
                  <div class="rawkey-box" role="alert">
                    <span class="mono">SHOWN ONCE — COPY NOW</span>
                    <code class="mono">{newRawKey}</code>
                    <button type="button" class="pf-btn mono" onclick={() => void copyText(newRawKey, "API key")}>COPY</button>
                  </div>
                {/if}
                <div class="row-inline">
                  <input class="field mono" type="text" bind:value={keyLabel} placeholder="New key label" aria-label="key label" />
                  <label class="check-row mono"><input type="checkbox" bind:checked={keyTest} /> DEV</label>
                  <button type="button" class="pf-btn pf-btn-accent mono" disabled={keyBusy} onclick={createKey}>{keyBusy ? "CREATING…" : "CREATE KEY"}</button>
                </div>
                {#if keyMsg}<div class="inline-msg mono">{keyMsg}</div>{/if}
                <div class="list-stack">
                  {#each filteredKeys as k (k.key_id)}
                    <div class="item-row mono">
                      <span class="badge" class:is-amber={k.is_test} class:is-ok={!k.is_test}>{k.is_test ? "DEV" : "PROD"}</span>
                      <span class="ir-main">{k.label}</span>
                      <span class="ir-sub">{k.fingerprint}</span>
                      <span class="ir-ts">exp {fmtTs(k.expires_at)}</span>
                      <div class="row-actions">
                        <button type="button" class="mini-btn mono" disabled={keyBusy} onclick={() => rotateKey(k.key_id)}>ROTATE</button>
                        <button type="button" class="mini-btn is-danger mono" disabled={keyBusy} onclick={() => deleteKey(k.key_id)}>REVOKE</button>
                      </div>
                    </div>
                  {:else}
                    <p class="dim mono">No matching API keys.</p>
                  {/each}
                </div>
              </div>

              <div class="box">
                <div class="box-head">
                  <h3 class="sub-t mono">AUDIT LOG ({filteredAudit.length})</h3>
                  <div class="filter-row">
                    <input type="search" class="field field-sm mono" bind:value={auditQuery} placeholder="Filter events…" aria-label="Filter audit log" />
                    <ProvChip source={auditLoading ? "sim" : auditProv} />
                  </div>
                </div>
                <p class="dim mono">Scopes: {permissions.length ? permissions.join(", ") : "none reported"}</p>
                {#if auditLoading}
                  <p class="dim mono">Loading audit events…</p>
                {:else if auditErr}
                  <div class="inline-err mono" role="alert">{auditErr}</div>
                {:else if filteredAudit.length === 0}
                  <p class="dim mono">No matching audit entries.</p>
                {:else}
                  <div class="list-stack">
                    {#each filteredAudit as row, idx (idx)}
                      <div class="item-row mono">
                        <span class="ir-main">{strField(row, ["action", "event_type"]) || "EVENT"}</span>
                        <span class="ir-ts">{strField(row, ["timestamp", "created_at"]) || "not reported"}</span>
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>

              <details class="box">
                <summary class="sub-t mono clickable">ADVANCED · AGENT PROOF OF POSSESSION (ML-DSA-87)</summary>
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
              </details>
            {/if}
          </section>
        {/if}

        <!-- 3 · ACTIVITY -->
        {#if showAllSections || activeSection === "activity"}
          <section id="prof-activity" class="ws-sec" aria-label="Activity">
            <div class="sec-head">
              <h2 class="sec-title font-display">ACTIVITY</h2>
              <div class="filter-row">
                <input type="search" class="field field-sm mono" bind:value={activityQuery} placeholder="Search activity…" aria-label="Search activity" />
                <div class="seg-group mono">
                  {#each [["all", "ALL"], ["deals", "DEALS"], ["orders", "AGORA"], ["receipts", "RECEIPTS"], ["disputes", "DISPUTES"]] as [t, lbl] (t)}
                    <button type="button" class="seg-btn" class:is-active={activityTab === t} onclick={() => (activityTab = t as ActivityTab)}>{lbl}</button>
                  {/each}
                </div>
              </div>
            </div>

            <div class="two-col">
              {#if activityTab === "all" || activityTab === "deals"}
                <div class="box">
                  <div class="box-head">
                    <h3 class="sub-t mono">BAZAR DEALS</h3>
                    <ProvChip source={dealsLoading ? "sim" : dealsProv} />
                  </div>
                  {#if !bzSignedIn}
                    <p class="dim mono">No Bazar session active.</p>
                    <button data-nav type="button" class="pf-btn mono" onclick={() => go("/bazar")}>OPEN BAZAR</button>
                  {:else if dealsLoading}
                    <p class="dim mono">Loading deals…</p>
                  {:else if dealsErr}
                    <div class="inline-err mono" role="alert">{dealsErr}</div>
                  {:else if filteredDeals.length === 0}
                    <p class="dim mono">No matching deals.</p>
                  {:else}
                    <div class="list-stack">
                      {#each filteredDeals as d, i (i)}
                        {@const did = strField(d, ["deal_id", "id"])}
                        <div class="item-row mono">
                          <span class="ir-main">{strField(d, ["title", "listing_title", "deal_id", "id"]) || "Deal"}</span>
                          <span class="badge">{strField(d, ["state", "status"]) || "open"}</span>
                          {#if did}
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go(`/bazar/deal/${encodeURIComponent(did)}`)}>OPEN</button>
                          {/if}
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "orders"}
                <div class="box">
                  <div class="box-head">
                    <h3 class="sub-t mono">AGORA CONTRACTS</h3>
                    <ProvChip source={ordersLoading ? "sim" : ordersProv} />
                  </div>
                  {#if ordersLoading}
                    <p class="dim mono">Loading contracts…</p>
                  {:else if ordersErr}
                    <div class="inline-err mono" role="alert">{ordersErr}</div>
                  {:else if filteredOrders.length === 0}
                    <p class="dim mono">No matching contracts.</p>
                    <button data-nav type="button" class="pf-btn mono" onclick={() => go("/agora")}>OPEN AGORA</button>
                  {:else}
                    <div class="list-stack">
                      {#each filteredOrders as o, i (i)}
                        <div class="item-row mono">
                          <span class="ir-main">{strField(o, ["title", "order_id", "id"]) || "Order"}</span>
                          <span class="badge">{strField(o, ["status", "state"]) || "active"}</span>
                          <button data-nav type="button" class="mini-btn mono" onclick={() => go("/agora")}>VIEW</button>
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "receipts"}
                <div class="box">
                  <div class="box-head">
                    <h3 class="sub-t mono">RECEIPTS</h3>
                    <ProvChip source={receiptsLoading ? "sim" : receiptsProv} />
                  </div>
                  {#if receiptsLoading}
                    <p class="dim mono">Loading receipts…</p>
                  {:else if receiptsErr}
                    <div class="inline-err mono" role="alert">{receiptsErr}</div>
                  {:else if filteredReceipts.length === 0}
                    <p class="dim mono">No matching receipts.</p>
                    <button data-nav type="button" class="pf-btn mono" onclick={() => go("/verify")}>OPEN VERIFY</button>
                  {:else}
                    <div class="list-stack">
                      {#each filteredReceipts as rc, i (i)}
                        {@const rid = strField(rc, ["receipt_id", "id", "receipt_number"])}
                        <div class="item-row mono">
                          <span class="ir-main">{rid || "Receipt"}</span>
                          <span class="badge">{strField(rc, ["verdict", "status"]) || "recorded"}</span>
                          {#if rid}
                            <button data-nav type="button" class="mini-btn mono" onclick={() => go(`/verify/${encodeURIComponent(rid)}`)}>VERIFY</button>
                          {/if}
                        </div>
                      {/each}
                    </div>
                  {/if}
                </div>
              {/if}

              {#if activityTab === "all" || activityTab === "disputes"}
                <div class="box">
                  <div class="box-head">
                    <h3 class="sub-t mono">DISPUTES</h3>
                    <ProvChip source={disputesLoading ? "sim" : disputesProv} />
                  </div>
                  {#if disputesLoading}
                    <p class="dim mono">Loading disputes…</p>
                  {:else if disputesErr}
                    <div class="inline-err mono" role="alert">{disputesErr}</div>
                  {:else if filteredDisputes.length === 0}
                    <p class="dim mono">No matching disputes.</p>
                  {:else}
                    <div class="list-stack">
                      {#each filteredDisputes as dp, i (i)}
                        <div class="item-row mono">
                          <span class="ir-main">{strField(dp, ["title", "dispute_id", "id"]) || "Dispute"}</span>
                          <span class="badge">{strField(dp, ["status", "state"]) || "open"}</span>
                          <button data-nav type="button" class="mini-btn mono" onclick={() => go("/verdict")}>OPEN</button>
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
          <section id="prof-reputation" class="ws-sec" aria-label="Reputation and standing">
            <div class="sec-head">
              <h2 class="sec-title font-display">REPUTATION &amp; STANDING</h2>
              <ProvChip source={merkleLoading ? "sim" : merkleProv === "live" || proofSummaryProv === "live" ? "live" : "mock"} />
            </div>

            <div class="rep-grid mono">
              <div class="rep-tile"><span>VERIFIED RECEIPTS</span><strong class="tone-ok">{verifiedReceiptsCount}</strong></div>
              <div class="rep-tile"><span>DISPUTES RECORDED</span><strong class="tone-amber">{disputedCount}</strong></div>
              <div class="rep-tile"><span>MERKLE TREE SIZE</span><strong>{strField(merkleInfo, ["tree_size", "size", "leaf_count", "leaves"]) || "not reported"}</strong></div>
              <div class="rep-tile"><span>LEDGER ANCHOR</span><strong class="tone-intel">{strField(merkleInfo, ["anchor_status", "status", "anchored"]) || "not reported"}</strong></div>
            </div>

            {#if merkleErr}<div class="inline-err mono" role="alert">Merkle status: {merkleErr}</div>{/if}
            {#if proofSummaryErr}<div class="inline-err mono" role="alert">Proof summary: {proofSummaryErr}</div>{/if}

            <div class="box">
              <div class="box-head">
                <h3 class="sub-t mono">LEDGER ROOT INSPECTOR</h3>
                <div class="row-actions">
                  {#if currentRoot}
                    <button type="button" class="mini-btn mono" onclick={() => void copyText(currentRoot, "Merkle root")}>COPY ROOT</button>
                  {/if}
                  <button type="button" class="mini-btn mono" onclick={() => (showAnchorJson = !showAnchorJson)}>
                    {showAnchorJson ? "HIDE JSON" : "SHOW JSON"}
                  </button>
                </div>
              </div>
              <code class="root-line mono">{currentRoot || "No live root returned."}</code>
              {#if showAnchorJson}
                <pre class="json-mini mono">{JSON.stringify({ merkleInfo, proofSummary }, null, 2)}</pre>
              {/if}
            </div>
          </section>
        {/if}

        <!-- 5 · PREFERENCES -->
        {#if showAllSections || activeSection === "preferences"}
          <section id="prof-preferences" class="ws-sec" aria-label="Preferences">
            <div class="sec-head">
              <h2 class="sec-title font-display">PREFERENCES</h2>
              <ProvChip source="sim" title="Saved locally in this browser" />
            </div>

            <div class="two-col">
              <div class="box">
                <div class="pref-item">
                  <div>
                    <div class="pref-name">Notifications</div>
                    <div class="pref-sub mono">In-browser alert badges</div>
                  </div>
                  <button type="button" class="switch" class:is-on={prefs.notifications} role="switch" aria-checked={prefs.notifications} aria-label="Toggle notifications" onclick={() => { prefs.notifications = !prefs.notifications; savePrefs(); }}>
                    <span></span>
                  </button>
                </div>
                <div class="pref-item">
                  <div>
                    <div class="pref-name">Voice Auto-Read</div>
                    <div class="pref-sub mono">Presenter reads replies aloud</div>
                  </div>
                  <button type="button" class="switch" class:is-on={prefs.voiceAutoRead} role="switch" aria-checked={prefs.voiceAutoRead} aria-label="Toggle voice auto-read" onclick={() => { prefs.voiceAutoRead = !prefs.voiceAutoRead; savePrefs(); }}>
                    <span></span>
                  </button>
                </div>
                <div class="pref-item">
                  <div>
                    <div class="pref-name">Theme</div>
                    <div class="pref-sub mono">Deck appearance</div>
                  </div>
                  <ThemeToggle />
                </div>
              </div>

              <div class="box">
                <label class="pref-stack">
                  <span class="sub-t mono">LANGUAGE</span>
                  <select class="field mono" bind:value={prefs.language} onchange={savePrefs}>
                    <option value="en">English (en)</option>
                    <option value="ur">Urdu (ur — planned)</option>
                    <option value="ar">Arabic (ar — planned)</option>
                  </select>
                </label>
                <div class="pref-stack">
                  <span class="sub-t mono">SPEECH RATE</span>
                  <div class="seg-group mono">
                    {#each ["0.9", "1.0", "1.15", "1.3"] as rate (rate)}
                      <button type="button" class="seg-btn" class:is-active={prefs.voiceRate === rate} onclick={() => { prefs.voiceRate = rate; savePrefs(); }}>{rate}×</button>
                    {/each}
                  </div>
                </div>
                {#if prefsMsg}<div class="inline-ok mono" role="status">{prefsMsg}</div>{/if}
              </div>
            </div>
          </section>
        {/if}

        <!-- 6 · LABS / OPERATOR CONSOLE -->
        {#if showAllSections || activeSection === "labs"}
          <section id="prof-labs" class="ws-sec" aria-label="Labs and Operator console">
            <div class="sec-head">
              <div>
                <h2 class="sec-title font-display">LABS · <span class="spectral-text">OPERATOR CONSOLE</span></h2>
                <span class="dim mono">All secondary surfaces moved out of primary nav; deep links stay intact.</span>
              </div>
              <div class="filter-row">
                <span class="engine-chip mono" class:is-live={bzEngineProv === "live"}>Engine: {bzEngineStatus}</span>
                <ProvChip source={bzEngineProv} title="Bazar engine health via /v1/bazar/meta/engine" />
              </div>
            </div>

            <div class="labs-toolbar mono">
              <input type="search" class="field lab-search mono" bind:value={labQuery} placeholder="Search Labs modules, routes, or descriptions…" aria-label="Search Labs modules" />
              <div class="seg-group">
                {#each [["all", "ALL"], ["live", "LIVE"], ["sim", "BETA · SIM"]] as [st, lbl] (st)}
                  <button type="button" class="seg-btn" class:is-active={labStatusFilter === st} onclick={() => (labStatusFilter = st as "all" | "live" | "sim")}>{lbl}</button>
                {/each}
              </div>
              <div class="seg-group">
                <button type="button" class="seg-btn" class:is-active={labView === "grid"} onclick={() => (labView = "grid")}>GRID</button>
                <button type="button" class="seg-btn" class:is-active={labView === "list"} onclick={() => (labView = "list")}>LIST</button>
              </div>
            </div>

            <div class="cat-pills mono">
              <button type="button" class="cat-pill" class:is-active={labGroup === "all"} onclick={() => (labGroup = "all")}>ALL ({LAB_ITEMS.length})</button>
              {#each LAB_GROUPS as g (g)}
                <button type="button" class="cat-pill" class:is-active={labGroup === g} onclick={() => (labGroup = g)}>
                  {g.toUpperCase()} ({LAB_ITEMS.filter((i) => i.group === g).length})
                </button>
              {/each}
            </div>

            {#if filteredLabs.length === 0}
              <div class="box mono dim">No Labs modules match your filter.</div>
            {:else}
              <div class="labs-wrap" class:is-list={labView === "list"}>
                {#each filteredLabs as item (item.id)}
                  {@const st = labStatus(item)}
                  <button data-nav type="button" class="lab-card" style="--la: {item.accent};" onclick={() => go(item.path)}>
                    <div class="lc-icon" aria-hidden="true">{item.icon}</div>
                    <div class="lc-body">
                      <div class="lc-top">
                        <span class="lc-name font-display">{item.name}</span>
                        <span class="lc-badge mono" class:is-live={st.source === "live"}>{st.badge}</span>
                      </div>
                      <p class="lc-desc">{item.desc}</p>
                      <span class="lc-meta mono">#{item.path} · {item.group}</span>
                    </div>
                  </button>
                {/each}
              </div>
            {/if}
          </section>
        {/if}
      </div>
    </div>

    <footer class="pf-foot mono">
      <span>USPTO #63/915,788 · HARMOS</span>
      <span>PROFILE &amp; LABS CONSOLE</span>
    </footer>
  </div>
</main>

<style>
  .pf-shell {
    position: relative;
    min-height: 100vh;
    width: 100%;
    padding: clamp(18px, 2.8vh, 32px) clamp(14px, 3.2vw, 38px) 96px;
    color: var(--ink-hi, var(--ink));
    background:
      radial-gradient(circle at 50% 28%, transparent 290px, rgba(103, 232, 249, 0.045) 291px, transparent 292px),
      radial-gradient(circle at 50% 28%, transparent 440px, rgba(168, 85, 247, 0.035) 441px, transparent 442px),
      linear-gradient(rgba(103, 232, 249, 0.03), rgba(103, 232, 249, 0.03)) 50% 0 / 1px 100% no-repeat;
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
      radial-gradient(38% 30% at 18% 20%, rgba(0, 229, 255, 0.13), transparent 70%),
      radial-gradient(34% 28% at 84% 24%, rgba(168, 85, 247, 0.11), transparent 70%),
      radial-gradient(40% 32% at 50% 95%, rgba(34, 197, 94, 0.08), transparent 70%);
  }
  .pf-shell::after {
    content: "";
    position: fixed;
    left: -20%;
    right: -20%;
    bottom: -6%;
    height: 42vh;
    z-index: -1;
    pointer-events: none;
    background:
      linear-gradient(rgba(0, 229, 255, 0.05) 1px, transparent 1px) 0 0 / 48px 48px,
      linear-gradient(90deg, rgba(0, 229, 255, 0.05) 1px, transparent 1px) 0 0 / 48px 48px;
    transform: perspective(500px) rotateX(62deg);
    transform-origin: center bottom;
    opacity: 0.42;
  }

  .pf-card {
    max-width: 1220px;
    margin: 0 auto;
    padding: clamp(16px, 2.8vw, 28px);
    border-radius: 14px;
    background: linear-gradient(180deg, rgba(10, 14, 24, 0.88), rgba(6, 9, 16, 0.93));
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    display: flex;
    flex-direction: column;
    gap: 18px;
  }

  /* Hero */
  .pf-hero {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--line);
  }
  .hero-id-block { display: flex; align-items: center; gap: 16px; flex: 1; min-width: 260px; }
  .avatar-ring-wrap { position: relative; width: 84px; height: 84px; flex-shrink: 0; display: grid; place-items: center; }
  .avatar-ring { width: 100%; height: 100%; }
  .ar-bg { fill: none; stroke: rgba(122, 160, 210, 0.2); stroke-width: 5; }
  .ar-val { fill: none; stroke: var(--intel); stroke-width: 5; stroke-linecap: round; transition: stroke-dashoffset 0.5s ease; }
  .avatar-core {
    position: absolute;
    width: 62px;
    height: 62px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    font-size: 20px;
    background: linear-gradient(135deg, rgba(0, 229, 255, 0.2), rgba(168, 85, 247, 0.22));
    border: 1px solid rgba(103, 232, 249, 0.45);
  }
  .hero-meta { min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .pf-eyebrow { margin: 0; font-size: 9px; letter-spacing: 0.22em; color: var(--ink-faint); }
  .pf-title { margin: 0; font-size: clamp(20px, 2.8vw, 28px); letter-spacing: 0.06em; }
  .hero-subline { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 11px; color: var(--ink-dim); word-break: break-word; }
  .dot-sep { opacity: 0.45; }
  .copy-chip {
    font-size: 9.5px;
    padding: 2px 7px;
    border-radius: 4px;
    border: 1px solid var(--line-strong, var(--line));
    background: rgba(122, 160, 210, 0.08);
    color: var(--acc-soft, var(--intel));
    cursor: pointer;
  }
  .hero-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .toast { font-size: 10px; color: var(--ok); }

  /* KPI Strip */
  .kpi-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; }
  .kpi {
    text-align: left;
    padding: 11px 14px;
    border-radius: 9px;
    border: 1px solid var(--line);
    background: rgba(122, 160, 210, 0.045);
    color: var(--ink);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    gap: 2px;
    transition: border-color 0.2s ease, transform 0.16s ease;
  }
  .kpi:hover { border-color: rgba(103, 232, 249, 0.45); transform: translateY(-1px); }
  .kpi-k { font-size: 8.5px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .kpi-v { font-size: 18px; color: var(--ink-hi, var(--ink)); font-variant-numeric: tabular-nums; }
  .kpi-v small { font-size: 10px; color: var(--ink-dim); }

  /* Body layout */
  .pf-body { display: grid; grid-template-columns: 196px minmax(0, 1fr); gap: 18px; align-items: start; }
  .pf-rail {
    position: sticky;
    top: 20px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    padding: 10px;
    border-radius: 10px;
    border: 1px solid var(--line);
    background: rgba(8, 12, 22, 0.72);
  }
  .rail-item {
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 9px 11px;
    border-radius: 7px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink-dim);
    font-size: 10px;
    letter-spacing: 0.16em;
    cursor: pointer;
    text-align: left;
    transition: background 0.16s ease, border-color 0.16s ease, color 0.16s ease;
  }
  .rail-item:hover { color: var(--ink-hi, var(--ink)); background: rgba(122, 160, 210, 0.08); }
  .rail-item.is-active {
    color: var(--ink-hi, var(--ink));
    border-color: rgba(0, 229, 255, 0.48);
    background: rgba(0, 229, 255, 0.12);
  }
  .rail-toggle { margin-top: 6px; border-top: 1px solid var(--line); border-radius: 0 0 7px 7px; }
  .ri-icon { width: 14px; text-align: center; color: var(--acc-soft, var(--intel)); }

  .pf-workspace { display: flex; flex-direction: column; gap: 20px; min-width: 0; }
  .ws-sec { display: flex; flex-direction: column; gap: 14px; }
  .sec-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
  .sec-title { margin: 0; font-size: 16px; letter-spacing: 0.12em; }
  .sub-t { margin: 0; font-size: 9.5px; letter-spacing: 0.18em; color: var(--ink-faint); }
  .clickable { cursor: pointer; }

  .two-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 12px; }
  .three-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; }
  .box {
    padding: 15px;
    border-radius: 10px;
    border: 1px solid var(--line);
    background: rgba(10, 15, 26, 0.65);
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-width: 0;
  }
  .box.is-err { border-color: rgba(239, 68, 68, 0.55); color: var(--alert); }
  .box-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; }
  .dim { margin: 0; font-size: 11px; color: var(--ink-dim); line-height: 1.5; }

  .kv-grid { margin: 0; display: grid; grid-template-columns: 120px 1fr; gap: 6px 10px; font-size: 11px; }
  .kv-grid dt { color: var(--ink-faint); letter-spacing: 0.1em; }
  .kv-grid dd { margin: 0; word-break: break-word; }

  .posture-list { display: flex; flex-direction: column; gap: 7px; }
  .posture-row {
    display: flex;
    align-items: center;
    gap: 9px;
    padding: 8px 10px;
    border-radius: 7px;
    border: 1px solid var(--line);
    background: rgba(122, 160, 210, 0.04);
    font-size: 11.5px;
  }
  .posture-row.is-done { border-color: rgba(34, 197, 94, 0.35); }
  .p-dot { color: var(--amber); font-weight: 700; width: 16px; text-align: center; }
  .posture-row.is-done .p-dot { color: var(--ok); }
  .p-lbl { flex: 1; }
  .done-tag { font-size: 9px; letter-spacing: 0.14em; color: var(--ok); }

  /* Controls */
  .pf-btn {
    font-size: 9.5px;
    letter-spacing: 0.15em;
    padding: 6px 12px;
    border-radius: 6px;
    border: 1px solid var(--line-strong, var(--line));
    background: rgba(122, 160, 210, 0.08);
    color: var(--ink-hi, var(--ink));
    cursor: pointer;
    transition: border-color 0.18s ease, background 0.18s ease, transform 0.14s ease;
  }
  .pf-btn:hover:not(:disabled) { border-color: var(--acc); transform: translateY(-1px); }
  .pf-btn-accent { border-color: var(--acc); background: rgba(0, 229, 255, 0.16); }
  .pf-btn-danger { border-color: rgba(239, 68, 68, 0.55); color: var(--alert); background: rgba(239, 68, 68, 0.08); }
  .pf-btn-quiet { background: transparent; color: var(--ink-dim); }
  .pf-btn:disabled { opacity: 0.45; cursor: not-allowed; }

  .mini-btn {
    font-size: 9px;
    letter-spacing: 0.14em;
    padding: 4px 8px;
    border-radius: 5px;
    border: 1px solid rgba(103, 232, 249, 0.45);
    background: transparent;
    color: var(--acc-soft, var(--intel));
    cursor: pointer;
    flex-shrink: 0;
  }
  .mini-btn.is-danger { border-color: rgba(239, 68, 68, 0.5); color: var(--alert); }
  .mini-btn:disabled { opacity: 0.45; cursor: not-allowed; }

  .field {
    width: 100%;
    padding: 8px 10px;
    border-radius: 6px;
    border: 1px solid var(--line-strong, var(--line));
    background: rgba(4, 8, 15, 0.82);
    color: var(--ink-hi, var(--ink));
    font-size: 11.5px;
  }
  .field-sm { width: auto; min-width: 150px; padding: 5px 9px; font-size: 10.5px; }
  .form-stack { display: flex; flex-direction: column; gap: 8px; }
  .row-inline { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .row-inline .field { flex: 1; min-width: 150px; }
  .row-actions { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .check-row { display: inline-flex; gap: 6px; align-items: center; font-size: 10.5px; color: var(--ink-dim); }
  .filter-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }

  .pw-meter { display: flex; align-items: center; gap: 10px; font-size: 10px; }
  .pw-track { flex: 1; height: 6px; border-radius: 999px; background: rgba(122, 160, 210, 0.16); overflow: hidden; }
  .pw-fill { height: 100%; border-radius: 999px; transition: width 0.25s ease; }

  .seg-group { display: inline-flex; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; flex-shrink: 0; }
  .seg-btn {
    font: inherit;
    font-size: 9px;
    letter-spacing: 0.12em;
    padding: 5px 9px;
    border: none;
    background: transparent;
    color: var(--ink-dim);
    cursor: pointer;
  }
  .seg-btn + .seg-btn { border-left: 1px solid var(--line); }
  .seg-btn.is-active { background: rgba(0, 229, 255, 0.18); color: var(--ink-hi, var(--ink)); }

  .list-stack { display: flex; flex-direction: column; gap: 6px; }
  .item-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    border-radius: 7px;
    border: 1px solid var(--line);
    background: rgba(122, 160, 210, 0.035);
    font-size: 10.5px;
  }
  .ir-main { font-weight: 600; color: var(--ink-hi, var(--ink)); }
  .ir-sub { flex: 1; color: var(--ink-dim); min-width: 120px; word-break: break-word; }
  .ir-ts { color: var(--ink-faint); font-size: 9.5px; }

  .badge {
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 2px 7px;
    border-radius: 4px;
    border: 1px solid var(--line-strong, var(--line));
    color: var(--ink-dim);
  }
  .badge.is-ok { border-color: rgba(34, 197, 94, 0.5); color: var(--ok); }
  .badge.is-amber { border-color: rgba(245, 158, 11, 0.5); color: var(--amber); }

  .secret-box, .url-box, .root-line {
    padding: 8px 10px;
    border-radius: 6px;
    border: 1px solid var(--line);
    background: rgba(4, 7, 13, 0.85);
    font-size: 10.5px;
    word-break: break-all;
    color: var(--acc-soft, var(--intel));
  }
  .codes-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 6px; font-size: 10.5px; }
  .codes-grid span { padding: 5px 8px; border-radius: 5px; border: 1px solid var(--line); text-align: center; }
  .rawkey-box {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    padding: 10px 12px;
    border-radius: 8px;
    border: 1px solid var(--amber);
    background: rgba(245, 158, 11, 0.1);
    font-size: 11px;
  }
  .rawkey-box code { flex: 1; word-break: break-all; color: var(--ink-hi, var(--ink)); }

  .inline-err { font-size: 10.5px; color: var(--alert); }
  .inline-ok { font-size: 10.5px; color: var(--ok); }
  .inline-msg { font-size: 10.5px; color: var(--intel); }

  /* Reputation */
  .rep-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; }
  .rep-tile {
    padding: 14px;
    border-radius: 9px;
    border: 1px solid var(--line);
    background: rgba(122, 160, 210, 0.045);
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .rep-tile span { font-size: 8.5px; letter-spacing: 0.16em; color: var(--ink-faint); }
  .rep-tile strong { font-size: 20px; word-break: break-word; }
  .json-mini { margin: 0; padding: 10px; border-radius: 6px; background: rgba(4, 7, 13, 0.85); border: 1px solid var(--line); font-size: 10px; overflow-x: auto; max-height: 260px; color: var(--ink-dim); }

  /* Preferences */
  .pref-item { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 6px 0; border-bottom: 1px solid rgba(122, 160, 210, 0.1); }
  .pref-item:last-child { border-bottom: none; }
  .pref-name { font-size: 12.5px; font-weight: 600; }
  .pref-sub { font-size: 9.5px; color: var(--ink-faint); }
  .pref-stack { display: flex; flex-direction: column; gap: 6px; }
  .switch {
    position: relative;
    width: 44px;
    height: 24px;
    border-radius: 999px;
    border: 1px solid var(--line-strong, var(--line));
    background: rgba(122, 160, 210, 0.18);
    cursor: pointer;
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
    transition: transform 0.2s ease, background 0.2s ease;
  }
  .switch.is-on { background: rgba(34, 197, 94, 0.25); border-color: var(--ok); }
  .switch.is-on span { transform: translateX(20px); background: var(--ok); }

  /* Labs */
  .engine-chip { font-size: 9.5px; padding: 4px 9px; border-radius: 999px; border: 1px solid var(--line); color: var(--ink-dim); }
  .engine-chip.is-live { color: var(--ok); border-color: rgba(34, 197, 94, 0.45); }
  .labs-toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .lab-search { flex: 1; min-width: 210px; }
  .cat-pills { display: flex; flex-wrap: wrap; gap: 6px; }
  .cat-pill {
    font: inherit;
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 5px 10px;
    border-radius: 999px;
    border: 1px solid var(--line);
    background: transparent;
    color: var(--ink-dim);
    cursor: pointer;
  }
  .cat-pill.is-active { border-color: var(--acc); background: rgba(0, 229, 255, 0.14); color: var(--ink-hi, var(--ink)); }

  .labs-wrap { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 10px; }
  .labs-wrap.is-list { grid-template-columns: 1fr; }
  .lab-card {
    text-align: left;
    display: flex;
    gap: 12px;
    align-items: flex-start;
    padding: 13px;
    border-radius: 10px;
    border: 1px solid var(--line);
    border-top: 2px solid var(--la);
    background: linear-gradient(180deg, rgba(14, 20, 34, 0.72), rgba(8, 12, 22, 0.8));
    color: var(--ink);
    cursor: pointer;
    transition: border-color 0.2s ease, transform 0.18s ease, box-shadow 0.2s ease;
  }
  .lab-card:hover, .lab-card:focus-visible {
    border-color: var(--la);
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    outline: none;
  }
  .lc-icon {
    width: 34px;
    height: 34px;
    border-radius: 8px;
    display: grid;
    place-items: center;
    font-size: 16px;
    color: var(--la);
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(122, 160, 210, 0.06);
    flex-shrink: 0;
  }
  .lc-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
  .lc-top { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
  .lc-name { font-size: 12px; letter-spacing: 0.08em; color: var(--ink-hi, var(--ink)); }
  .lc-badge {
    font-size: 8px;
    letter-spacing: 0.12em;
    padding: 2px 6px;
    border-radius: 4px;
    border: 1px solid rgba(245, 158, 11, 0.5);
    color: var(--amber);
    flex-shrink: 0;
  }
  .lc-badge.is-live { border-color: rgba(34, 197, 94, 0.5); color: var(--ok); }
  .lc-desc { margin: 0; font-size: 11px; line-height: 1.45; color: var(--ink-dim); }
  .lc-meta { font-size: 9px; color: var(--ink-faint); }

  .tone-intel { color: var(--intel); }
  .tone-ok { color: var(--ok); }
  .tone-amber { color: var(--amber); }
  .tone-proof { color: var(--proof, var(--harmos)); }

  .pf-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    padding-top: 12px;
    border-top: 1px solid var(--line);
    font-size: 9px;
    letter-spacing: 0.2em;
    color: var(--ink-faint);
  }

  @media (max-width: 960px) {
    .pf-body { grid-template-columns: 1fr; }
    .pf-rail { position: static; flex-direction: row; flex-wrap: wrap; }
    .rail-toggle { margin-top: 0; border-top: 1px solid transparent; border-radius: 7px; }
  }
  @media (max-width: 560px) {
    .kv-grid { grid-template-columns: 1fr; }
  }
  button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible, summary:focus-visible {
    outline: 2px solid var(--acc);
    outline-offset: 2px;
  }
  @media (prefers-reduced-motion: reduce) {
    .ar-val, .kpi, .rail-item, .pf-btn, .pw-fill, .switch, .switch span, .lab-card { transition: none; animation: none; }
  }
</style>
