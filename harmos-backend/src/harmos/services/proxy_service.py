# -*- coding: utf-8 -*-
# Size: ~960 lines, on purpose. This is the proxy plane, not a module
# core — the F9 fix (the real env-keyed signer, lazy so a keyless gateway
# still boots), the live reachability board and the plane's two error
# dialects are the whole job. The file is the size those responsibilities
# honestly need, not a line target.
"""
Harmos Proxy Service — OpenAI-compatible public inference plane (Phase 23)
===========================================================================
USPTO Patent Application #63/915,788

Drops 8/9: the gateway's inference cascade, opened to the world behind
herald machine keys — every call sealed with a signed, hash-chained
receipt. This module owns the whole plane:

    KEYS       — mint / authenticate / list / revoke `hmk_` machine keys.
                 Raw keys are shown once at mint; only the SHA-256 digest
                 is stored (the OTP doctrine, applied to machines).

    CASCADE    — harmos-cascade resolves to the first configured leg:
                 Anthropic → OpenAI → local enclave (Ollama/vLLM). An
                 explicit model id (claude-*/gpt-*/local) pins one leg.
                 When NO leg is configured the answer is an honest 503,
                 never a deterministic-rules parrot wearing a chat
                 costume (the no-fake-data law applies to inference too).

    MODELS     — the listing is a live status board, not a config echo.
                 Each leg is probed for its model list and the configured
                 model must be on it: a provider that would 404 the
                 configured model is reported unavailable, with the probe
                 note saying exactly what was observed. A configured key
                 proves a credential exists — it proves nothing about
                 reachability.

    FIREWALL   — every call passes PromptFirewall before it costs a
                 token. A refused call still seals a receipt: the refusal
                 IS the response, and it is provable.

    RECEIPTS   — one row per call (approved, refused, or failed), sealed
                 via ExecutionReceipt + the gateway PQC signer and chained
                 (prev_hash → previous receipt_hash). The signer reads
                 HARMOS_PQC_PRIVATE_KEY — no settings seed, no default; a
                 gateway without a key refuses calls it cannot seal,
                 before they cost anything. Verification is public:
                 /v1/receipts/{id}/verify recomputes every hash, checks
                 the real signature, and walks the chain link.

    RATE LIMIT — per-key sliding window (PROXY_RATE_PER_MIN), in-memory
                 by design: a gateway restart resets the window, the
                 receipts keep the truth. 429 is honest; silent queuing
                 would not be.

Error doctrine: this plane speaks TWO error dialects. The completions
endpoint answers in the OpenAI shape ({"error": {message, type, code}})
because OpenAI SDKs parse exactly that. Key management answers in the
bazar shape ({"ok": false, error, message, context}) because the deck
parses exactly that. Each exception carries both renderings; the router
picks per surface.
"""
from __future__ import annotations

import asyncio
import json
import logging
import secrets
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from harmos.config import settings
from harmos.core.llm import PromptFirewall, TokenCostCalculator, llm_telemetry
from harmos.lib.merkle import KeyNotConfiguredError, PQCSigner
from harmos.lib.receipt import ConclaveVerdict, ExecutionReceipt
from harmos.models.bazar import BazarHeraldModel, sha512_hex, utc_now
from harmos.models.proxy import HeraldApiKeyModel, ProxyReceiptModel
from harmos.schemas.proxy import ChatCompletionIn
from harmos.services.bazar_auth import _OwnedSession

logger = logging.getLogger("harmos.proxy")


# ==============================================================================
# SECTION 0: ERRORS — one family, two wire dialects
# ==============================================================================

class ProxyError(Exception):
    """Base proxy-plane error. ``http_status`` + ``code`` are the machine
    contract; to_openai() renders the completions dialect, to_dict() the
    bazar dialect."""

    code = "proxy_error"
    http_status = 500
    error_type = "server_error"  # OpenAI taxonomy

    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.context = context or {}

    def to_dict(self) -> Dict[str, Any]:
        return {"ok": False, "error": self.code, "message": self.message,
                "context": self.context}

    def to_openai(self) -> Dict[str, Any]:
        err: Dict[str, Any] = {"message": self.message,
                               "type": self.error_type, "code": self.code}
        if self.context.get("receipt_id"):
            # The refusal/failure is sealed — the caller gets the proof.
            err["harmos_receipt_id"] = self.context["receipt_id"]
        return {"error": err}


class ProxyAuthError(ProxyError):
    code = "invalid_api_key"
    http_status = 401
    error_type = "authentication_error"


class ProxyRateError(ProxyError):
    code = "rate_limited"
    http_status = 429
    error_type = "rate_limit_error"


class ProxyFirewallError(ProxyError):
    code = "prompt_firewall"
    http_status = 403
    error_type = "content_policy_error"


class ProxyModelError(ProxyError):
    code = "invalid_model"
    http_status = 400
    error_type = "invalid_request_error"


class ProxyUpstreamError(ProxyError):
    code = "upstream_unavailable"
    http_status = 503
    error_type = "server_error"


class ProxySignerError(ProxyError):
    """The gateway has no signing key, so it cannot seal what it serves;
    the call is refused before it costs anything."""
    code = "signing_key_unavailable"
    http_status = 503
    error_type = "server_error"


class ProxyNotFoundError(ProxyError):
    code = "not_found"
    http_status = 404
    error_type = "invalid_request_error"


# ==============================================================================
# SECTION 1: RATE LIMITER — per-key sliding window, in-memory
# ==============================================================================

# Stage-7 (H-2/D99/C12): the in-process SlidingWindowLimiter is DELETED.
# One DB-backed store serves all planes; see harmos.lib.rate_window.
from harmos.lib.rate_window import STORE as _rate_store


class _ProxyRateAdapter:
    """Keeps the old call shape; state lives in the shared DB store."""

    async def check(self, key_id: str, limit: int) -> Tuple[bool, float]:
        return await _rate_store.check_own_session(
            f"proxy:{key_id}", limit, 60.0)


rate_limiter = _ProxyRateAdapter()


# ==============================================================================
# SECTION 2: KEY SERVICE — the herald's machine identity
# ==============================================================================

class KeyService:
    """Mint, authenticate, list, revoke. The raw key exists in memory for
    exactly one response; the row stores SHA-256 + display prefix."""

    MAX_KEYS_PER_HERALD = 10

    def hash_key(self, raw_key: str) -> str:
        return sha512_hex(raw_key.encode("utf-8"))

    async def mint(self, herald: BazarHeraldModel, label: str,
                   db: Optional[AsyncSession] = None
                   ) -> Tuple[HeraldApiKeyModel, str]:
        """Mint one key. Returns (row, RAW KEY) — the raw key is in this
        return value and nowhere else, ever again."""
        async with _OwnedSession(db) as (s, _):
            active = int((await s.execute(
                select(func.count(HeraldApiKeyModel.id)).where(
                    HeraldApiKeyModel.herald_id == herald.herald_id,
                    HeraldApiKeyModel.is_active.is_(True))
            )).scalar_one())
            if active >= self.MAX_KEYS_PER_HERALD:
                raise ProxyError(
                    f"a passport holds at most {self.MAX_KEYS_PER_HERALD} "
                    "live machine keys — revoke one first",
                    context={"max_keys": self.MAX_KEYS_PER_HERALD})

            raw = (settings.PROXY_KEY_PREFIX
                   + secrets.token_urlsafe(24))  # ~32 chars of entropy
            row = HeraldApiKeyModel(
                herald_id=herald.herald_id,
                key_sha256=self.hash_key(raw),
                key_prefix=raw[:12],
                label=label[:80],
            )
            s.add(row)
            await s.flush()
            logger.info("proxy key minted: %s for herald %s",
                        row.key_prefix, herald.herald_id)
            return row, raw

    async def authenticate(self, raw_key: str,
                           db: Optional[AsyncSession] = None
                           ) -> HeraldApiKeyModel:
        """Bearer hmk_… → the live key row. Constant-shape failure: wrong
        prefix, unknown digest, and revoked all read as invalid_api_key —
        which one is the caller's problem, not an oracle for an
        attacker's."""
        if not raw_key or not raw_key.startswith(settings.PROXY_KEY_PREFIX):
            raise ProxyAuthError(
                "this route needs a machine key — "
                "Authorization: Bearer hmk_…")
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(HeraldApiKeyModel).where(
                    HeraldApiKeyModel.key_sha256 == self.hash_key(raw_key))
            )).scalar_one_or_none()
            if row is None or not row.is_active:
                raise ProxyAuthError("the machine key is invalid or revoked")
            return row

    async def list_mine(self, herald: BazarHeraldModel,
                        db: Optional[AsyncSession] = None
                        ) -> List[HeraldApiKeyModel]:
        async with _OwnedSession(db) as (s, _):
            return list((await s.execute(
                select(HeraldApiKeyModel).where(
                    HeraldApiKeyModel.herald_id == herald.herald_id)
                .order_by(desc(HeraldApiKeyModel.created_at))
            )).scalars().all())

    async def revoke(self, herald: BazarHeraldModel, key_id: str,
                     db: Optional[AsyncSession] = None) -> HeraldApiKeyModel:
        """Flip is_active — the row stays (usage history is the herald's
        own audit trail)."""
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(HeraldApiKeyModel).where(
                    HeraldApiKeyModel.key_id == key_id,
                    HeraldApiKeyModel.herald_id == herald.herald_id)
            )).scalar_one_or_none()
            if row is None:
                raise ProxyNotFoundError("key not found on this passport")
            if row.is_active:
                row.is_active = False
                row.revoked_at = utc_now()
                await s.flush()
            return row

    async def record_call(self, key: HeraldApiKeyModel, tokens: int,
                          db: Optional[AsyncSession] = None) -> None:
        """Usage bookkeeping after a served call. Rendering convenience
        only — the receipts can rebuild these counters at any time."""
        async with _OwnedSession(db) as (s, _):
            row = await s.get(HeraldApiKeyModel, key.id)
            if row is not None:
                row.calls_total = int(row.calls_total or 0) + 1
                row.tokens_total = int(row.tokens_total or 0) + max(0, tokens)
                row.last_used_at = utc_now()
                await s.flush()


key_service = KeyService()


# ==============================================================================
# SECTION 3: THE RECEIPT SEAL — sign, chain, persist, verify
# ==============================================================================

def _canonical_request(body: ChatCompletionIn) -> str:
    """The request's sealed fingerprint input — canonical JSON, sorted
    keys, no whitespace drift."""
    return json.dumps({
        "model": body.model,
        "messages": [{"role": m.role, "content": m.content}
                     for m in body.messages],
        "max_tokens": body.max_tokens,
        "temperature": body.temperature,
        "top_p": body.top_p,
        "stop": body.stop,
    }, sort_keys=True, separators=(",", ":"))


class ReceiptService:
    """One sealed row per proxied call. The chain:
        manifest_hash  = sha512(canonical request)
        response_hash  = sha512(served completion text — "" when refused)
        merkle_root    = sha512(manifest | response | prev_hash)
        receipt_hash   = sha512(receipt_id | nonce | manifest | root | ts)
    prev_hash is the previous row's receipt_hash — delete or edit any
    row and every later root stops recomputing. The signature binds
    receipt_id + nonce + manifest + root via ExecutionReceipt.

    ML-DSA-87 signing is randomized: two receipts over the same call
    carry different, equally valid signatures, so identity lives in the
    committed fields, never in byte-comparing signatures.

    The signer is the real one from harmos.lib.merkle: it reads
    HARMOS_PQC_PRIVATE_KEY, or an explicit seed a caller passed, and
    the settings-seeded construction is gone. Resolution is deferred to
    the first seal so a keyless gateway still boots and the public
    verify endpoint still runs — the first attempt to seal without a
    key refuses the call instead of minting an unsealed receipt.
    """

    def __init__(self, seed_hex: Optional[str] = None) -> None:
        self._seed_hex = seed_hex
        self._signer: Optional[PQCSigner] = None

    def _resolve_signer(self) -> PQCSigner:
        if self._signer is None:
            self._signer = PQCSigner(seed_hex=self._seed_hex)
        return self._signer

    def require_signer(self) -> None:
        """Refuse work this gateway cannot seal — call it before a
        request costs a single upstream token."""
        try:
            self._resolve_signer()
        except KeyNotConfiguredError as exc:
            raise ProxySignerError(
                "HARMOS_PQC_PRIVATE_KEY is not set — this gateway "
                "cannot seal receipts, so it refuses the call rather "
                "than serve an answer it cannot prove",
            ) from exc

    async def _chain_head(self, s: AsyncSession) -> str:
        row = (await s.execute(
            select(ProxyReceiptModel.receipt_hash)
            .order_by(desc(ProxyReceiptModel.id)).limit(1)
        )).scalar_one_or_none()
        return row or ""

    async def seal(self, *, herald_id: str, key_id: str,
                   body: ChatCompletionIn, model_served: str,
                   provider: str, outcome: str, response_text: str,
                   prompt_tokens: int, completion_tokens: int,
                   latency_ms: float, cost_usd: float,
                   db: Optional[AsyncSession] = None
                   ) -> ProxyReceiptModel:
        """Write the receipt. Called on EVERY terminal path — approval,
        firewall refusal, upstream failure. A call without a receipt is
        a call that never happened; the proxy has no silent paths."""
        self.require_signer()
        signer = self._resolve_signer()
        async with _OwnedSession(db) as (s, _):
            prev_hash = await self._chain_head(s)
            manifest_hash = sha512_hex(_canonical_request(body).encode())
            response_hash = sha512_hex((response_text or "").encode())
            merkle_root = sha512_hex(
                f"{manifest_hash}|{response_hash}|{prev_hash}".encode())

            receipt_id = f"rcpt_{secrets.token_hex(12)}"
            verdict = ConclaveVerdict(
                status=outcome.upper(),
                confidence_score=100 if outcome == "approved" else 0,
                red_team_risk=95 if outcome == "firewall_refused" else 0,
                compliance_risk=0,
                reality_check_status="SEALED",
                reasoning=(
                    "Proxied completion served and sealed."
                    if outcome == "approved" else
                    "Proxied call refused/failed — the refusal is sealed "
                    "with the same rigor as an approval."))
            receipt = ExecutionReceipt.create_and_sign(
                receipt_id=receipt_id,
                agent_id=herald_id,
                action={
                    "type": "proxy_chat_completion",
                    "model_requested": body.model,
                    "model_served": model_served,
                    "provider": provider,
                    "key_id": key_id,
                },
                verdict=verdict,
                manifest_hash=manifest_hash,
                merkle_root=merkle_root,
                signer=signer,
            )
            signed = receipt.to_dict()

            row = ProxyReceiptModel(
                receipt_id=receipt_id,
                herald_id=herald_id,
                key_id=key_id,
                model_requested=body.model,
                model_served=model_served,
                provider=provider,
                outcome=outcome,
                manifest_hash=manifest_hash,
                response_hash=response_hash,
                merkle_root=merkle_root,
                prev_hash=prev_hash,
                receipt_hash=sha512_hex(
                    f"{receipt_id}|{receipt.nonce}|{manifest_hash}"
                    f"|{merkle_root}|{receipt.timestamp}".encode()),
                nonce=receipt.nonce,
                signature=signed["cryptographic_attestation"]["signature"],
                public_key=signed["cryptographic_attestation"]["public_key"],
                signed_at=receipt.timestamp,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=latency_ms,
                cost_usd=cost_usd,
            )
            s.add(row)
            await s.flush()
            return row

    async def get(self, receipt_id: str,
                  db: Optional[AsyncSession] = None
                  ) -> ProxyReceiptModel:
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(ProxyReceiptModel).where(
                    ProxyReceiptModel.receipt_id == receipt_id)
            )).scalar_one_or_none()
            if row is None:
                raise ProxyNotFoundError("receipt not found")
            return row

    async def list_for_herald(self, herald_id: str, limit: int = 25,
                              db: Optional[AsyncSession] = None
                              ) -> List[ProxyReceiptModel]:
        async with _OwnedSession(db) as (s, _):
            return list((await s.execute(
                select(ProxyReceiptModel).where(
                    ProxyReceiptModel.herald_id == herald_id)
                .order_by(desc(ProxyReceiptModel.created_at))
                .limit(max(1, min(int(limit), 100)))
            )).scalars().all())

    async def verify(self, receipt_id: str,
                     db: Optional[AsyncSession] = None
                     ) -> Dict[str, Any]:
        """Public re-verification — no token, no herald check. Whoever
        holds the receipt id may check the math. Every check is reported
        SEPARATELY: a receipt can fail one and pass others, and the
        honest answer names which."""
        async with _OwnedSession(db) as (s, _):
            row = (await s.execute(
                select(ProxyReceiptModel).where(
                    ProxyReceiptModel.receipt_id == receipt_id)
            )).scalar_one_or_none()
            if row is None:
                raise ProxyNotFoundError("receipt not found")

            # 1. Merkle root recomputation from stored fields
            recomputed_root = sha512_hex(
                f"{row.manifest_hash}|{row.response_hash}"
                f"|{row.prev_hash}".encode())
            root_ok = secrets.compare_digest(recomputed_root,
                                             row.merkle_root)

            # 2. Receipt hash recomputation (row integrity)
            recomputed_hash = sha512_hex(
                f"{row.receipt_id}|{row.nonce}|{row.manifest_hash}"
                f"|{row.merkle_root}|{row.signed_at}".encode())
            hash_ok = secrets.compare_digest(recomputed_hash,
                                             row.receipt_hash)

            # 3. Signature check. The digest is the one the gateway
            #    sealed at serve time, and the verification is the real
            #    signer's static check — it fails closed on every path,
            #    so a signature that does not verify is reported, never
            #    excused. (The receipt object's own code-manifest check
            #    does not apply here: this plane's manifest_hash is a
            #    request fingerprint, so the signature is checked
            #    directly against the sealed digest.)
            sig_ok = PQCSigner.verify_signature_static(
                f"{row.receipt_id}:{row.nonce}:{row.manifest_hash}"
                f":{row.merkle_root}",
                row.signature, row.public_key)

            # 4. Chain link: prev_hash must equal the previous row's
            #    receipt_hash (or "" for the genesis receipt)
            chain_ok = True
            if row.prev_hash:
                prev = (await s.execute(
                    select(ProxyReceiptModel.receipt_hash)
                    .where(ProxyReceiptModel.receipt_hash == row.prev_hash)
                )).scalar_one_or_none()
                chain_ok = prev is not None

            return {
                "ok": True,
                "receipt_id": row.receipt_id,
                "valid": root_ok and hash_ok and sig_ok and chain_ok,
                "checks": {
                    "merkle_root_recomputed": root_ok,
                    "receipt_hash_recomputed": hash_ok,
                    "signature_valid": sig_ok,
                    "chain_link_valid": chain_ok,
                },
                "signature_scheme": "ML-DSA-87 (gateway PQC signer)",
                "attestation_backing": attestation_backing(sig_ok),
                "external_anchor": None,
                "receipt": row.to_dict(),
                "verified_at": utc_now(),
            }


receipt_service = ReceiptService()


# ==============================================================================
# SECTION 4: THE CASCADE — provider legs, honest fallthrough, live probes
# ==============================================================================

async def _call_anthropic(body: ChatCompletionIn, model: str,
                          max_tokens: int) -> Dict[str, Any]:
    """Anthropic Messages API, messages-shaped (the core.llm adapters are
    prompt/system-shaped for the Conclave; the proxy speaks chat)."""
    import httpx
    system = "\n".join(m.content for m in body.messages
                       if m.role == "system")
    turns = [{"role": m.role, "content": m.content}
             for m in body.messages if m.role != "system"]
    payload: Dict[str, Any] = {"model": model, "max_tokens": max_tokens,
                               "messages": turns}
    if system:
        payload["system"] = system
    if body.temperature is not None:
        payload["temperature"] = body.temperature
    if body.top_p is not None:
        payload["top_p"] = body.top_p
    if body.stop:
        payload["stop_sequences"] = body.stop

    start = time.perf_counter()
    async with httpx.AsyncClient(
            timeout=settings.PROXY_UPSTREAM_TIMEOUT) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.ANTHROPIC_API_KEY,
                     "anthropic-version": "2023-06-01"},
            json=payload)
        resp.raise_for_status()
        data = resp.json()
    latency = round((time.perf_counter() - start) * 1000.0, 2)

    content = "".join(b.get("text", "") for b in data.get("content", [])
                      if isinstance(b, dict))
    usage = data.get("usage") or {}
    in_t = int(usage.get("input_tokens") or
               TokenCostCalculator.estimate_tokens(system + " ".join(
                   m.content for m in body.messages)))
    out_t = int(usage.get("output_tokens") or
                TokenCostCalculator.estimate_tokens(content))
    return {
        "content": content, "model": model, "provider": "anthropic",
        "prompt_tokens": in_t, "completion_tokens": out_t,
        "latency_ms": latency,
        "cost_usd": TokenCostCalculator.calculate_cost(model, in_t, out_t),
    }


async def _call_openai_compatible(url: str, api_key: str,
                                   body: ChatCompletionIn, model: str,
                                   max_tokens: int,
                                   provider: str) -> Dict[str, Any]:
    """One code path serves both the OpenAI leg and the local enclave
    leg (Ollama/vLLM speak the OpenAI chat schema)."""
    import httpx
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": m.role, "content": m.content}
                     for m in body.messages],
        "max_tokens": max_tokens,
    }
    if body.temperature is not None:
        payload["temperature"] = body.temperature
    if body.top_p is not None:
        payload["top_p"] = body.top_p
    if body.stop:
        payload["stop"] = body.stop

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    start = time.perf_counter()
    async with httpx.AsyncClient(
            timeout=settings.PROXY_UPSTREAM_TIMEOUT) as client:
        resp = await client.post(f"{url.rstrip('/')}/chat/completions",
                                 headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    latency = round((time.perf_counter() - start) * 1000.0, 2)

    choices = data.get("choices") or []
    content = ""
    if choices:
        content = str((choices[0].get("message") or {}).get("content")
                      or "")
    usage = data.get("usage") or {}
    in_t = int(usage.get("prompt_tokens") or
               TokenCostCalculator.estimate_tokens(
                   " ".join(m.content for m in body.messages)))
    out_t = int(usage.get("completion_tokens") or
                TokenCostCalculator.estimate_tokens(content))
    cost = (TokenCostCalculator.calculate_cost(model, in_t, out_t)
            if provider == "openai" else 0.0)
    return {
        "content": content, "model": model, "provider": provider,
        "prompt_tokens": in_t, "completion_tokens": out_t,
        "latency_ms": latency, "cost_usd": cost,
    }


class CascadeLeg:
    """A named, configured-or-not cascade leg. ``configured`` is computed
    at call time from settings — env changes need no code change (the
    Key-Day doctrine). Configured is not reachable: it means a
    credential exists, and the status board probes before it says
    more."""

    def __init__(self, name: str, provider: str, model: str,
                 configured: bool):
        self.name = name
        self.provider = provider
        self.model = model
        self.configured = configured


def _all_legs() -> List[CascadeLeg]:
    """The three-leg lineup with live configuration flags, unfiltered —
    the status board shows every leg, not just the live ones."""
    return [
        CascadeLeg("anthropic", "anthropic",
                   settings.ANTHROPIC_DEFAULT_MODEL,
                   bool(settings.ANTHROPIC_API_KEY)),
        CascadeLeg("openai", "openai",
                   settings.OPENAI_DEFAULT_MODEL,
                   bool(settings.OPENAI_API_KEY)),
        CascadeLeg("local", "local_enclave",
                   settings.PROXY_LOCAL_MODEL,
                   bool(settings.PROXY_LOCAL_URL)),
    ]


def resolve_cascade(requested: str) -> List[CascadeLeg]:
    """Model id → ordered legs. The alias `harmos-cascade` walks every
    configured leg in sovereign order; an explicit id pins its leg — and
    a pin on an unconfigured leg is excluded too, so the honest 503
    answers instead of a doomed upstream call (calling an unconfigured
    provider is a slower way to say 503)."""
    req = (requested or "harmos-cascade").strip().lower()

    if req in ("harmos-cascade", "harmos", "auto"):
        return [leg for leg in _all_legs() if leg.configured]

    leg: CascadeLeg
    if req.startswith("claude"):
        leg = CascadeLeg("anthropic", "anthropic", requested,
                         bool(settings.ANTHROPIC_API_KEY))
    elif req.startswith(("gpt", "o1", "o3", "chatgpt")):
        leg = CascadeLeg("openai", "openai", requested,
                         bool(settings.OPENAI_API_KEY))
    elif req in ("local", "enclave") or req == settings.PROXY_LOCAL_MODEL.lower():
        leg = CascadeLeg("local", "local_enclave",
                         settings.PROXY_LOCAL_MODEL,
                         bool(settings.PROXY_LOCAL_URL))
    else:
        raise ProxyModelError(
            f"unknown model '{requested}' — served ids: harmos-cascade, "
            f"claude-*, gpt-*, local",
            context={"served": ["harmos-cascade", "claude-*", "gpt-*",
                                "local"]})
    return [leg] if leg.configured else []


_PROBE_TIMEOUT_S: float = 4.0


def _probe_target(leg: CascadeLeg) -> Tuple[str, Dict[str, str]]:
    """The model-list URL and headers a leg answers with when it is alive."""
    if leg.provider == "anthropic":
        return ("https://api.anthropic.com/v1/models",
                {"x-api-key": settings.ANTHROPIC_API_KEY,
                 "anthropic-version": "2023-06-01"})
    if leg.provider == "openai":
        return ("https://api.openai.com/v1/models",
                {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"})
    return (f"{settings.PROXY_LOCAL_URL.rstrip('/')}/models", {})


async def _probe_leg(leg: CascadeLeg) -> Dict[str, Any]:
    """Observe reachability instead of inferring it from configuration.

    A configured key proves a credential exists — nothing else. The
    probe asks the provider for its model list and requires the
    configured model to be on it. A 404, a connection that never
    answers, or a list that omits the configured model (the same 404
    one completion call later) all report not reachable. The probe
    note says what was observed; the board never claims what the
    configuration merely implies.
    """
    import httpx
    observed: Dict[str, Any] = {
        "leg": leg.name, "provider": leg.provider, "model": leg.model,
        "configured": leg.configured,
    }
    if not leg.configured:
        return {**observed, "reachable": False,
                "probe": "skipped: the leg is not configured on this gateway"}
    url, headers = _probe_target(leg)
    try:
        async with httpx.AsyncClient(timeout=_PROBE_TIMEOUT_S) as client:
            resp = await client.get(url, headers=headers)
    except Exception as exc:  # noqa: BLE001 — an unprobed leg is a fact, not a crash
        return {**observed, "reachable": False,
                "probe": f"no answer ({type(exc).__name__})"}
    if resp.status_code == 404:
        # A provider that returns 404 for the configured model is not
        # reachable, and the board must not claim otherwise.
        return {**observed, "reachable": False,
                "probe": "provider answered 404 — the configured model "
                         "is not reachable"}
    if resp.status_code != 200:
        return {**observed, "reachable": False,
                "probe": f"provider answered {resp.status_code}"}
    try:
        listed = [str(entry.get("id"))
                  for entry in (resp.json().get("data") or [])
                  if isinstance(entry, dict)]
    except Exception:
        return {**observed, "reachable": False,
                "probe": "provider answered 200 but the model list "
                         "was unreadable"}
    if leg.model not in listed:
        return {**observed, "reachable": False,
                "probe": "model list answered without the configured "
                         "model — a completion call would 404"}
    return {**observed, "reachable": True,
            "probe": "provider answered and lists the configured model"}


# ==============================================================================
# SECTION 5: THE PROXY SERVICE — one call, one receipt, no silent paths
# ==============================================================================

class ProxyService:
    """The completions orchestrator. Every terminal path — approved,
    refused, failed — seals a receipt BEFORE the answer leaves."""

    async def models_list(self) -> Dict[str, Any]:
        """GET /v1/proxy/models — the OpenAI list shape as a live board.

        ``available`` is an observation, not a configuration echo: every
        leg is probed for its model list and the configured model must
        be on it. A provider that would 404 the configured model is
        reported unavailable with the probe note saying exactly that,
        and an unconfigured leg appears on the board as unavailable
        rather than being silently omitted.
        """
        probes = await asyncio.gather(
            *(_probe_leg(leg) for leg in _all_legs()))
        data: List[Dict[str, Any]] = [{
            "id": "harmos-cascade",
            "object": "model",
            "owned_by": "harmos",
            "available": any(p["reachable"] for p in probes),
            "configured": any(p["configured"] for p in probes),
            "cascade_legs": [p["leg"] for p in probes if p["configured"]],
        }]
        owned_by = {"anthropic": "anthropic", "openai": "openai"}
        for p in probes:
            data.append({
                "id": ("local" if p["provider"] == "local_enclave"
                       else p["model"]),
                "object": "model",
                "owned_by": owned_by.get(p["provider"], "harmos-enclave"),
                "available": p["reachable"],
                "configured": p["configured"],
                "probe": p["probe"],
            })
        return {"object": "list", "data": data}

    async def complete(self, key: HeraldApiKeyModel,
                       body: ChatCompletionIn) -> Dict[str, Any]:
        """The one pipeline: seal contract → rate limit → firewall →
        cascade → seal.

        The receipt seals before the response returns, so the response
        can carry the receipt id — proof is part of the payload, not a
        follow-up call."""

        # ── 0. The seal contract ─────────────────────────────────────
        # A call this gateway cannot seal is refused before it costs
        # anything — no key, no proofs, no service.
        receipt_service.require_signer()

        # ── 1. Rate limit ───────────────────────────────────────────
        allowed, retry_after = await rate_limiter.check(
            key.key_id, settings.PROXY_RATE_PER_MIN)
        if not allowed:
            raise ProxyRateError(
                f"machine key rate limit: {settings.PROXY_RATE_PER_MIN}"
                f"/min — retry in {retry_after}s",
                context={"retry_after_s": retry_after})

        # ── 2. Firewall — before a single token is paid for ──────────
        joined = "\n".join(m.content for m in body.messages)
        is_attack, pattern, risk = PromptFirewall.scan_prompt(joined)
        if is_attack:
            row = await receipt_service.seal(
                herald_id=key.herald_id, key_id=key.key_id, body=body,
                model_served="none", provider="firewall",
                outcome="firewall_refused", response_text="",
                prompt_tokens=0, completion_tokens=0,
                latency_ms=0.0, cost_usd=0.0)
            logger.warning("[PROXY_FIREWALL] refused %s via %s: %s",
                           key.key_prefix, key.herald_id, pattern)
            raise ProxyFirewallError(
                "the prompt tripped the sovereign firewall — the refusal "
                "is sealed and verifiable",
                context={"receipt_id": row.receipt_id,
                         "risk_score": risk})

        max_tokens = min(int(body.max_tokens or 1024),
                         settings.PROXY_MAX_TOKENS_CAP)

        # ── 3. Cascade — first configured leg that answers ───────────
        legs = resolve_cascade(body.model)
        if not legs:
            row = await receipt_service.seal(
                herald_id=key.herald_id, key_id=key.key_id, body=body,
                model_served="none", provider="none",
                outcome="upstream_error", response_text="",
                prompt_tokens=0, completion_tokens=0,
                latency_ms=0.0, cost_usd=0.0)
            raise ProxyUpstreamError(
                "no inference leg is configured on this gateway — the "
                "honest answer is 503, not a rules-engine parrot",
                context={"receipt_id": row.receipt_id})

        errors: List[str] = []
        for leg in legs:
            try:
                if leg.provider == "anthropic":
                    result = await _call_anthropic(body, leg.model,
                                                   max_tokens)
                elif leg.provider == "openai":
                    result = await _call_openai_compatible(
                        "https://api.openai.com/v1",
                        settings.OPENAI_API_KEY, body, leg.model,
                        max_tokens, "openai")
                else:
                    result = await _call_openai_compatible(
                        settings.PROXY_LOCAL_URL, "", body, leg.model,
                        max_tokens, "local_enclave")
                break
            except Exception as exc:  # noqa: BLE001 — cascade means trying
                logger.warning("[PROXY_CASCADE] leg %s failed: %s",
                               leg.name, exc)
                errors.append(f"{leg.name}: {exc}")
        else:
            row = await receipt_service.seal(
                herald_id=key.herald_id, key_id=key.key_id, body=body,
                model_served="none", provider="none",
                outcome="upstream_error", response_text="",
                prompt_tokens=0, completion_tokens=0,
                latency_ms=0.0, cost_usd=0.0)
            raise ProxyUpstreamError(
                "every configured inference leg failed — the failure is "
                "sealed with the same rigor as an answer",
                context={"receipt_id": row.receipt_id,
                         "legs_tried": errors})

        # ── 4. Seal the approval ────────────────────────────────────
        row = await receipt_service.seal(
            herald_id=key.herald_id, key_id=key.key_id, body=body,
            model_served=result["model"], provider=result["provider"],
            outcome="approved", response_text=result["content"],
            prompt_tokens=result["prompt_tokens"],
            completion_tokens=result["completion_tokens"],
            latency_ms=result["latency_ms"], cost_usd=result["cost_usd"])

        await key_service.record_call(
            key, result["prompt_tokens"] + result["completion_tokens"])
        llm_telemetry.record_call(
            provider=result["provider"], model=result["model"],
            input_tokens=result["prompt_tokens"],
            output_tokens=result["completion_tokens"],
            cost_usd=result["cost_usd"],
            latency_ms=result["latency_ms"])

        # ── 5. The OpenAI-shaped answer, receipt attached ────────────
        return {
            "id": f"chatcmpl-{secrets.token_hex(12)}",
            "object": "chat.completion",
            "created": int(utc_now()),
            "model": result["model"],
            "choices": [{
                "index": 0,
                "message": {"role": "assistant",
                            "content": result["content"]},
                "finish_reason": "stop",
            }],
            "usage": {
                "prompt_tokens": result["prompt_tokens"],
                "completion_tokens": result["completion_tokens"],
                "total_tokens": (result["prompt_tokens"]
                                 + result["completion_tokens"]),
            },
            # The sovereign extension — OpenAI clients ignore unknown
            # fields; harmos clients verify.
            "harmos": {
                "receipt_id": row.receipt_id,
                "manifest_hash": row.manifest_hash,
                "merkle_root": row.merkle_root,
                "signature": row.signature,
                "public_key": row.public_key,
                "signature_scheme": "ML-DSA-87",
                "provider_served": result["provider"],
                "latency_ms": result["latency_ms"],
                "verify_url": f"/v1/receipts/{row.receipt_id}/verify",
            },
        }


proxy_service = ProxyService()


__all__ = [
    # Errors
    "ProxyError", "ProxyAuthError", "ProxyRateError", "ProxyFirewallError",
    "ProxyModelError", "ProxyUpstreamError", "ProxyNotFoundError",
    "ProxySignerError",
    # Machinery
    "rate_limiter",
    "KeyService", "key_service",
    "ReceiptService", "receipt_service",
    "CascadeLeg", "resolve_cascade",
    "ProxyService", "proxy_service",
]


def attestation_backing(signature_verified: bool) -> str:
    """The evidence label for a proxy receipt, derived from its signature check.

    A proxy receipt is ML-DSA-87 signed and has no rail anchor. A verified
    signature is labelled MLDSA87. An unverified one is labelled NONE. The
    rail-anchored label is not assigned here: no proxy receipt is anchored, and
    a label must describe the evidence that actually exists.
    """
    return "MLDSA87" if signature_verified else "NONE"
