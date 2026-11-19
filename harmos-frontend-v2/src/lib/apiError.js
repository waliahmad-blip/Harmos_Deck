export class HarmosApiError extends Error {
  constructor(message, meta = {}) {
    super(message);
    this.name = "HarmosApiError";
    this.status = typeof meta.status === "number" ? meta.status : 0;
    this.code = meta.code;
    this.context = meta.context;
    this.retryAfterS = typeof meta.retryAfterS === "number" ? meta.retryAfterS : null;
    this.path = typeof meta.path === "string" ? meta.path : "";
  }
}

function headerValue(headers, name) {
  if (!headers) return null;
  if (typeof headers.get === "function") return headers.get(name);
  if (typeof headers === "object") {
    return headers[name] ?? headers[name.toLowerCase()] ?? null;
  }
  return null;
}

export function findRetryAfterS(payload, headers) {
  const raw = headerValue(headers, "Retry-After");
  if (typeof raw === "string" && raw.trim() !== "") {
    const n = Number(raw);
    if (Number.isFinite(n) && n >= 0) return Math.ceil(n);
    const date = Date.parse(raw);
    if (!Number.isNaN(date)) {
      const seconds = Math.ceil((date - Date.now()) / 1000);
      return seconds > 0 ? seconds : 0;
    }
  }
  const seen = new Set();
  function walk(value, depth) {
    if (depth > 6 || !value || typeof value !== "object" || seen.has(value)) return null;
    seen.add(value);
    const direct = value.retry_after_s ?? value.retry_after ?? value.retryAfterS;
    if (typeof direct === "number" && Number.isFinite(direct) && direct >= 0) return Math.ceil(direct);
    if (typeof direct === "string" && direct.trim() !== "") {
      const n = Number(direct);
      if (Number.isFinite(n) && n >= 0) return Math.ceil(n);
    }
    for (const key of Object.keys(value)) {
      const found = walk(value[key], depth + 1);
      if (found !== null) return found;
    }
    return null;
  }
  return walk(payload, 0);
}

export function hasContentCorrupt(payload) {
  const seen = new Set();
  function walk(value, depth) {
    if (depth > 6 || !value || typeof value !== "object" || seen.has(value)) return false;
    seen.add(value);
    if (Array.isArray(value)) {
      const limit = Math.min(value.length, 50);
      for (let i = 0; i < limit; i++) {
        if (walk(value[i], depth + 1)) return true;
      }
      return false;
    }
    if (value.content_corrupt === true) return true;
    for (const key of Object.keys(value)) {
      if (walk(value[key], depth + 1)) return true;
    }
    return false;
  }
  return walk(payload, 0);
}
