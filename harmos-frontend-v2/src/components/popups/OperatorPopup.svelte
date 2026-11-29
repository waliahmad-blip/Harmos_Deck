<script lang="ts">
  // ═════════════════════════════════════════════════════════════════════
  // OperatorPopup — OPERATOR full-screen surface (SystemDeck cell 1)
  // ─────────────────────────────────────────────────────────────────────
  // Identity, role and plan; every live session with device and age; the
  // API key vault (masked, with revoke state); effective permissions;
  // and the auth audit trail. Maximum detail per the approved popup
  // layout — five sections across three columns, audit log wide.
  //
  // DATA SOURCES (pre-existing wrappers only)
  //   gateway.operator.me · sessions · apiKeys · permissions · auditLog
  //   One pull on open; the popup is a snapshot surface (ESC closes,
  //   reopening refetches). Honest SIM fallback when the gateway is up
  //   but auth is unauthenticated; MOCK when offline.
  // USPTO Patent #63/915,788 · Three sovereigns. One quorum.
  // ═════════════════════════════════════════════════════════════════════
  import { onMount } from "svelte";
  import DeckPopup from "./DeckPopup.svelte";
  import PopupSection, { type PopupRow } from "./PopupSection.svelte";
  import { gateway, api } from "../../lib/api";
  import { link } from "../../lib/live.svelte";
import ActionRefusal from "../ActionRefusal.svelte";

  type Any = Record<string, unknown>;
  let { onclose }: { onclose: () => void } = $props();

  let identity = $state<PopupRow[]>([]);
  let refusal = $state<{ label: string; message: string } | null>(null);
  let sessions = $state<PopupRow[]>([]);
  let keys = $state<PopupRow[]>([]);
  let perms = $state<string[]>([]);
  let audit = $state<PopupRow[]>([]);
  let live = $state(0);

  const level = $derived<"live" | "sim" | "mock">(live >= 2 ? "live" : link.gatewayUp ? "sim" : "mock");

  const SIM_IDENTITY: PopupRow[] = [
    { label: "OPERATOR", value: "LOCAL SESSION", tone: "proof" },
    { label: "ROLE", value: "OFFLINE", tone: undefined },
    { label: "PLAN", value: "OFFLINE", tone: undefined },
    { label: "MFA", value: "OFFLINE", tone: "amber" },
    { label: "LOCK SEQUENCE", value: "OFFLINE", tone: undefined },
  ];
  const SIM_SESSIONS: PopupRow[] = [
    { label: "THIS DEVICE", value: "ACTIVE NOW", tone: "intel" },
    { label: "SESSIONS", value: "OFFLINE", tone: undefined },
  ];
  const SIM_AUDIT: PopupRow[] = [
    { label: "LOGIN", value: "OFFLINE", tone: undefined },
    { label: "VAULT", value: "OFFLINE", tone: "proof" },
  ];

  const showId = $derived(identity.length ? identity : SIM_IDENTITY);
  const showSess = $derived(sessions.length ? sessions : SIM_SESSIONS);
  const showAudit = $derived(audit.length ? audit : SIM_AUDIT);

  function ageOf(ts: unknown): string {
    const t = Number(ts);
    if (!Number.isFinite(t) || t <= 0) return "—";
    const s = Math.max(0, Math.floor(Date.now() / 1000 - (t > 1e12 ? t / 1000 : t)));
    if (s < 60) return `${s}s AGO`;
    if (s < 3600) return `${Math.floor(s / 60)}m AGO`;
    if (s < 86400) return `${Math.floor(s / 3600)}h AGO`;
    return `${Math.floor(s / 86400)}d AGO`;
  }

  onMount(async () => {
    // Auth-required surface: logged-out operators skip the calls entirely
    // (guaranteed 401s) and keep the SIM identity card.
    if (!api.hasToken()) return;
    try {
      const me = await gateway.operator.me().catch((e) => { refusal = { label: "ME", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; }) as Any;
      identity = [
        { label: "OPERATOR", value: String(me.email ?? me.name ?? me.id ?? "ANON").slice(0, 26), tone: "proof" },
        { label: "ROLE", value: String(me.role ?? "OBSERVER").toUpperCase(), tone: "intel" },
        { label: "PLAN", value: String(me.plan ?? "FREE").toUpperCase(), tone: "intel" },
        { label: "MFA", value: me.mfa === false ? "OFF" : "ARMED", tone: me.mfa === false ? "alert" : "intel" },
        { label: "CREATED", value: ageOf(me.created_at), tone: "proof" },
      ];
      live++;
    } catch { /* sim fallback */ }

    try {
      const raw = await gateway.operator.sessions().catch((e) => { refusal = { label: "SESSIONS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.sessions ?? []) as Any[];
      sessions = (list as Any[]).slice(0, 5).map((s) => ({
        label: String(s.device ?? s.id ?? "SESSION").slice(0, 16).toUpperCase(),
        value: `${String(s.ip ?? s.origin ?? "local").slice(0, 14)} · ${ageOf(s.created_at ?? s.started_at)}`,
        tone: s.current || s.active ? "intel" : undefined,
      }));
      if (!sessions.length) sessions = [{ label: "SESSIONS", value: "0 OPEN", tone: "intel" }];
      live++;
    } catch { /* sim */ }

    try {
      const raw = await gateway.operator.apiKeys().catch((e) => { refusal = { label: "API KEYS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.keys ?? (raw as Any)?.api_keys ?? []) as Any[];
      keys = (list as Any[]).slice(0, 4).map((k) => ({
        label: String(k.name ?? k.label ?? "KEY").slice(0, 14).toUpperCase(),
        value: `${String(k.prefix ?? k.masked ?? "hk_…").slice(0, 10)} · ${k.revoked ? "REVOKED" : "ACTIVE"}`,
        tone: k.revoked ? "alert" : "proof",
      }));
      if (!keys.length) keys = [{ label: "VAULT", value: "0 KEYS", tone: "proof" }];
      live++;
    } catch {
      keys = [{ label: "VAULT", value: "OFFLINE", tone: "proof" }];
    }

    try {
      const raw = await gateway.operator.permissions().catch((e) => { refusal = { label: "PERMISSIONS", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.permissions ?? []) as unknown[];
      perms = list.map((p) => String(p).toUpperCase()).slice(0, 12);
      live++;
    } catch {
      perms = ["DECK:READ", "MODULES:FOCUS", "RECEIPTS:READ"];
    }

    try {
      const raw = await gateway.operator.auditLog().catch((e) => { refusal = { label: "AUDIT LOG", message: e instanceof Error ? e.message : "The gateway refused this request." }; throw e; });
      const list = Array.isArray(raw) ? raw : ((raw as Any)?.entries ?? (raw as Any)?.log ?? []) as Any[];
      audit = (list as Any[]).slice(0, 6).map((a) => ({
        label: String(a.action ?? a.event ?? "EVENT").slice(0, 20).toUpperCase(),
        value: ageOf(a.timestamp ?? a.at),
        tone: String(a.action ?? "").match(/fail|deny|revoke/i) ? "alert" : "intel",
      }));
      live++;
    } catch { /* sim */ }
  });
</script>

<DeckPopup
  title="OPERATOR"
  sub="IDENTITY · SESSIONS · KEY VAULT · AUDIT"
  accent="var(--proof)"
  {level}
  sources={["/v1/auth/me", "/v1/auth/sessions", "/v1/auth/api-keys", "/v1/auth/permissions", "/v1/auth/audit-log"]}
  {onclose}
>
  {#if refusal}<ActionRefusal label={refusal.label} message={refusal.message} dismiss={() => (refusal = null)} state="NOTHING CHANGED" compact />{/if}
  <PopupSection title="IDENTITY & ACCESS" rows={showId} />
  <PopupSection title="ACTIVE SESSIONS" rows={showSess} />
  <PopupSection title="API KEY VAULT" rows={keys} />
  <PopupSection title="EFFECTIVE PERMISSIONS">
    <div class="perm-grid">
      {#each perms as p (p)}
        <span class="perm mono">{p}</span>
      {/each}
    </div>
  </PopupSection>
  <PopupSection title="SECURITY POSTURE" rows={[
    { label: "VAULT", value: "OFFLINE", tone: "proof" },
    { label: "AUDIT CHAIN", value: "MERKLE-LINKED", tone: "intel" },
    { label: "LOCK SEQUENCE", value: "SET · NEVER SHOWN", tone: "amber" },
  ]} />
  <PopupSection title="SESSION HYGIENE" rows={[
    { label: "IDLE TIMEOUT", value: "30 MIN", tone: "intel" },
    { label: "REAUTH ON ESCROW", value: "REQUIRED", tone: "amber" },
    { label: "DEVICE TRUST", value: "THIS DEVICE ONLY", tone: "proof" },
  ]} />
  <PopupSection title="AUDIT LOG — LAST EVENTS" rows={showAudit} wide />
</DeckPopup>


<p class="a11y-status" role="status" aria-live="polite">{#if identity.length}{identity.length} items loaded.{:else}No items.{/if}</p>
<style>
  .perm-grid { display: flex; flex-wrap: wrap; gap: 5px; }
  .perm {
    font-size: 7.5px; letter-spacing: 0.1em; padding: 3px 8px;
    color: var(--proof); border: 1px solid rgba(74,239,247,0.3);
    border-radius: 3px; background: rgba(74,239,247,0.06);
  }

  /* Digits align in columns: a hash or a balance must not jitter as it updates. */
  .mono { font-variant-numeric: tabular-nums; }

  .a11y-status { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
