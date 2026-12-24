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

  const LAB_GROUPS: LabEntry["group"][] = [
    "Governance & Defense",
    "Infrastructure & Security",
    "Operations & Economy",
    "Workbench & Proofs",
  ];

  const LAB_ITEMS: LabEntry[] = [
    { id: "synod", name: "Synod", path: "/synod", statKey: "synod", group: "Governance & Defense", desc: "Three-agent review council, quorum rules, and veto log." },
    { id: "oracle", name: "Oracle", path: "/oracle", statKey: "oracle", group: "Governance & Defense", desc: "Policy engine, thresholds, and simulated evaluation traces." },
    { id: "sentinel", name: "Sentinel", path: "/sentinel", statKey: "sentinel", group: "Governance & Defense", desc: "Threat monitoring, alerts, watchdogs, and account holds." },
    { id: "verdict", name: "Verdict", path: "/verdict", statKey: "verdict", group: "Governance & Defense", desc: "Dispute rulings, appeals, evidence pools, and precedents." },

    { id: "genesis", name: "Genesis", path: "/genesis", statKey: "genesis", group: "Infrastructure & Security", desc: "Process-isolated agent runtime (WASM runtime IN BUILD)." },
    { id: "citadel", name: "Citadel", path: "/citadel", statKey: "citadel", group: "Infrastructure & Security", desc: "Software key vault (hardware custody & PUF IN BUILD)." },
    { id: "conduit", name: "Conduit", path: "/conduit", statKey: "conduit", group: "Infrastructure & Security", desc: "Service routing, transport policy, and traffic monitors." },
    { id: "custodian", name: "Custodian", path: "/custodian", statKey: "custodian", group: "Infrastructure & Security", desc: "Escrow holds, settlements, ledger statements, and payouts." },

    { id: "machina", name: "Machina", path: "/machina", statKey: "machina", group: "Operations & Economy", desc: "Compute metering, runtime quotas, and execution telemetry." },
    { id: "stamp", name: "Stamp", path: "/stamp", statKey: "stamp", group: "Operations & Economy", desc: "Asset certificates, provenance records (PUF binding IN BUILD)." },
    { id: "fleet", name: "Fleet", path: "/fleet", statKey: "fleet", group: "Operations & Economy", desc: "Node health, rollouts, scheduling, and kill switches." },
    { id: "herald", name: "Herald", path: "/herald", statKey: "herald", group: "Operations & Economy", desc: "Alerts, published notices, and verification broadcasts." },
    { id: "marketplace", name: "Marketplace Admin", path: "/marketplace", group: "Operations & Economy", desc: "Operator administration for marketplace lanes and queues." },

    { id: "studio", name: "Studio", path: "/studio", group: "Workbench & Proofs", desc: "Agent builder, draft rule previews, and test runs." },
    { id: "explorer", name: "Explorer", path: "/explorer", group: "Workbench & Proofs", desc: "Receipt and event ledger explorer." },
    { id: "trees", name: "Trees", path: "/trees", group: "Workbench & Proofs", desc: "Merkle tree list, consistency checks, and inclusion paths." },
    { id: "forge", name: "Proof Forge", path: "/forge", group: "Workbench & Proofs", desc: "Local SHA-512 digest and batch Merkle proof builder." },
    { id: "proofcheck", name: "Proof Check", path: "/proofcheck", group: "Workbench & Proofs", desc: "Direct receipt number lookup and revocation status check." },
    { id: "ask", name: "Ask", path: "/ask", group: "Workbench & Proofs", desc: "Public sourced question and answer surface." },
    { id: "watchtower", name: "Watchtower", path: "/watchtower", group: "Workbench & Proofs", desc: "Public Ask watches and appeal records." },
    { id: "codex", name: "Codex", path: "/codex", group: "Workbench & Proofs", desc: "Platform reference guide and architecture handbook." },
    { id: "cockpit", name: "Q-Deck", path: "/cockpit", statKey: "realm", group: "Workbench & Proofs", desc: "Operator command deck and live telemetry rails." },
    { id: "waitlist", name: "Waitlist", path: "/waitlist", group: "Workbench & Proofs", desc: "Early access request form." },
    { id: "modules", name: "Full Module Index", path: "/modules", group: "Workbench & Proofs", desc: "Classic searchable directory table (kept for deep links)." },
  ];

  // Identity & Security state
  let activeSection = $state<SectionId>("identity");
  let me = $state<Me | null>(null);
  let bzProfile = $state<Any | null>(null);
  let bzProfileProv = $state<ProvSource>("mock");
  let bzProfileErr = $state("");
  let bzEngineStatus = $state("not reported");
  let bzEngineProv = $state<ProvSource>("mock");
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
  let showPasskey = $state(false);
  let bzSignedIn = $state(false);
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
  let newRawKey = $state("");
  let keyBusy = $state(false);
  let keyMsg = $state("");

  // Agent PoP attestation (advanced security)
  let popAgent = $state("");
  let popEnclave = $state("");
  let popNonce = $state("");
  let popPubkey = $state("");
  let popSig = $state("");
  let popMsg = $state("");
  let popBusy = $state(false);

  // Activity state (Bazar deals, Agora orders, receipts, disputes)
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

  // Reputation / Standing (gateway.conclave.merkleStatus + gateway.proof.summary)
  let merkleInfo = $state<Any | null>(null);
  let merkleLoading = $state(false);
  let merkleErr = $state("");
  let merkleProv = $state<ProvSource>("mock");

  let proofSummary = $state<Any | null>(null);
  let proofSummaryErr = $state("");
  let proofSummaryProv = $state<ProvSource>("mock");

  // Local Preferences
  let prefs = $state<Prefs>({ ...DEFAULT_PREFS });
  let prefsMsg = $state("");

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
    if (typeof createdAt !== "number" || !Number.isFinite(createdAt) || createdAt <= 0) {
      return "not reported";
    }
    const ms = createdAt > 1e12 ? createdAt : createdAt * 1000;
    const days = Math.max(0, Math.floor((Date.now() - ms) / 86400000));
    return days === 0 ? "today" : `${days}d`;
  }

  const displayName = $derived(
    strField(me as unknown as Any, ["display_name", "name"]) ||
      strField(bzProfile, ["display_name", "name", "handle"]) ||
      (me?.tenant_id ? `Operator ${me.tenant_id.slice(0, 8)}` : "Guest Visitor"),
  );
  const handle = $derived(
    strField(me as unknown as Any, ["handle", "username"]) ||
      strField(bzProfile, ["handle", "username"]) ||
      (me ? me.tenant_id : "not signed in"),
  );
  const email = $derived(
    strField(me as unknown as Any, ["email"]) ||
      strField(bzProfile, ["email"]) ||
      "not reported",
  );
  const avatarInitials = $derived(
    displayName
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() ?? "")
      .join("") || "OP",
  );
  const signInMethods = $derived.by(() => {
    const methods: string[] = [];
    if (me?.auth_method) methods.push(me.auth_method);
    if (me?.mfa_enabled) methods.push("TOTP MFA");
    if (passkeySupportedNow) methods.push("Passkey ready");
    if (bzSignedIn) methods.push("Bazar OTP");
    return methods.length > 0 ? methods.join(" · ") : "none active";
  });

  const verifiedReceiptsCount = $derived.by(() => {
    const ps = proofSummary;
    if (ps) {
      const n = ps.verified_count ?? ps.total_verified ?? ps.total_receipts ?? ps.count;
      if (typeof n === "number" && Number.isFinite(n)) return String(n);
    }
    if (receiptsProv === "live") return String(receipts.length);
    return "not reported";
  });
  const disputedCount = $derived(disputesProv === "live" ? String(disputes.length) : "not reported");

  function labStatus(entry: LabEntry): { source: ProvSource; badge: string } {
    const hasStat = entry.statKey ? Boolean((liveStats as Record<string, unknown>)[entry.statKey]) : false;
    if (hasStat) return { source: "live", badge: "LIVE" };
    if (link.gatewayUp) return { source: "sim", badge: "BETA · SIM" };
    return { source: "mock", badge: "BETA · SIM" };
  }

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
    } catch {
      prefsMsg = "Storage blocked — preferences not saved.";
    }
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
      auditRows = asList(a, ["events", "logs", "items"]).slice(0, 20);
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
      deals = asList(raw, ["deals", "items"]).slice(0, 12);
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
      const raw = await gateway.agora.orders();
      orders = asList(raw, ["orders", "items"]).slice(0, 12);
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
      const raw = await gateway.conclave.receipts();
      receipts = asList(raw, ["receipts", "items"]).slice(0, 12);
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
      const raw = await gateway.verdict.disputes();
      disputes = asList(raw, ["disputes", "items"]).slice(0, 12);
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
      // Calls gateway.conclave.merkleStatus() (/v1/merkle/status) on the gateway seam.
      const raw = await gateway.conclave.merkleStatus();
      merkleInfo = asObj(raw);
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
      const raw = await gateway.proof.summary();
      proofSummary = asObj(raw);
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

  const VALID_SECTIONS: readonly SectionId[] = ["identity", "security", "activity", "reputation", "preferences", "labs"];

  function applyQuerySection(): void {
    const q = route.raw.split("?")[1] ?? "";
    const sec = new URLSearchParams(q).get("section");
    if (sec && (VALID_SECTIONS as readonly string[]).includes(sec)) {
      activeSection = sec as SectionId;
      queueMicrotask(() => {
        document.getElementById(`prof-${sec}`)?.scrollIntoView?.({ behavior: "smooth", block: "start" });
      });
    }
  }

  function jumpTo(sec: SectionId): void {
    activeSection = sec;
    go(`/profile?section=${sec}`);
    document.getElementById(`prof-${sec}`)?.scrollIntoView?.({ behavior: "smooth", block: "start" });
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

  async function copyRaw(): Promise<void> {
    try {
      await navigator.clipboard.writeText(newRawKey);
      keyMsg = "Copied.";
    } catch {
      keyMsg = "Clipboard blocked — select and copy manually.";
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

<main class="op-page" aria-label="Harmos user profile and Labs console">
  <div class="op-card hud-panel hud-in spectral-border wipe-in">
    <div class="op-head">
      <div>
        <h1 class="font-display">
          PROFILE & <span class="spectral-text">LABS</span>
          <ProvChip source={loading ? "sim" : expired || err ? "mock" : "live"} />
        </h1>
        <p class="harmos-plain-sub" data-plain-subtitle="1">Your account, security controls, activity, standing, preferences, and operator Labs tools in one place.</p>
      </div>
      <div class="head-btns">
        <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => void refreshAll()}>REFRESH</button>
        <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/cockpit")}>← Q-DECK</button>
      </div>
    </div>

    <nav class="prof-tabs mono" aria-label="Profile sections">
      {#each [
        ["identity", "IDENTITY"],
        ["security", "SECURITY"],
        ["activity", "ACTIVITY"],
        ["reputation", "REPUTATION"],
        ["preferences", "PREFERENCES"],
        ["labs", "LABS"],
      ] as [id, label] (id)}
        <button
          type="button"
          class="prof-tab"
          class:is-active={activeSection === id}
          onclick={() => jumpTo(id as SectionId)}
        >{label}</button>
      {/each}
    </nav>

    <!-- 1 · IDENTITY -->
    <section id="prof-identity" class="op-section" aria-label="Identity">
      <div class="sec-head">
        <h2 class="op-title mono">IDENTITY</h2>
        <ProvChip source={loading ? "sim" : me ? "live" : bzProfileProv} />
      </div>

      <div class="id-banner">
        <div class="id-avatar font-display" aria-hidden="true">{avatarInitials}</div>
        <div class="id-meta">
          <div class="id-name">{displayName}</div>
          <div class="id-sub mono">@{handle} · {email}</div>
        </div>
        {#if !me && !loading}
          <button data-nav class="btn-ghost proof btn-sm" type="button" onclick={() => go("/auth")}>SIGN IN</button>
        {:else if me}
          <button type="button" class="btn-ghost btn-sm" onclick={() => void onSignOut()}>SIGN OUT</button>
        {/if}
      </div>

      {#if loading}
        <p class="op-loading mono">Loading identity profile…</p>
      {:else if err}
        <div class="op-err mono" role="alert">{err}</div>
      {:else if expired}
        <p class="op-empty mono">Not signed into an operator account yet. Preferences and Labs remain accessible below.</p>
      {:else if me}
        <div class="op-kv mono"><span>DISPLAY NAME</span><b>{displayName}</b></div>
        <div class="op-kv mono"><span>HANDLE</span><b>{handle}</b></div>
        <div class="op-kv mono"><span>EMAIL</span><b>{email}</b></div>
        <div class="op-kv mono"><span>TENANT</span><b>{me.tenant_id}</b></div>
        <div class="op-kv mono"><span>ROLE / PLAN</span><b class="text-proof">{me.role} · {me.plan}</b></div>
        <div class="op-kv mono"><span>CLEARANCE</span><b>{me.clearance}</b></div>
        <div class="op-kv mono"><span>SIGN-IN METHODS</span><b>{signInMethods}</b></div>
        <div class="op-kv mono"><span>ACCOUNT AGE</span><b>{accountAgeLabel(me.created_at)}</b></div>
        {#if me.elevated_clearance}
          <div class="op-kv mono"><span>ELEVATED</span><b class="text-proof">{me.elevated_clearance} · {me.elevation_expires_in_seconds ?? 0}s</b></div>
        {/if}
      {/if}

      {#if bzProfileErr}
        <div class="op-err mono" role="alert">Bazar identity: {bzProfileErr}</div>
      {/if}

      <div class="sub-box">
        <div class="sub-box-head">
          <span class="mono sub-label">PASSKEY</span>
          <button type="button" class="btn-ghost btn-sm" onclick={() => (showPasskey = !showPasskey)}>
            {showPasskey ? "HIDE PASSKEY" : "ADD A PASSKEY"}
          </button>
        </div>
        {#if showPasskey}
          <PasskeySignIn />
        {:else}
          <p class="mono text-faint">Add or use a browser passkey without leaving your profile.</p>
        {/if}
      </div>
    </section>

    <!-- 2 · SECURITY -->
    <section id="prof-security" class="op-section" aria-label="Security">
      <div class="sec-head">
        <h2 class="op-title mono">SECURITY</h2>
        <ProvChip source={loading ? "sim" : expired || err ? "mock" : "live"} />
      </div>

      {#if expired}
        <div class="op-expired" role="alert">
          <p class="mono text-dim">Sign in to manage password, passkeys, sessions, API keys, MFA, and audit logs.</p>
          <div class="op-actions">
            <button data-nav class="btn-ghost proof btn-sm" type="button" onclick={() => go("/auth")}>SIGN IN</button>
            <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/reset-password")}>FORGOT / RESET PASSWORD</button>
          </div>
        </div>
      {:else if loading}
        <p class="op-loading mono">Loading security state…</p>
      {:else}
        <div class="sec-grid">
          <div class="sub-box">
            <h3 class="sub-title mono">TWO-FACTOR · TOTP</h3>
            {#if me?.mfa_enabled}
              <div class="op-badge on mono">MFA ACTIVE · RFC 6238</div>
              <div class="op-row">
                <input class="field mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="current MFA code" />
                <button class="btn-ghost btn-sm op-danger" type="button" disabled={mfaBusy} onclick={disableMfa}>DISABLE</button>
              </div>
            {:else if mfaSetup}
              <p class="mono text-dim">Add this secret to your authenticator (6 digits · 30s), then verify.</p>
              <div class="op-secret mono">{mfaSetup.secret}</div>
              <div class="op-url mono">{mfaSetup.otpauth_url}</div>
              <p class="mono text-faint">Recovery codes (shown once):</p>
              <div class="op-codes mono">{#each mfaSetup.backup_codes as c (c)}<span>{c}</span>{/each}</div>
              <div class="op-row">
                <input class="field mono" type="text" bind:value={mfaCode} placeholder="000000" maxlength="6" inputmode="numeric" aria-label="MFA code" />
                <button class="btn-ghost proof btn-sm" type="button" disabled={mfaBusy || mfaCode.length !== 6} onclick={verifyMfa}>VERIFY + ACTIVATE</button>
              </div>
            {:else}
              <p class="mono text-faint">MFA is not enabled on this account.</p>
              <button class="btn-ghost proof btn-sm" type="button" disabled={mfaBusy} onclick={setupMfa}>{mfaBusy ? "PREPARING…" : "SET UP TOTP"}</button>
            {/if}
            {#if mfaMsg}<div class="op-msg mono">{mfaMsg}</div>{/if}
          </div>

          <div class="sub-box">
            <h3 class="sub-title mono">CHANGE PASSWORD</h3>
            <form class="op-form" onsubmit={onChangePassword}>
              <input class="field mono" type="password" bind:value={oldPass} placeholder="Current password" autocomplete="current-password" required />
              <input class="field mono" type="password" bind:value={newPass} placeholder="New password" autocomplete="new-password" required />
              <input class="field mono" type="password" bind:value={confirmPass} placeholder="Confirm new password" autocomplete="new-password" required />
              <label class="mono op-check"><input type="checkbox" bind:checked={revokeOthersOnChange} /> Revoke sessions on change</label>
              {#if passErr}<div class="op-err mono" role="alert">{passErr}</div>{/if}
              {#if passMsg}<div class="op-ok mono" role="status">{passMsg}</div>{/if}
              <div class="op-actions">
                <button type="submit" class="btn-primary btn-sm" disabled={passBusy}>{passBusy ? "SAVING…" : "UPDATE PASSWORD"}</button>
                <button data-nav type="button" class="btn-ghost btn-sm" onclick={() => go("/reset-password")}>RESET LINK</button>
              </div>
            </form>
          </div>
        </div>

        <div class="sub-box">
          <div class="sub-box-head">
            <h3 class="sub-title mono">ACTIVE SESSIONS · {sessions.length}</h3>
            <div class="op-actions">
              <button class="btn-ghost btn-sm" type="button" onclick={refreshSession}>REFRESH</button>
              <button
                class="btn-ghost btn-sm"
                type="button"
                disabled
                title="Awaiting backend route POST /v1/auth/sessions/revoke-others"
              >REVOKE OTHERS (UNAVAILABLE)</button>
              <button class="btn-ghost btn-sm op-danger" type="button" onclick={logoutAll}>LOG OUT ALL</button>
            </div>
          </div>
          <p class="mono text-faint">Individual revoke and Log out all are live; “Revoke others” waits on POST /v1/auth/sessions/revoke-others.</p>
          <div class="op-list">
            {#each sessions as s (s.session_id)}
              <div class="op-sess mono">
                <span>{s.client_ip}</span>
                <span class="op-sess-ua">{s.user_agent.slice(0, 48)}</span>
                <span class="op-sess-ts">active {fmtTs(s.last_active_at)}</span>
                <button class="btn-ghost btn-sm op-danger" type="button" onclick={() => revokeSession(s.session_id)}>REVOKE</button>
              </div>
            {:else}
              <div class="op-empty mono">No active sessions returned.</div>
            {/each}
          </div>
        </div>

        <div class="sub-box">
          <h3 class="sub-title mono">API KEY VAULT</h3>
          {#if newRawKey}
            <div class="op-rawkey" role="alert">
              <span class="mono text-faint">SHOWN ONCE — STORE IT NOW</span>
              <code class="mono">{newRawKey}</code>
              <button class="btn-ghost btn-sm" type="button" onclick={copyRaw}>COPY</button>
            </div>
          {/if}
          <div class="op-row">
            <input class="field mono" type="text" bind:value={keyLabel} placeholder="key label" aria-label="key label" />
            <label class="op-check mono"><input type="checkbox" bind:checked={keyTest} /> DEV / TEST KEY</label>
            <button class="btn-ghost proof btn-sm" type="button" disabled={keyBusy} onclick={createKey}>{keyBusy ? "CREATING…" : "CREATE KEY"}</button>
          </div>
          {#if keyMsg}<div class="op-msg mono">{keyMsg}</div>{/if}
          <div class="op-list">
            {#each keys as k (k.key_id)}
              <div class="op-key mono">
                <span class="op-key-class" class:dev={k.is_test} class:prod={!k.is_test}>{k.is_test ? "DEV" : "PROD"}</span>
                <span class="op-key-label">{k.label}</span>
                <span class="op-key-fp">{k.fingerprint}</span>
                <span class="op-key-exp">exp {fmtTs(k.expires_at)}</span>
                <span class="op-key-ops">
                  <button class="btn-ghost btn-sm" type="button" disabled={keyBusy} onclick={() => rotateKey(k.key_id)}>ROTATE</button>
                  <button class="btn-ghost btn-sm op-danger" type="button" disabled={keyBusy} onclick={() => deleteKey(k.key_id)}>REVOKE</button>
                </span>
              </div>
            {:else}
              <div class="op-empty mono">No API keys yet.</div>
            {/each}
          </div>
          {#if keys.some((k) => k.is_test)}
            <div class="op-devwarn mono" role="alert">DEV KEYS PRESENT — test class only.</div>
          {/if}
        </div>

        <div class="sub-box">
          <div class="sub-box-head">
            <h3 class="sub-title mono">RECENT AUDIT LOG ({auditRows.length})</h3>
            <ProvChip source={auditLoading ? "sim" : auditProv} />
          </div>
          <div class="op-kv mono"><span>SCOPES</span><b>{permissions.length ? permissions.join(", ") : "none reported"}</b></div>
          {#if auditLoading}
            <p class="op-loading mono">Loading audit events…</p>
          {:else if auditErr}
            <div class="op-err mono" role="alert">{auditErr}</div>
          {:else if auditRows.length === 0}
            <p class="mono text-faint">No audit entries returned.</p>
          {:else}
            <ul class="op-audit mono">
              {#each auditRows as row, idx (idx)}
                <li>{strField(row, ["action", "event_type"]) || "EVENT"} · {strField(row, ["timestamp", "created_at"]) || "not reported"}</li>
              {/each}
            </ul>
          {/if}
        </div>

        <details class="sub-box">
          <summary class="sub-title mono">ADVANCED · AGENT PROOF OF POSSESSION (ML-DSA-87)</summary>
          <p class="mono text-faint">Register an agent public key and signature over agent:enclave:nonce. Software key possession only; no hardware state is claimed.</p>
          <div class="op-grid">
            <input class="field mono" type="text" bind:value={popAgent} placeholder="agent id" aria-label="agent id" />
            <input class="field mono" type="text" bind:value={popEnclave} placeholder="enclave id" aria-label="enclave id" />
            <input class="field mono" type="text" bind:value={popNonce} placeholder="nonce" aria-label="nonce" />
          </div>
          <textarea class="field mono" bind:value={popPubkey} placeholder="ML-DSA-87 public key: 5184 lowercase hex" rows="2" aria-label="public key"></textarea>
          <textarea class="field mono" bind:value={popSig} placeholder="signature hex over agent:enclave:nonce" rows="2" aria-label="signature"></textarea>
          <button class="btn-ghost proof btn-sm" type="button" disabled={popBusy || popPubkey.length !== 5184} onclick={popAttest}>{popBusy ? "ATTESTING…" : "ATTEST AGENT"}</button>
          {#if popMsg}<div class="op-msg mono">{popMsg}</div>{/if}
        </details>
      {/if}
    </section>

    <!-- 3 · ACTIVITY -->
    <section id="prof-activity" class="op-section" aria-label="Activity">
      <div class="sec-head">
        <h2 class="op-title mono">ACTIVITY</h2>
        <span class="mono sec-hint">Deals, agent contracts, receipts (linked to Verify), and disputes</span>
      </div>

      <div class="act-grid">
        <div class="sub-box">
          <div class="sub-box-head">
            <h3 class="sub-title mono">MY DEALS (BAZAR)</h3>
            <ProvChip source={dealsLoading ? "sim" : dealsProv} />
          </div>
          {#if !bzSignedIn}
            <p class="op-empty mono">No Bazar session active.</p>
            <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/bazar")}>OPEN BAZAR</button>
          {:else if dealsLoading}
            <p class="op-loading mono">Loading deals…</p>
          {:else if dealsErr}
            <div class="op-err mono" role="alert">{dealsErr}</div>
          {:else if deals.length === 0}
            <p class="op-empty mono">No deals returned.</p>
          {:else}
            <ul class="act-list mono">
              {#each deals as d, i (i)}
                {@const did = strField(d, ["deal_id", "id"])}
                <li>
                  <span>{strField(d, ["title", "listing_title", "deal_id", "id"]) || "Deal"} · {strField(d, ["state", "status"]) || "open"}</span>
                  {#if did}
                    <button data-nav class="mini-link" type="button" onclick={() => go(`/bazar/deal/${encodeURIComponent(did)}`)}>OPEN</button>
                  {/if}
                </li>
              {/each}
            </ul>
          {/if}
        </div>

        <div class="sub-box">
          <div class="sub-box-head">
            <h3 class="sub-title mono">AGENT CONTRACTS (AGORA)</h3>
            <ProvChip source={ordersLoading ? "sim" : ordersProv} />
          </div>
          {#if ordersLoading}
            <p class="op-loading mono">Loading contracts…</p>
          {:else if ordersErr}
            <div class="op-err mono" role="alert">{ordersErr}</div>
          {:else if orders.length === 0}
            <p class="op-empty mono">No Agora contracts returned.</p>
            <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/agora")}>OPEN AGORA</button>
          {:else}
            <ul class="act-list mono">
              {#each orders as o, i (i)}
                <li>
                  <span>{strField(o, ["title", "order_id", "id"]) || "Order"} · {strField(o, ["status", "state"]) || "active"}</span>
                  <button data-nav class="mini-link" type="button" onclick={() => go("/agora")}>VIEW</button>
                </li>
              {/each}
            </ul>
          {/if}
        </div>

        <div class="sub-box">
          <div class="sub-box-head">
            <h3 class="sub-title mono">MY RECEIPTS</h3>
            <ProvChip source={receiptsLoading ? "sim" : receiptsProv} />
          </div>
          {#if receiptsLoading}
            <p class="op-loading mono">Loading receipts…</p>
          {:else if receiptsErr}
            <div class="op-err mono" role="alert">{receiptsErr}</div>
          {:else if receipts.length === 0}
            <p class="op-empty mono">No receipts returned.</p>
            <button data-nav class="btn-ghost btn-sm" type="button" onclick={() => go("/verify")}>OPEN VERIFY</button>
          {:else}
            <ul class="act-list mono">
              {#each receipts as rc, i (i)}
                {@const rid = strField(rc, ["receipt_id", "id", "receipt_number"])}
                <li>
                  <span>{rid || "Receipt"} · {strField(rc, ["verdict", "status"]) || "recorded"}</span>
                  {#if rid}
                    <button data-nav class="mini-link" type="button" onclick={() => go(`/verify/${encodeURIComponent(rid)}`)}>VERIFY</button>
                  {/if}
                </li>
              {/each}
            </ul>
          {/if}
        </div>

        <div class="sub-box">
          <div class="sub-box-head">
            <h3 class="sub-title mono">MY DISPUTES</h3>
            <ProvChip source={disputesLoading ? "sim" : disputesProv} />
          </div>
          {#if disputesLoading}
            <p class="op-loading mono">Loading disputes…</p>
          {:else if disputesErr}
            <div class="op-err mono" role="alert">{disputesErr}</div>
          {:else if disputes.length === 0}
            <p class="op-empty mono">No disputes returned.</p>
          {:else}
            <ul class="act-list mono">
              {#each disputes as dp, i (i)}
                <li>
                  <span>{strField(dp, ["title", "dispute_id", "id"]) || "Dispute"} · {strField(dp, ["status", "state"]) || "open"}</span>
                  <button data-nav class="mini-link" type="button" onclick={() => go("/verdict")}>OPEN</button>
                </li>
              {/each}
            </ul>
          {/if}
        </div>
      </div>
    </section>

    <!-- 4 · REPUTATION / STANDING -->
    <section id="prof-reputation" class="op-section" aria-label="Reputation and standing">
      <div class="sec-head">
        <h2 class="op-title mono">REPUTATION & STANDING</h2>
        <ProvChip source={merkleLoading ? "sim" : merkleProv === "live" || proofSummaryProv === "live" ? "live" : "mock"} />
      </div>

      <div class="rep-grid mono">
        <div class="rep-card">
          <span class="rep-k">VERIFIED RECEIPTS</span>
          <strong class="rep-v">{verifiedReceiptsCount}</strong>
        </div>
        <div class="rep-card">
          <span class="rep-k">DISPUTES RECORDED</span>
          <strong class="rep-v">{disputedCount}</strong>
        </div>
        <div class="rep-card">
          <span class="rep-k">MERKLE TREE SIZE</span>
          <strong class="rep-v">{strField(merkleInfo, ["tree_size", "size", "leaf_count", "leaves"]) || "not reported"}</strong>
        </div>
        <div class="rep-card">
          <span class="rep-k">LEDGER ANCHOR</span>
          <strong class="rep-v">{strField(merkleInfo, ["anchor_status", "status", "anchored"]) || "not reported"}</strong>
        </div>
      </div>

      {#if merkleErr}
        <div class="op-err mono" role="alert">Merkle status: {merkleErr}</div>
      {/if}
      {#if proofSummaryErr}
        <div class="op-err mono" role="alert">Proof summary: {proofSummaryErr}</div>
      {/if}
      {#if merkleInfo}
        <div class="op-kv mono">
          <span>CURRENT ROOT</span>
          <b class="mono-break">{strField(merkleInfo, ["root", "root_hash", "merkle_root"]) || "not reported"}</b>
        </div>
      {/if}
    </section>

    <!-- 5 · PREFERENCES -->
    <section id="prof-preferences" class="op-section" aria-label="Preferences">
      <div class="sec-head">
        <h2 class="op-title mono">PREFERENCES</h2>
        <ProvChip source="sim" title="Saved locally in this browser" />
      </div>

      <div class="pref-grid mono">
        <label class="pref-row">
          <span>NOTIFICATIONS</span>
          <input type="checkbox" bind:checked={prefs.notifications} onchange={savePrefs} />
        </label>
        <label class="pref-row">
          <span>LANGUAGE</span>
          <select class="field mono" bind:value={prefs.language} onchange={savePrefs}>
            <option value="en">English (en)</option>
            <option value="ur">Urdu (ur — planned)</option>
            <option value="ar">Arabic (ar — planned)</option>
          </select>
        </label>
        <label class="pref-row">
          <span>VOICE AUTO-READ</span>
          <input type="checkbox" bind:checked={prefs.voiceAutoRead} onchange={savePrefs} />
        </label>
        <label class="pref-row">
          <span>SPEECH RATE</span>
          <select class="field mono" bind:value={prefs.voiceRate} onchange={savePrefs}>
            <option value="0.9">0.9×</option>
            <option value="1.0">1.0×</option>
            <option value="1.15">1.15×</option>
            <option value="1.3">1.3×</option>
          </select>
        </label>
        <div class="pref-row">
          <span>THEME</span>
          <ThemeToggle />
        </div>
      </div>
      {#if prefsMsg}<div class="op-ok mono" role="status">{prefsMsg}</div>{/if}
      <p class="mono text-faint">Stored locally in this browser; Bazar notification delivery settings live inside Bazar.</p>
    </section>

    <!-- 6 · LABS / OPERATOR CONSOLE -->
    <section id="prof-labs" class="op-section" aria-label="Labs and Operator console">
      <div class="sec-head">
        <h2 class="op-title mono">LABS · OPERATOR CONSOLE</h2>
        <span class="mono sec-hint">Bazar engine: {bzEngineStatus}</span>
        <ProvChip source={bzEngineProv} title="Bazar engine health via /v1/bazar/meta/engine" />
      </div>
      <p class="mono text-faint">
        Primary navigation now stays focused on Bazar, Agora, Verify, and KUN. All remaining modules remain reachable here and by direct deep link, badged <strong>BETA · SIM</strong> when live data is not yet confirmed.
      </p>

      {#each LAB_GROUPS as groupName (groupName)}
        <div class="labs-group">
          <h3 class="sub-title mono">{groupName.toUpperCase()}</h3>
          <div class="labs-grid">
            {#each LAB_ITEMS.filter((item) => item.group === groupName) as item (item.id)}
              {@const st = labStatus(item)}
              <button
                type="button"
                data-nav
                class="lab-card"
                onclick={() => go(item.path)}
              >
                <div class="lab-top">
                  <span class="lab-name mono">{item.name}</span>
                  <span class="lab-badge mono" class:is-live={st.source === "live"}>{st.badge}</span>
                </div>
                <span class="lab-desc">{item.desc}</span>
                <span class="lab-path mono">#{item.path}</span>
              </button>
            {/each}
          </div>
        </div>
      {/each}
    </section>

    <div class="op-foot mono">USPTO #63/915,788 · HARMOS · PROFILE & LABS CONSOLE</div>
  </div>
</main>

<p class="a11y-status" role="status" aria-live="polite">{#if err}{err}{/if}</p>

<style>
  /* ═══ THE ACCESS VAULT — Flagship Sovereign Custody Stylesheet ═══ */
  .op-page {
    position: relative;
    min-height: 100vh;
    width: 100%;
    max-width: 1080px;
    margin: 0 auto;
    padding: clamp(18px, 2.8vh, 30px) clamp(16px, 3.8vw, 44px) 76px;
    background:
      /* Concentric optical calibration rings & central meridian */
      radial-gradient(circle at 50% 34%, transparent 290px, rgba(103, 232, 249, 0.045) 291px, transparent 292px),
      radial-gradient(circle at 50% 34%, transparent 430px, rgba(168, 85, 247, 0.035) 431px, transparent 432px),
      linear-gradient(rgba(103, 232, 249, 0.03), rgba(103, 232, 249, 0.03)) 50% 0 / 1px 100% no-repeat;
    color: var(--ink-hi);
    z-index: 0;
  }

  /* Deep void cyan-violet-emerald aurora field */
  .op-page::before {
    content: "";
    position: fixed;
    inset: -20%;
    z-index: -2;
    pointer-events: none;
    filter: blur(95px);
    background:
      radial-gradient(38% 30% at 18% 20%, rgba(0, 229, 255, 0.12), transparent 70%),
      radial-gradient(34% 28% at 84% 24%, rgba(168, 85, 247, 0.10), transparent 70%),
      radial-gradient(40% 32% at 50% 95%, rgba(34, 197, 94, 0.07), transparent 70%);
  }

  /* Perspective cyber-grid substrate floor — continuous with Threshold */
  .op-page::after {
    content: "";
    position: fixed;
    left: -20%;
    right: -20%;
    bottom: -6%;
    height: 44vh;
    z-index: -1;
    pointer-events: none;
    transform: perspective(340px) rotateX(62deg);
    transform-origin: bottom;
    background:
      linear-gradient(rgba(0, 229, 255, 0.048) 1px, transparent 1px) 0 0 / 100% 34px,
      linear-gradient(90deg, rgba(0, 229, 255, 0.048) 1px, transparent 1px) 0 0 / 34px 100%;
    mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.9), transparent 85%);
    -webkit-mask-image: linear-gradient(to top, rgba(0, 0, 0, 0.9), transparent 85%);
    animation: op-floor 7s linear infinite;
  }

  @keyframes op-floor {
    to { background-position: 0 34px, 0 0; }
  }

  @keyframes op-enter {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: none; }
  }

  @keyframes op-beam {
    0% { background-position: 0% 50%; }
    100% { background-position: 200% 50%; }
  }

  @keyframes op-pulse {
    0%, 100% { opacity: 0.55; }
    50% { opacity: 1; }
  }

  .mono { font-family: 'JetBrains Mono', monospace; }
  .font-display { font-family: 'Orbitron', sans-serif; }
  .text-dim { color: var(--sc-slate-66); }
  .text-faint { color: rgba(148, 182, 226, 0.56); }
  .text-proof { color: var(--acc-soft); }
  .text-intel { color: var(--ok-soft); }

  .spectral-text {
    background: linear-gradient(92deg, var(--acc-soft), var(--harmos) 35%, var(--violet-soft) 68%, var(--ok-soft), var(--acc-soft));
    background-size: 220% 100%;
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: op-beam 9s linear infinite;
  }

  /* ── milled-obsidian custody vault chassis ── */
  .op-card {
    position: relative;
    overflow: hidden;
    border-radius: 22px;
    padding: clamp(20px, 3vw, 30px) clamp(20px, 3vw, 30px) 34px;
    display: flex;
    flex-direction: column;
    gap: 18px;
    border: 1px solid rgba(103, 232, 249, 0.28);
    background:
      /* Viewfinder corner brackets */
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) 10px / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) 10px / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) 10px calc(100% - 10px) / 1.5px 10px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) calc(100% - 10px) / 10px 1.5px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.65), rgba(103, 232, 249, 0.65)) calc(100% - 10px) calc(100% - 10px) / 1.5px 10px no-repeat,
      radial-gradient(85% 38% at 50% 0%, rgba(0, 229, 255, 0.1), transparent 72%),
      linear-gradient(168deg, rgba(13, 21, 34, 0.92), rgba(5, 9, 15, 0.98));
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.13),
      inset 0 0 0 1px rgba(255, 255, 255, 0.03),
      inset 0 0 46px rgba(0, 0, 0, 0.45),
      0 26px 66px rgba(0, 0, 0, 0.58);
    animation: op-enter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  /* Animated multi-wavelength top spectral beam */
  .op-card::before {
    content: "";
    position: absolute;
    top: 0;
    left: 24px;
    right: 24px;
    height: 1.5px;
    background: linear-gradient(90deg, transparent, var(--harmos), var(--noorix), var(--ok), var(--harmos), transparent);
    background-size: 200% 100%;
    opacity: 0.9;
    animation: op-beam 7s linear infinite;
  }

  /* Engraved bottom subsystem watermark */
  .op-card::after {
    content: "CHAMBER 05 // OPERATOR CUSTODY VAULT · v3.0";
    position: absolute;
    bottom: 9px;
    right: 26px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 6.5px;
    letter-spacing: 0.2em;
    color: rgba(148, 182, 226, 0.42);
    pointer-events: none;
  }

  .op-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    flex-wrap: wrap;
    padding-bottom: 14px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.14);
  }

  .op-head h1 {
    margin: 0;
    font-size: clamp(22px, 3.5vw, 32px);
    letter-spacing: 0.05em;
    color: var(--sc-azure-98);
  }

  /* ── keycap-beveled triggers & recessed fields ── */
  .btn-ghost {
    position: relative;
    overflow: hidden;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.16em;
    color: var(--sc-azure-75);
    background: rgba(6, 11, 18, 0.86);
    border: 1px solid rgba(122, 160, 210, 0.28);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      inset 0 -1px 0 rgba(0, 0, 0, 0.5);
    border-radius: 10px;
    padding: 9px 14px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.15s ease, background 0.2s ease;
    white-space: nowrap;
  }

  .btn-ghost:hover:not(:disabled),
  .btn-ghost:focus-visible:not(:disabled) {
    outline: none;
    color: var(--acc-soft);
    border-color: rgba(103, 232, 249, 0.6);
    background: rgba(10, 18, 30, 0.94);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.14),
      0 0 18px rgba(0, 229, 255, 0.22);
    transform: translateY(-1px);
  }

  .btn-ghost:active:not(:disabled) {
    transform: translateY(1px) scale(0.985);
  }

  .btn-ghost:disabled {
    opacity: 0.4;
    cursor: not-allowed;
  }

  .btn-ghost.proof {
    color: var(--bg-abyss);
    background: linear-gradient(90deg, var(--sc-azure-82), var(--acc-soft), var(--harmos));
    border: none;
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.48),
      0 6px 24px rgba(0, 229, 255, 0.34);
  }

  .btn-ghost.proof::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(110deg, transparent 25%, rgba(255, 255, 255, 0.48) 50%, transparent 75%);
    transform: translateX(-120%);
    transition: transform 0.55s ease;
    pointer-events: none;
  }

  .btn-ghost.proof:hover:not(:disabled)::after {
    transform: translateX(120%);
  }

  .btn-ghost.proof:hover:not(:disabled),
  .btn-ghost.proof:focus-visible:not(:disabled) {
    box-shadow: 0 10px 38px rgba(0, 229, 255, 0.52);
    color: var(--bg-abyss);
    filter: brightness(1.05);
  }

  .btn-ghost.op-danger {
    color: var(--bad-pale);
    border-color: rgba(239, 68, 68, 0.4);
    background: rgba(28, 10, 14, 0.74);
  }

  .btn-ghost.op-danger:hover:not(:disabled),
  .btn-ghost.op-danger:focus-visible:not(:disabled) {
    color: var(--sc-tone-89-2);
    border-color: rgba(239, 68, 68, 0.74);
    background: rgba(239, 68, 68, 0.15);
    box-shadow: 0 0 18px rgba(239, 68, 68, 0.26);
  }

  .btn-sm {
    font-size: 8.5px;
    padding: 8px 12px;
  }

  .field {
    width: 100%;
    box-sizing: border-box;
    font: inherit;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    color: var(--ink-white);
    background: rgba(2, 4, 8, 0.88);
    border: 1px solid rgba(122, 160, 210, 0.24);
    box-shadow: inset 0 2px 10px rgba(0, 0, 0, 0.56);
    border-radius: 11px;
    padding: 11px 14px;
    outline: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease;
  }

  .field:not(:placeholder-shown) {
    border-color: rgba(103, 232, 249, 0.4);
    background: rgba(3, 7, 13, 0.92);
  }

  .field:focus {
    border-color: var(--harmos);
    box-shadow:
      inset 0 2px 10px rgba(0, 0, 0, 0.56),
      0 0 0 3px rgba(0, 229, 255, 0.14);
  }

  .field::placeholder {
    color: rgba(148, 182, 226, 0.36);
  }

  textarea.field {
    resize: vertical;
    line-height: 1.55;
    word-break: break-all;
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.35) transparent;
  }

  textarea.field::-webkit-scrollbar,
  .op-list::-webkit-scrollbar {
    width: 6px;
  }

  textarea.field::-webkit-scrollbar-thumb,
  .op-list::-webkit-scrollbar-thumb {
    background: rgba(103, 232, 249, 0.35);
    border-radius: 999px;
  }

  /* ── system states ── */
  .op-loading {
    padding: 44px 0;
    text-align: center;
    font-size: 10.5px;
    letter-spacing: 0.22em;
    color: var(--acc-soft);
    animation: op-pulse 1.6s ease-in-out infinite;
  }

  .op-err {
    display: flex;
    flex-direction: column;
    gap: 4px;
    color: var(--bad-pale);
    border: 1px solid rgba(239, 68, 68, 0.46);
    border-left: 3px solid var(--bad);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.05) 0 4px,
        transparent 4px 10px
      ),
      rgba(239, 68, 68, 0.1);
    border-radius: 12px;
    padding: 12px 14px;
    font-size: 10.5px;
    line-height: 1.55;
    animation: op-enter 0.3s ease both;
  }

  .op-err::before {
    content: "⚠ VAULT FAULT";
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--bad-soft);
  }

  .op-expired {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 12px;
    padding: 36px 24px;
    border: 1px solid rgba(239, 68, 68, 0.48);
    border-radius: 18px;
    background:
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px 9px / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px 9px / 1.5px 8px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) 9px / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) 9px / 1.5px 8px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px calc(100% - 9px) / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) 9px calc(100% - 9px) / 1.5px 8px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) calc(100% - 9px) / 8px 1.5px no-repeat,
      linear-gradient(rgba(248, 113, 113, 0.58), rgba(248, 113, 113, 0.58)) calc(100% - 9px) calc(100% - 9px) / 1.5px 8px no-repeat,
      repeating-linear-gradient(
        -45deg,
        rgba(239, 68, 68, 0.045) 0 4px,
        transparent 4px 10px
      ),
      linear-gradient(160deg, rgba(32, 12, 15, 0.8), rgba(5, 8, 14, 0.95));
  }

  .op-exp-icon {
    font-size: 34px;
    color: var(--bad-soft);
    filter: drop-shadow(0 0 14px rgba(239, 68, 68, 0.6));
  }

  .op-expired h2 {
    margin: 0;
    font-size: 19px;
    letter-spacing: 0.1em;
    color: var(--bad-pale);
  }

  .op-expired p {
    margin: 0;
    font-size: 12px;
    line-height: 1.6;
    max-width: 46ch;
  }

  .op-msg {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 10px;
    letter-spacing: 0.06em;
    line-height: 1.5;
    color: var(--acc-soft);
    border: 1px solid rgba(103, 232, 249, 0.36);
    background: rgba(0, 229, 255, 0.08);
    border-radius: 10px;
    padding: 9px 13px;
    animation: op-enter 0.28s ease both;
  }

  .op-msg::before {
    content: "◈";
    font-size: 10px;
    color: var(--harmos);
  }

  /* ── staggered modular custody sub-chambers ── */
  .op-section {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 18px 20px;
    border-radius: 16px;
    background:
      radial-gradient(75% 45% at 0% 0%, rgba(0, 229, 255, 0.045), transparent 70%),
      rgba(3, 6, 11, 0.68);
    border: 1px solid rgba(122, 160, 210, 0.15);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    transition: border-color 0.25s ease, box-shadow 0.25s ease;
    animation: op-enter 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .op-section:nth-of-type(1) { animation-delay: 0.04s; }
  .op-section:nth-of-type(2) { animation-delay: 0.09s; }
  .op-section:nth-of-type(3) { animation-delay: 0.14s; }
  .op-section:nth-of-type(4) { animation-delay: 0.19s; }
  .op-section:nth-of-type(5) { animation-delay: 0.24s; }

  .op-section:hover,
  .op-section:focus-within {
    border-color: rgba(103, 232, 249, 0.32);
    box-shadow:
      inset 0 1px 0 rgba(255, 255, 255, 0.08),
      0 10px 28px rgba(0, 0, 0, 0.32);
  }

  .op-title {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    margin: 0;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.24em;
    color: var(--acc-soft);
    padding-bottom: 9px;
    border-bottom: 1px solid rgba(122, 160, 210, 0.11);
  }

  .op-title::before {
    content: "◈";
    font-size: 9.5px;
    color: var(--harmos);
    filter: drop-shadow(0 0 6px rgba(0, 229, 255, 0.55));
  }

  .op-section p {
    margin: 0;
    font-size: 11.5px;
    line-height: 1.62;
  }

  .op-kv {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 7px 4px;
    border-bottom: 1px dashed rgba(122, 160, 210, 0.14);
    font-size: 11px;
  }

  .op-kv span {
    color: rgba(148, 182, 226, 0.66);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.18em;
  }

  .op-kv b {
    color: var(--sc-azure-98);
    font-weight: 600;
    text-align: right;
    word-break: break-all;
    font-variant-numeric: tabular-nums;
    padding: 3.5px 9.5px;
    border-radius: 7px;
    background: rgba(2, 4, 8, 0.82);
    border: 1px solid rgba(122, 160, 210, 0.18);
  }

  .op-actions {
    display: flex;
    gap: 9px;
    flex-wrap: wrap;
    margin-top: 4px;
  }

  .op-row {
    display: flex;
    gap: 9px;
    align-items: center;
    flex-wrap: wrap;
  }

  .op-row .field {
    flex: 1;
    min-width: 150px;
  }

  .op-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 9px;
  }

  /* ── TOTP possession factor ── */
  .op-badge {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    align-self: flex-start;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid rgba(122, 160, 210, 0.28);
    background: rgba(4, 8, 14, 0.8);
    color: var(--sc-azure-70);
  }

  .op-badge::before {
    content: "";
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: rgba(122, 160, 210, 0.45);
  }

  .op-badge.on {
    color: var(--ok-soft);
    border-color: rgba(34, 197, 94, 0.52);
    background: rgba(34, 197, 94, 0.12);
    box-shadow: 0 0 18px rgba(34, 197, 94, 0.24);
  }

  .op-badge.on::before {
    background: var(--ok);
    box-shadow: 0 0 8px var(--ok);
    animation: op-pulse 2s ease-in-out infinite;
  }

  .op-secret {
    position: relative;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--sc-azure-97-3);
    text-align: center;
    padding: 25px 16px 16px;
    border-radius: 13px;
    border: 1px dashed rgba(103, 232, 249, 0.48);
    background:
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 7px 7px / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) 7px 7px / 1px 7px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 7px) calc(100% - 7px) / 7px 1px no-repeat,
      linear-gradient(rgba(103, 232, 249, 0.55), rgba(103, 232, 249, 0.55)) calc(100% - 7px) calc(100% - 7px) / 1px 7px no-repeat,
      repeating-linear-gradient(
        -45deg,
        rgba(103, 232, 249, 0.028) 0 4px,
        transparent 4px 10px
      ),
      radial-gradient(120% 130% at 50% 0%, rgba(0, 229, 255, 0.12), transparent 64%),
      rgba(2, 4, 8, 0.88);
    word-break: break-all;
    box-shadow: inset 0 0 30px rgba(0, 229, 255, 0.09);
  }

  .op-secret::before {
    content: "TOTP SEED // SECRET KEY";
    position: absolute;
    top: 7px;
    left: 14px;
    font-size: 6.5px;
    letter-spacing: 0.2em;
    color: rgba(103, 232, 249, 0.65);
  }

  .op-url {
    font-size: 9.5px;
    color: rgba(148, 182, 226, 0.64);
    word-break: break-all;
    line-height: 1.5;
    padding: 8px 11px;
    border-radius: 9px;
    background: rgba(2, 4, 8, 0.74);
    border: 1px solid rgba(122, 160, 210, 0.14);
  }

  .op-codes {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(114px, 1fr));
    gap: 7px;
  }

  .op-codes span {
    font-size: 11px;
    font-weight: 700;
    text-align: center;
    color: var(--warn-pale);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(245, 158, 11, 0.045) 0 3px,
        transparent 3px 8px
      ),
      rgba(245, 158, 11, 0.095);
    border: 1px solid rgba(245, 158, 11, 0.38);
    border-radius: 9px;
    padding: 8px 6px;
    letter-spacing: 0.11em;
    font-variant-numeric: tabular-nums;
    transition: border-color 0.2s ease, transform 0.15s ease, box-shadow 0.2s ease;
  }

  .op-codes span:hover {
    border-color: var(--warn-hi);
    box-shadow: 0 0 14px rgba(245, 158, 11, 0.24);
    transform: translateY(-1px);
  }

  /* ── key vault & shown-once custody alert ── */
  .op-rawkey {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 9px;
    padding: 16px 18px;
    border-radius: 14px;
    border: 1px solid rgba(245, 158, 11, 0.56);
    border-left: 3px solid var(--aegis);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(245, 158, 11, 0.045) 0 4px,
        transparent 4px 10px
      ),
      linear-gradient(120deg, rgba(245, 158, 11, 0.16), rgba(3, 6, 11, 0.9));
    box-shadow: 0 0 30px rgba(245, 158, 11, 0.24);
    animation: op-enter 0.35s cubic-bezier(0.22, 1, 0.36, 1) both;
  }

  .op-rawkey span {
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 0.22em;
    color: var(--warn-hi);
  }

  .op-rawkey code {
    font-size: 11px;
    color: var(--sc-tone-89);
    background: rgba(2, 4, 8, 0.82);
    border: 1px solid rgba(245, 158, 11, 0.3);
    border-radius: 8px;
    padding: 8px 11px;
    word-break: break-all;
    line-height: 1.55;
  }

  .op-rawkey .btn-ghost {
    align-self: flex-start;
  }

  .op-check {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 8.5px;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: var(--sc-azure-77);
    padding: 8px 12px;
    border-radius: 10px;
    border: 1px solid rgba(122, 160, 210, 0.22);
    background: rgba(4, 8, 14, 0.8);
    cursor: pointer;
    white-space: nowrap;
    transition: border-color 0.2s ease, color 0.2s ease;
  }

  .op-check:hover,
  .op-check:focus-within {
    border-color: rgba(245, 158, 11, 0.48);
    color: var(--warn-pale);
  }

  .op-check input {
    accent-color: var(--aegis);
    width: 14px;
    height: 14px;
    cursor: pointer;
  }

  .op-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 320px;
    overflow-y: auto;
    padding-right: 4px;
    scrollbar-width: thin;
    scrollbar-color: rgba(103, 232, 249, 0.35) transparent;
  }

  .op-key {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto auto auto;
    gap: 10px;
    align-items: center;
    padding: 11px 14px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-left: 2.5px solid rgba(103, 232, 249, 0.45);
    border-radius: 12px;
    background: rgba(5, 9, 16, 0.82);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.045);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease, transform 0.18s ease;
  }

  .op-key:hover {
    border-color: rgba(103, 232, 249, 0.48);
    border-left-color: var(--harmos);
    background: rgba(8, 14, 24, 0.92);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    transform: translateX(3px);
  }

  .op-key-class {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 7.5px;
    font-weight: 700;
    letter-spacing: 0.16em;
    padding: 4px 9px;
    border-radius: 999px;
  }

  .op-key-class.prod {
    color: var(--ok-soft);
    border: 1px solid rgba(34, 197, 94, 0.5);
    background: rgba(34, 197, 94, 0.12);
    box-shadow: 0 0 12px rgba(34, 197, 94, 0.2);
  }

  .op-key-class.prod::before {
    content: "";
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--ok);
    box-shadow: 0 0 6px var(--ok);
  }

  .op-key-class.dev {
    color: var(--sc-tone-2);
    background: linear-gradient(90deg, var(--warn-soft), var(--aegis));
    border: none;
    box-shadow: 0 0 16px rgba(245, 158, 11, 0.4);
  }

  .op-key-label {
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink-white);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .op-key-fp {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 9.5px;
    color: var(--acc-soft);
    background: rgba(0, 229, 255, 0.08);
    border: 1px solid rgba(0, 229, 255, 0.22);
    border-radius: 6px;
    padding: 3px 8px;
    font-variant-numeric: tabular-nums;
  }

  .op-key-fp::before {
    content: "FP";
    font-size: 7px;
    letter-spacing: 0.14em;
    color: rgba(148, 182, 226, 0.66);
    padding-right: 4px;
    border-right: 1px solid rgba(103, 232, 249, 0.22);
  }

  .op-key-exp {
    font-size: 8.5px;
    color: rgba(148, 182, 226, 0.6);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .op-key-ops {
    display: flex;
    gap: 6px;
  }

  .op-empty {
    font-size: 11px;
    color: rgba(148, 182, 226, 0.58);
    padding: 14px 16px;
    border-radius: 11px;
    border: 1px dashed rgba(122, 160, 210, 0.18);
    background: rgba(2, 4, 8, 0.6);
  }

  .op-devwarn {
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.13em;
    line-height: 1.5;
    color: var(--warn-pale);
    border: 1px solid rgba(245, 158, 11, 0.52);
    border-left: 3px solid var(--aegis);
    background:
      repeating-linear-gradient(
        -45deg,
        rgba(245, 158, 11, 0.06) 0 4px,
        transparent 4px 10px
      ),
      rgba(245, 158, 11, 0.12);
    border-radius: 11px;
    padding: 11px 14px;
    box-shadow: 0 0 22px rgba(245, 158, 11, 0.22);
  }

  .op-devwarn::before {
    content: "⚠ DEV CREDENTIAL PRESENT";
    font-size: 7.5px;
    letter-spacing: 0.2em;
    color: var(--warn-hi);
  }

  /* ── active custody sessions ── */
  .op-sess {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto auto;
    gap: 10px;
    align-items: center;
    padding: 11px 14px;
    border: 1px solid rgba(122, 160, 210, 0.16);
    border-left: 2.5px solid rgba(34, 197, 94, 0.48);
    border-radius: 12px;
    background: rgba(5, 9, 16, 0.82);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.045);
    font-size: 10.5px;
    color: var(--sc-azure-84);
    transition: border-color 0.2s ease, box-shadow 0.2s ease, background 0.2s ease, transform 0.18s ease;
  }

  .op-sess:hover {
    border-color: rgba(34, 197, 94, 0.46);
    border-left-color: var(--ok);
    background: rgba(8, 14, 24, 0.92);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    transform: translateX(3px);
  }

  .op-sess-ua {
    color: rgba(148, 182, 226, 0.64);
    font-size: 9.5px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .op-sess-ts {
    color: rgba(148, 182, 226, 0.6);
    font-size: 8.5px;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }

  .op-foot {
    text-align: center;
    font-size: 8px;
    letter-spacing: 0.22em;
    color: rgba(148, 182, 226, 0.46);
    padding-top: 14px;
    border-top: 1px solid rgba(122, 160, 210, 0.1);
  }

  /* ── responsive ── */
  @media (max-width: 760px) {
    .op-grid { grid-template-columns: 1fr; }
    .op-key { grid-template-columns: auto minmax(0, 1fr); row-gap: 8px; }
    .op-key-fp, .op-key-exp, .op-key-ops { grid-column: 1 / -1; }
    .op-sess { grid-template-columns: minmax(0, 1fr) auto; row-gap: 6px; }
    .op-sess-ua, .op-sess-ts { grid-column: 1 / -1; }
    .op-card { padding: 18px 18px 32px; border-radius: 18px; }
    .op-section { padding: 14px 15px; }
  }

  /* ── reduced motion ── */
  @media (prefers-reduced-motion: reduce) {
    .op-card, .op-card::before, .spectral-text, .op-loading, .op-section, .op-err, .op-msg, .op-rawkey, .op-badge.on::before, .op-page::after {
      animation: none;
    }
    .op-card, .op-section, .op-err, .op-msg, .op-rawkey {
      opacity: 1;
      transform: none;
    }
  }

  /* A disabled control must read as unavailable, not as a quiet enabled one. */
  button:disabled { opacity: .45; cursor: not-allowed; filter: none; }

  input:focus-visible, textarea:focus-visible { outline: 2px solid var(--acc, #00e5ff); outline-offset: 1px; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; }
.op-ok{color:var(--intel);font-size:11px}.op-audit{list-style:none;padding:0;margin:0;display:grid;gap:4px;font-size:10.5px}

  .head-btns { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .prof-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding: 10px 0 14px;
    border-bottom: 1px solid var(--line);
    margin-bottom: 14px;
  }
  .prof-tab {
    font: inherit;
    font-size: 10px;
    letter-spacing: 0.16em;
    padding: 6px 12px;
    background: transparent;
    color: var(--ink-dim);
    border: 1px solid var(--line);
    border-radius: 4px;
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease;
  }
  .prof-tab:hover,
  .prof-tab.is-active {
    color: var(--ink-hi, var(--ink));
    border-color: var(--acc);
  }
  .sec-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }
  .sec-hint { font-size: 10px; color: var(--ink-faint); }
  .id-banner {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px;
    padding: 12px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: rgba(122, 160, 210, 0.05);
    margin-bottom: 12px;
  }
  .id-avatar {
    width: 48px;
    height: 48px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    color: var(--ink-hi, var(--ink));
    border: 1px solid var(--acc);
    background: rgba(0, 229, 255, 0.12);
    flex-shrink: 0;
  }
  .id-meta { flex: 1; min-width: 180px; }
  .id-name { font-size: 16px; font-weight: 600; color: var(--ink-hi, var(--ink)); }
  .id-sub { font-size: 11px; color: var(--ink-dim); word-break: break-word; }
  .sub-box {
    margin-top: 12px;
    padding: 12px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: rgba(122, 160, 210, 0.03);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .sub-box-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .sub-label, .sub-title {
    margin: 0;
    font-size: 10px;
    letter-spacing: 0.16em;
    color: var(--ink-dim);
  }
  summary.sub-title { cursor: pointer; }
  .sec-grid, .act-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 12px;
  }
  .act-list {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
    font-size: 11px;
  }
  .act-list li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding: 6px 8px;
    border: 1px solid var(--line);
    border-radius: 4px;
  }
  .mini-link {
    font: inherit;
    font-size: 9.5px;
    letter-spacing: 0.14em;
    padding: 3px 8px;
    background: transparent;
    border: 1px solid var(--acc);
    border-radius: 4px;
    color: var(--acc);
    cursor: pointer;
    flex-shrink: 0;
  }
  .rep-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 10px;
    margin-bottom: 10px;
  }
  .rep-card {
    padding: 12px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: rgba(122, 160, 210, 0.04);
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .rep-k { font-size: 9.5px; letter-spacing: 0.14em; color: var(--ink-faint); }
  .rep-v { font-size: 18px; color: var(--ink-hi, var(--ink)); word-break: break-word; }
  .mono-break { word-break: break-all; }
  .pref-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 10px;
  }
  .pref-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 12px;
    border: 1px solid var(--line);
    border-radius: 6px;
    font-size: 10.5px;
    letter-spacing: 0.12em;
    color: var(--ink-dim);
  }
  .labs-group { margin-top: 14px; display: flex; flex-direction: column; gap: 8px; }
  .labs-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 10px;
  }
  .lab-card {
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 12px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: rgba(122, 160, 210, 0.03);
    color: var(--ink);
    cursor: pointer;
    transition: border-color 0.2s ease, transform 0.2s ease;
  }
  .lab-card:hover,
  .lab-card:focus-visible {
    border-color: var(--acc);
    transform: translateY(-1px);
    outline: none;
  }
  .lab-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; width: 100%; }
  .lab-name { font-size: 12px; font-weight: 600; color: var(--ink-hi, var(--ink)); }
  .lab-badge {
    font-size: 8.5px;
    letter-spacing: 0.14em;
    padding: 2px 6px;
    border-radius: 3px;
    border: 1px solid var(--amber);
    color: var(--amber);
    flex-shrink: 0;
  }
  .lab-badge.is-live {
    border-color: var(--ok);
    color: var(--ok);
  }
  .lab-desc { font-size: 11px; line-height: 1.45; color: var(--ink-dim); }
  .lab-path { font-size: 9.5px; color: var(--ink-faint); }

</style>
