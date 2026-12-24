// Pure frontend helpers for OperatorProfile & KUN standing cards.
// Zero raw fetch, zero synthetic data, zero Math.random().

const MASK64 = (BigInt(1) << BigInt(64)) - BigInt(1);
const ROTC = [
  1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 2, 14,
  27, 41, 56, 8, 25, 43, 62, 18, 39, 61, 20, 44,
];
const PILN = [
  10, 7, 11, 17, 18, 3, 5, 16, 8, 21, 24, 4,
  15, 23, 19, 13, 12, 2, 20, 14, 22, 9, 6, 1,
];

const RC: bigint[] = (() => {
  const out: bigint[] = [];
  let r = 1;
  for (let round = 0; round < 24; round++) {
    let rc = BigInt(0);
    for (let j = 0; j < 7; j++) {
      const bitPos = (1 << j) - 1;
      if (r & 1) rc |= BigInt(1) << BigInt(bitPos);
      r = ((r << 1) ^ ((r & 0x80) ? 0x71 : 0)) & 0xff;
    }
    out.push(rc);
  }
  return out;
})();

function rotl64(x: bigint, n: number): bigint {
  const s = BigInt(n);
  return ((x << s) | (x >> (BigInt(64) - s))) & MASK64;
}

function keccakF1600(st: bigint[]): void {
  const bc = new Array<bigint>(5);
  for (let round = 0; round < 24; round++) {
    for (let i = 0; i < 5; i++) {
      bc[i] = st[i] ^ st[i + 5] ^ st[i + 10] ^ st[i + 15] ^ st[i + 20];
    }
    for (let i = 0; i < 5; i++) {
      const t = bc[(i + 4) % 5] ^ rotl64(bc[(i + 1) % 5], 1);
      for (let j = 0; j < 25; j += 5) st[j + i] ^= t;
    }
    let t = st[1];
    for (let i = 0; i < 24; i++) {
      const j = PILN[i];
      bc[0] = st[j];
      st[j] = rotl64(t, ROTC[i]);
      t = bc[0];
    }
    for (let j = 0; j < 25; j += 5) {
      for (let i = 0; i < 5; i++) bc[i] = st[j + i];
      for (let i = 0; i < 5; i++) {
        st[j + i] ^= (~bc[(i + 1) % 5] & MASK64) & bc[(i + 2) % 5];
      }
    }
    st[0] ^= RC[round];
  }
}

export function keccak256Bytes(msg: Uint8Array): Uint8Array {
  const rate = 136;
  const st = new Array<bigint>(25).fill(BigInt(0));
  const paddedLen = Math.ceil((msg.length + 1) / rate) * rate;
  const padded = new Uint8Array(paddedLen);
  padded.set(msg);
  padded[msg.length] ^= 0x01;
  padded[paddedLen - 1] ^= 0x80;

  for (let off = 0; off < paddedLen; off += rate) {
    for (let i = 0; i < 17; i++) {
      let w = BigInt(0);
      for (let b = 0; b < 8; b++) {
        w |= BigInt(padded[off + i * 8 + b]) << BigInt(b * 8);
      }
      st[i] ^= w;
    }
    keccakF1600(st);
  }

  const out = new Uint8Array(32);
  for (let i = 0; i < 4; i++) {
    const w = st[i];
    for (let b = 0; b < 8; b++) {
      out[i * 8 + b] = Number((w >> BigInt(b * 8)) & BigInt(0xff));
    }
  }
  return out;
}

export function keccak256Hex(text: string): string {
  const bytes = new TextEncoder().encode(text);
  return Array.from(keccak256Bytes(bytes), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** Encodes a 20-byte hex EVM address with EIP-55 mixed-case checksum. Returns null for non-EVM strings. */
export function toEip55(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const m = raw.trim().match(/^(?:0x|0X)?([0-9a-fA-F]{40})$/);
  if (!m) return null;
  const lower = m[1].toLowerCase();
  const digest = keccak256Hex(lower);
  let out = "0x";
  for (let i = 0; i < 40; i++) {
    const ch = lower[i];
    out += parseInt(digest[i], 16) >= 8 ? ch.toUpperCase() : ch;
  }
  return out;
}

export interface IdenticonSpec {
  hue: number;
  accentHue: number;
  cells: boolean[];
}

/** Deterministic symmetric 5x5 identicon derived strictly from seed bytes. */
export function identiconFromSeed(seed: string): IdenticonSpec {
  const bytes = keccak256Bytes(new TextEncoder().encode(seed || "harmos-guest"));
  const hue = Math.round(((bytes[0] << 8) | bytes[1]) % 360);
  const accentHue = (hue + 56) % 360;
  const cells = new Array<boolean>(25).fill(false);
  let bitIdx = 0;
  for (let row = 0; row < 5; row++) {
    for (let col = 0; col < 3; col++) {
      const byte = bytes[2 + Math.floor(bitIdx / 8)];
      const on = ((byte >> (bitIdx % 8)) & 1) === 1;
      cells[row * 5 + col] = on;
      cells[row * 5 + (4 - col)] = on;
      bitIdx += 1;
    }
  }
  if (!cells.some(Boolean)) {
    cells[7] = true;
    cells[11] = true;
    cells[12] = true;
    cells[13] = true;
    cells[17] = true;
  }
  return { hue, accentHue, cells };
}

export function maskApiKey(fingerprint?: string | null, keyId?: string | null): string {
  const clean = (fingerprint ?? "").trim();
  if (clean.length >= 10) return `${clean.slice(0, 6)}••••${clean.slice(-4)}`;
  if (clean.length > 0) return `••••${clean.slice(-4)}`;
  const id = (keyId ?? "").trim();
  return id.length >= 6 ? `••••${id.slice(-4)}` : "••••";
}

export function parseUA(ua: string): string {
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

function toMs(val: number | string | null | undefined): number | null {
  if (typeof val === "number" && Number.isFinite(val) && val > 0) {
    return val > 1e12 ? val : val * 1000;
  }
  if (typeof val === "string" && val.trim().length > 0) {
    const parsed = Date.parse(val.trim());
    if (Number.isFinite(parsed) && parsed > 0) return parsed;
    const asNum = Number(val.trim());
    if (Number.isFinite(asNum) && asNum > 0) return asNum > 1e12 ? asNum : asNum * 1000;
  }
  return null;
}

export function fmtAbsUtc(t: number | string | null | undefined): string {
  const ms = toMs(t);
  if (ms === null) return "not reported";
  return new Date(ms).toISOString().replace("T", " ").slice(0, 19) + "Z";
}

export function fmtRelAge(t: number | string | null | undefined): string {
  const ms = toMs(t);
  if (ms === null) return "not reported";
  const sec = Math.max(0, Math.floor((Date.now() - ms) / 1000));
  if (sec < 60) return `${sec}s ago`;
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min}m ago`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr}h ago`;
  return `${Math.floor(hr / 24)}d ago`;
}

export function expiryBadge(t: number | null | undefined): { label: string; expired: boolean; soon: boolean } {
  const ms = toMs(t);
  if (ms === null) return { label: "no expiry", expired: false, soon: false };
  const diff = ms - Date.now();
  if (diff <= 0) return { label: "EXPIRED", expired: true, soon: false };
  const days = Math.floor(diff / 86400000);
  if (days >= 1) return { label: `in ${days}d`, expired: false, soon: days <= 7 };
  const hrs = Math.max(1, Math.floor(diff / 3600000));
  return { label: `in ${hrs}h`, expired: false, soon: true };
}

export interface SparkBucket {
  labels: string[];
  counts: number[];
  total: number;
}

/** Buckets strictly real timestamps into the last 14 UTC calendar days (zero synthetic fills). */
export function bucketLast14Days(timestamps: Array<number | string | null | undefined>): SparkBucket {
  const now = new Date();
  const todayUtc = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate());
  const counts = new Array<number>(14).fill(0);
  const labels: string[] = [];
  for (let i = 13; i >= 0; i--) {
    const d = new Date(todayUtc - i * 86400000);
    labels.push(d.toISOString().slice(5, 10));
  }
  let total = 0;
  for (const raw of timestamps) {
    const ms = toMs(raw);
    if (ms === null) continue;
    const d = new Date(ms);
    const dayUtc = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
    const idx = 13 - Math.floor((todayUtc - dayUtc) / 86400000);
    if (idx >= 0 && idx < 14) {
      counts[idx] += 1;
      total += 1;
    }
  }
  return { labels, counts, total };
}

export interface KunTerm {
  key: "proximity" | "fs" | "commit";
  label: string;
  value: number | null;
  binding: boolean;
  tooltip: string;
}

export function computeKunThreeTerms(fig: {
  proximity_bits?: number | null;
  fs_bits?: number | null;
  commit_bits?: number | null;
}): { terms: KunTerm[]; minBits: number | null; maxBits: number } {
  const raw: Array<{ key: "proximity" | "fs" | "commit"; label: string; value: number | null; tooltip: string }> = [
    {
      key: "proximity",
      label: "PROXIMITY",
      value: typeof fig.proximity_bits === "number" && Number.isFinite(fig.proximity_bits) ? fig.proximity_bits : null,
      tooltip: "Query-phase proximity soundness term (figure.proximity_bits)",
    },
    {
      key: "fs",
      label: "FIAT-SHAMIR",
      value: typeof fig.fs_bits === "number" && Number.isFinite(fig.fs_bits) ? fig.fs_bits : null,
      tooltip: "Non-interactive Fiat-Shamir transcript bound (figure.fs_bits)",
    },
    {
      key: "commit",
      label: "COMMIT",
      value: typeof fig.commit_bits === "number" && Number.isFinite(fig.commit_bits) ? fig.commit_bits : null,
      tooltip: "Commit-phase soundness bound (figure.commit_bits)",
    },
  ];
  const finite = raw.map((r) => r.value).filter((v): v is number => v !== null);
  const minBits = finite.length > 0 ? Math.min(...finite) : null;
  const maxBits = finite.length > 0 ? Math.max(...finite) : 1;
  return {
    terms: raw.map((r) => ({ ...r, binding: minBits !== null && r.value === minBits })),
    minBits,
    maxBits,
  };
}

export function formatUtcClock(): string {
  const d = new Date();
  return [d.getUTCHours(), d.getUTCMinutes(), d.getUTCSeconds()]
    .map((n) => String(n).padStart(2, "0"))
    .join(":") + "Z";
}

export function chunkHex(val: string): string {
  const clean = val.trim();
  if (clean.length <= 24) return clean;
  return clean.match(/.{1,8}/g)?.join(" ") ?? clean;
}
