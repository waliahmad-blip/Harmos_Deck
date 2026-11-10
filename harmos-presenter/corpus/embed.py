"""HARMOS PRESENTER - EMBEDDINGS (noorix-embed via the gateway).

File 11 of the presenter build. VOICE_PRESENTER §3 line 51 is the
authority: 'corpus/embed.py # embed + upsert with metadata'.

Design, binding (§4, the gateway law, read from disk 2026-11-10):
1. ONE CLIENT MODULE PER ROUTE OWNS ITS CONNECTION - this is the
   embedding route's client. Base URL and model name are
   CALLER-SUPPLIED named slots (settings owns them; refresh.py
   passes them); nothing is hardcoded, no host, no port.
2. NEVER Ollama's port directly - the noorix gateway's
   OpenAI-compatible /embeddings endpoint only. Stdlib urllib;
   no third-party client.
3. NO AUTH HEADER BY DEFAULT (vetoable 2026-11-10): VOICE_PRESENTER
   carries no gateway-key concept (its only key slot is TTS's).
   If the founder's nk1 answer is yes, settings gains
   GATEWAY_KEY_ENV and ONE header line lands in _http_embed -
   flagged here, never guessed.
4. INJECTABLE EMBEDDER (the feed-loader law): embed_fn=None uses
   the plain stdlib POST; batteries inject fakes and run fully
   offline. The live gateway call is operational, never a test.
5. EMBED_BATCH_MAX 64: the corpus embeds in <=64-text requests,
   internally; results reassemble in input order. One HTTP round
   trip per batch - the corpus is never embedded one text at a
   time, and the query side (search.py, file 14) calls embed_texts
   once per question (governor 2.1.1).
6. RESPONSE VALIDATION, fail-closed and named: 'data' present,
   one embedding per input (by 'index' when the gateway sends
   indices - order is RESTORED, never trusted), finite floats,
   non-zero vectors. A refusal names the batch and the defect.
7. UPSERT THROUGH THE STORE (§3 line 51's '+ upsert'): this module
   embeds and hands chunks + vectors to store.upsert_chunks -
   atomic, replace-by-uid, dim-checked there. embed.py owns the
   route; the store owns persistence; neither leaks into the other.
8. NO CLOCKS: same inputs -> same outputs, same store state.
"""
from __future__ import annotations

import json
import math
import urllib.request
from pathlib import Path

from .chunking import Chunk
from .store import upsert_chunks

__all__ = ["EMBED_BATCH_MAX", "EmbedError", "build_request_payload",
           "embed_texts", "embed_and_upsert"]

EMBED_BATCH_MAX = 64

_UA = "harmos-presenter-embed/1.0 (noorix gateway, OpenAI-compatible)"


class EmbedError(RuntimeError):
    """The embedding route refused or the gateway answered badly."""


def build_request_payload(texts: list[str], model: str) -> dict:
    """The OpenAI-compatible request body. Pure, battery-testable."""
    return {"model": model, "input": list(texts)}


def _http_embed(texts: list[str], *, base_url: str, model: str,
                timeout: float) -> dict:
    """One plain POST to the gateway. No auth header (design note 3)."""
    url = base_url.rstrip("/") + "/embeddings"
    body = json.dumps(build_request_payload(texts, model)).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json", "User-Agent": _UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _validate_texts(texts: object, label: str) -> list[str]:
    if not isinstance(texts, (list, tuple)) or len(texts) == 0:
        raise EmbedError(
            f"{label}: texts must be a non-empty list, got "
            f"{type(texts).__name__}"
        )
    for i, t in enumerate(texts):
        if not isinstance(t, str) or not t.strip():
            raise EmbedError(f"{label}: texts[{i}] is not a non-empty "
                             f"string: {t!r}")
    return list(texts)


def _parse_embeddings(response: object, expected: int,
                      label: str) -> list[list[float]]:
    """Fail-closed parse of one batch's response, order RESTORED."""
    if not isinstance(response, dict) or "data" not in response:
        raise EmbedError(
            f"{label}: response is not an object with 'data': "
            f"{type(response).__name__}"
        )
    data = response["data"]
    if not isinstance(data, list) or len(data) != expected:
        raise EmbedError(
            f"{label}: expected {expected} embeddings, got "
            f"{len(data) if isinstance(data, list) else 'non-list'}"
        )
    indexed: list[tuple[int, list[float]]] = []
    for i, item in enumerate(data):
        if not isinstance(item, dict) or "embedding" not in item:
            raise EmbedError(f"{label}: data[{i}] lacks 'embedding'")
        raw = item["embedding"]
        if not isinstance(raw, (list, tuple)) or len(raw) == 0:
            raise EmbedError(f"{label}: data[{i}].embedding is empty")
        for j, x in enumerate(raw):
            if not isinstance(x, (int, float)) or not math.isfinite(x):
                raise EmbedError(
                    f"{label}: data[{i}].embedding[{j}] is not finite: "
                    f"{x!r}")
        if not any(x != 0.0 for x in raw):
            raise EmbedError(f"{label}: data[{i}].embedding is a zero "
                             "vector - no direction, refused")
        index = item.get("index", i)
        if not isinstance(index, int):
            raise EmbedError(f"{label}: data[{i}].index is not an int: "
                             f"{index!r}")
        indexed.append((index, [float(x) for x in raw]))
    indexed.sort(key=lambda t: t[0])
    if [idx for idx, _ in indexed] != list(range(expected)):
        raise EmbedError(
            f"{label}: response indices are not a permutation of "
            f"0..{expected - 1} - order cannot be restored"
        )
    return [vec for _, vec in indexed]


def embed_texts(texts: list[str], *, base_url: str, model: str,
                timeout: float = 60.0, batch_max: int = EMBED_BATCH_MAX,
                embed_fn=None) -> list[list[float]]:
    """Embed texts through the gateway, in input order, batched.

    embed_fn: injectable (design note 4) - same contract as
    _http_embed: (texts, *, base_url, model, timeout) -> response
    dict. None = the plain stdlib POST. Batteries inject fakes and
    never touch the network.
    """
    label = "embed_texts(...)"
    texts = _validate_texts(texts, label)
    if not isinstance(base_url, str) or not base_url.strip():
        raise EmbedError(f"{label}: base_url must be a non-empty string "
                         f"(a settings slot), got {base_url!r}")
    if not isinstance(model, str) or not model.strip():
        raise EmbedError(f"{label}: model must be a non-empty string "
                         f"(a settings slot), got {model!r}")
    if not isinstance(batch_max, int) or isinstance(batch_max, bool) \
            or batch_max <= 0:
        raise EmbedError(f"{label}: batch_max must be a positive int, "
                         f"got {batch_max!r}")
    fetch = embed_fn if embed_fn is not None else _http_embed
    out: list[list[float]] = []
    for start in range(0, len(texts), batch_max):
        batch = texts[start:start + batch_max]
        batch_label = f"{label}: batch[{start}:{start + len(batch)}]"
        try:
            response = fetch(batch, base_url=base_url, model=model,
                             timeout=timeout)
        except EmbedError:
            raise
        except Exception as exc:
            raise EmbedError(
                f"{batch_label}: the gateway call failed: "
                f"{type(exc).__name__}: {exc}") from exc
        out.extend(_parse_embeddings(response, len(batch), batch_label))
    return out


def embed_and_upsert(conn, chunks: list[Chunk], *, base_url: str,
                     model: str, timeout: float = 60.0,
                     batch_max: int = EMBED_BATCH_MAX,
                     embed_fn=None) -> None:
    """§3 line 51: embed + upsert with metadata (design note 7).

    Embeds each chunk's text through the gateway and hands chunks
    + vectors to store.upsert_chunks - atomic, replace-by-uid,
    dim-checked there (store.py, file 10). This route owns the
    connection; the store owns persistence.
    """
    if not chunks:
        raise EmbedError("embed_and_upsert(...): no chunks to embed - "
                         "refusing an empty ingest")
    vectors = embed_texts([c.text for c in chunks], base_url=base_url,
                          model=model, timeout=timeout,
                          batch_max=batch_max, embed_fn=embed_fn)
    upsert_chunks(conn, chunks, vectors)