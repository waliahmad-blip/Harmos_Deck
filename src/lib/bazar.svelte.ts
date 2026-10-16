// ═════════════════════════════════════════════════════════════════════
// bazar.svelte.ts — HARMOS BAZAR · SESSION + SHARED VOCABULARY
// ─────────────────────────────────────────────────────────────────────
// The Bazar owns its own identity: a 30-day herald bearer minted by
// WhatsApp OTP (POST /v1/bazar/auth/otp/verify). This module is the
// single owner of that session — every Bazar screen reads `bz` here
// and every gateway call goes through the `bazar` group in api.ts
// (the one-fetch-authority rule holds; this file owns NO fetch).
//
// SESSION CONTRACT
//   localStorage "harmos.bazar.session" = {
//     v: 1, token, herald, expiresAt (epoch seconds)
//   }
//   Expired sessions are dropped on read — never silently reused.
//
// HONESTY CONTRACT
//   There is no bazar mock layer. A screen either gets live data or
//   shows the honest state chip (OFFLINE / DENIED / EMPTY). The deck
//   never invents listings, deals, flags, or verdicts.
// USPTO Patent #63/915,788 · Three sovereigns. One quorum.
// ═════════════════════════════════════════════════════════════════════

const KEY = "harmos.bazar.session";

export interface BazarSession {
  v: 1;
  token: string;
  herald: Record<string, unknown> | null;
  expiresAt: number | null;
}

function readStored(): BazarSession | null {
  if (typeof localStorage === "undefined") return null;
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const s = JSON.parse(raw) as BazarSession;
    if (!s || s.v !== 1 || !s.token) return null;
    if (s.expiresAt && Date.now() / 1000 > s.expiresAt) {
      localStorage.removeItem(KEY);
      return null;
    }
    return s;
  } catch {
    return null;
  }
}

/** The reactive session record — `bz.token` is the herald bearer. */
export const bz = $state<{ session: BazarSession | null }>({
  session: readStored(),
});

export function bzSignIn(token: string, herald: Record<string, unknown> | null,
                         expiresInS?: number | null): void {
  const session: BazarSession = {
    v: 1,
    token,
    herald,
    expiresAt: expiresInS ? Math.floor(Date.now() / 1000) + expiresInS : null,
  };
  bz.session = session;
  try { localStorage.setItem(KEY, JSON.stringify(session)); } catch { /* private mode — session lives in memory only */ }
}

export function bzSignOut(): void {
  bz.session = null;
  try { localStorage.removeItem(KEY); } catch { /* noop */ }
}

/** Fresh read — screens call this before an authed sweep so an expiry
    mid-session degrades honestly instead of 401ing forever. */
export function bzToken(): string | null {
  const s = readStored();
  bz.session = s;
  return s?.token ?? null;
}

// ─────────────────────────────────────────────────────────────────────
// DEAL STATE MACHINE — mirrors models/bazar.py DealState verbatim.
// DRAFT → AGREED → PROOF_SEALED → SHIPPED → DELIVERED → COMPLETED
//                                     ↘ CANCELLED / DISPUTED → RESOLVED
// ─────────────────────────────────────────────────────────────────────

export const DEAL_STATES = [
  "draft", "agreed", "proof_sealed", "shipped",
  "delivered", "completed", "cancelled", "disputed", "resolved",
] as const;
export type DealStateName = (typeof DEAL_STATES)[number];

export const DEAL_STATE_META: Record<string, { label: string; color: string; step: number }> = {
  draft:        { label: "DRAFT",        color: "var(--amber)",   step: 0 },
  agreed:       { label: "AGREED",       color: "var(--intel)",   step: 1 },
  proof_sealed: { label: "PROOF SEALED", color: "var(--harmos)",  step: 2 },
  shipped:      { label: "SHIPPED",      color: "var(--harmos)",  step: 3 },
  delivered:    { label: "DELIVERED",    color: "var(--harmos)",  step: 4 },
  completed:    { label: "COMPLETED",    color: "var(--seal)",    step: 5 },
  cancelled:    { label: "CANCELLED",    color: "var(--dim)",     step: -1 },
  disputed:     { label: "DISPUTED",     color: "var(--alert)",   step: -2 },
  resolved:     { label: "RESOLVED",     color: "var(--seal)",    step: 5 },
};

export const FLAG_SEVERITIES = ["low", "medium", "high", "critical"] as const;
export const FLAG_SEVERITY_COLORS: Record<string, string> = {
  low: "var(--dim)", medium: "var(--amber)",
  high: "var(--alert)", critical: "#ff2d55",
};
export const FLAG_CATEGORIES = [
  "repeat_loss", "contested_rulings", "appeal_overturn",
  "settlement_anomaly", "identity_concern", "manual",
] as const;

export const LISTING_CATEGORIES = [
  "electronics", "fashion", "home", "vehicles", "digital",
  "services", "collectibles", "other",
] as const;

export const LISTING_TYPES = ["physical", "digital", "service"] as const;

// Unified 17-rail global set — mirrors schemas/bazar.py PAYMENT_METHODS
// exactly (phase 17). The backend normalises legacy spellings ("bank")
// into "bank_transfer"; new writes always use these canonical labels.
export const PAYMENT_METHODS = [
  "bank_transfer", "cash", "card", "paypal", "wise", "payoneer",
  "crypto", "jazzcash", "easypaisa", "upi", "alipay", "wechat_pay",
  "venmo", "zelle", "revolut", "western_union", "other",
] as const;

// Currency vocabulary — mirrors schemas/bazar.py CURRENCIES (20 fiat +
// 10 crypto). The sell form renders these as grouped dropdown options;
// free-text currency entry is retired (phase 17).
export const FIAT_CURRENCIES = [
  "USD", "EUR", "GBP", "PKR", "AED", "SAR", "INR", "BDT", "TRY", "NGN",
  "BRL", "JPY", "KRW", "CAD", "AUD", "CHF", "CNY", "EGP", "MYR", "IDR",
] as const;
export const CRYPTO_CURRENCIES = [
  "USDT", "USDC", "BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "TRX",
] as const;

// Static pilot FX table — mirrors FxProvider.STATIC_USD_RATES on the
// backend. Rendered as REFERENCE-only in the sell form; crypto has no
// static rate on purpose (a fixed number for a volatile token is a lie).
export const FX_REF_USD: Record<string, number> = {
  USD: 1.0, EUR: 0.92, GBP: 0.79, PKR: 278.0, AED: 3.67, INR: 83.2,
  SAR: 3.75, TRY: 34.1, BDT: 119.5, NGN: 1540.0, BRL: 5.4, JPY: 150.0,
  KRW: 1380.0, CAD: 1.36, AUD: 1.52, CHF: 0.88, CNY: 7.2, EGP: 48.5,
  MYR: 4.5, IDR: 16000.0,
};

// ─────────────────────────────────────────────────────────────────────
// FORMATTING — one vocabulary for every screen
// ─────────────────────────────────────────────────────────────────────

export function fmtMoney(amount: unknown, currency: unknown): string {
  const n = typeof amount === "number" ? amount : Number(amount);
  if (!Number.isFinite(n)) return "—";
  const cur = (typeof currency === "string" && currency) || "";
  return `${cur ? cur + " " : ""}${n.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
}

export function fmtTs(epoch: unknown): string {
  const n = typeof epoch === "number" ? epoch : Number(epoch);
  if (!Number.isFinite(n) || n <= 0) return "—";
  return new Date(n * 1000).toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

export function fmtAgo(epoch: unknown): string {
  const n = typeof epoch === "number" ? epoch : Number(epoch);
  if (!Number.isFinite(n) || n <= 0) return "—";
  const s = Math.max(0, Date.now() / 1000 - n);
  if (s < 60) return `${Math.floor(s)}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

export function shortId(id: unknown, head = 8): string {
  const s = typeof id === "string" ? id : "";
  return s.length > head ? `${s.slice(0, head)}…` : s || "—";
}

export function shortHash(h: unknown, head = 10): string {
  const s = typeof h === "string" ? h : "";
  return s.length > head + 4 ? `${s.slice(0, head)}…${s.slice(-4)}` : s || "—";
}

/** Verdict score → hue stop. 50 is birth; below bleeds amber, above seals cyan. */
export function verdictColor(score: unknown): string {
  const n = typeof score === "number" ? score : Number(score);
  if (!Number.isFinite(n)) return "var(--dim)";
  if (n >= 70) return "var(--harmos)";
  if (n >= 50) return "var(--seal)";
  if (n >= 35) return "var(--amber)";
  return "var(--alert)";
}

/** Extract a human line from the bazar error contract (requestAs throws
    Error with .code/.context attached) or a plain Error. */
export function errLine(e: unknown): string {
  if (e && typeof e === "object" && "message" in e) {
    const m = String((e as { message: unknown }).message);
    const code = (e as { code?: string }).code;
    return code ? `${m} [${code}]` : m;
  }
  return String(e ?? "unknown error");
}
