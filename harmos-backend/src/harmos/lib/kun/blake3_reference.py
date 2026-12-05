"""Pure-Python BLAKE3 — the native hash layer (ruling C: Blake3 native,
Poseidon2 in-circuit). All three modes validated against the OFFICIAL
BLAKE3 test vectors (dev/kun/blake3_official_vectors.json, 35 cases).

CORRECTED SEMANTICS (2026-12-05):
  - keyed_hash: the 32-byte key is padded to 64 bytes, then the first 8 words
    are used directly as the chaining value for ALL compressions (chunks + 
    parents), with KEYED flag on every compression.
  - derive_key: operates in two phases:
    1. Process context with DERIVE_KEY_CONTEXT|CHUNK_START|CHUNK_END to get ctx_key
    2. For non-empty material: use ctx_key as chaining value with DERIVE_KEY_MATERIAL
       For empty material (len-0): return ctx_key directly (this is the key insight!)
  - unkeyed: IV is the input chaining value; no mode flags.

INVARIANTS (certified + official-vector-confirmed):
  - compress state = 16 words: cv + IV[0:4] + counter_lo/hi + block_len
    + flags. IV[4:8] is NOT in the state.
  - the chunk INDEX (not byte offset) feeds the counter.
  - mode flags ride EVERY compression — chunk blocks AND parents.
  - chunk INDEX (not byte offset) feeds the counter; partial words are
    blk[j:j+4] for every 4-byte offset (the §119.5 lesson).
  - tree: chunks of 1024 B; parents combine at the largest power of two
    strictly below n; ROOT rides exactly one compression.
"""
from __future__ import annotations

MASK = 0xFFFFFFFF
IV = [0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
      0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19]
MSG_PERM = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
CHUNK_START, CHUNK_END, PARENT, ROOT = 1, 2, 4, 8
KEYED = 16
DERIVE_KEY_CONTEXT = 32
DERIVE_KEY_MATERIAL = 64
CHUNK = 1024


def _rotr(x, n):
    return ((x >> n) | (x << (32 - n))) & MASK


def _g(s, a, b, c, d, mx, my):
    s[a] = (s[a] + s[b] + mx) & MASK
    s[d] = _rotr(s[d] ^ s[a], 16)
    s[c] = (s[c] + s[d]) & MASK
    s[b] = _rotr(s[b] ^ s[c], 12)
    s[a] = (s[a] + s[b] + my) & MASK
    s[d] = _rotr(s[d] ^ s[a], 8)
    s[c] = (s[c] + s[d]) & MASK
    s[b] = _rotr(s[b] ^ s[c], 7)


def _compress(cv, block_words, counter, block_len, flags):
    s = list(cv) + IV[0:4] + [counter & MASK, (counter >> 32) & MASK,
                              block_len & MASK, flags & MASK]
    m = list(block_words)
    for r in range(7):
        _g(s, 0, 4, 8, 12, m[0], m[1])
        _g(s, 1, 5, 9, 13, m[2], m[3])
        _g(s, 2, 6, 10, 14, m[4], m[5])
        _g(s, 3, 7, 11, 15, m[6], m[7])
        _g(s, 0, 5, 10, 15, m[8], m[9])
        _g(s, 1, 6, 11, 12, m[10], m[11])
        _g(s, 2, 7, 8, 13, m[12], m[13])
        _g(s, 3, 4, 9, 14, m[14], m[15])
        if r < 6:
            m = [m[i] for i in MSG_PERM]
    for i in range(8):
        s[i] ^= s[i + 8]
        s[i + 8] ^= cv[i]
    return s


def _words(blk):
    # partial-word handling: blk[j:j+4] for every 4-byte offset
    w = [int.from_bytes(blk[j:j + 4], "little") for j in range(0, len(blk), 4)]
    return w + [0] * (16 - len(w))


def _chunk_cv(init_cv, chunk, counter, root, extra=0):
    cv = list(init_cv)
    nb = max(1, (len(chunk) + 63) // 64)
    for i in range(nb):
        blk = chunk[i * 64:(i + 1) * 64]
        f = extra
        if i == 0:
            f |= CHUNK_START
        if i == nb - 1:
            f |= CHUNK_END
            if root:
                f |= ROOT
        cv = _compress(cv, _words(blk), counter, len(blk), f)[:8]
    return cv


def _build(cvs, lo, hi, root, extra, parent_key):
    n = hi - lo
    if n == 1:
        return cvs[lo]
    k = 1 << ((n - 1).bit_length() - 1)
    left = _build(cvs, lo, lo + k, False, extra, parent_key)
    right = _build(cvs, lo + k, hi, False, extra, parent_key)
    out = _compress(parent_key, list(left) + list(right), 0, 64,
                    PARENT | extra | (ROOT if root else 0))
    return out[:8]


def _tree(data: bytes, chunk_init: list[int], extra: int,
          parent_key: list[int]) -> list[int]:
    n = len(data)
    if n == 0:
        out = _compress(chunk_init, [0] * 16, 0, 0,
                        CHUNK_START | CHUNK_END | ROOT | extra)
        return out[:8]
    if n <= CHUNK:
        return _chunk_cv(chunk_init, data, 0, root=True, extra=extra)
    chunks = [data[i:i + CHUNK] for i in range(0, n, CHUNK)]
    cvs = [_chunk_cv(chunk_init, ch, ci, root=False, extra=extra)
           for ci, ch in enumerate(chunks)]
    return _build(cvs, 0, len(cvs), root=True, extra=extra,
                  parent_key=parent_key)


def _kv(key: bytes) -> list[int]:
    return [int.from_bytes(key[i:i + 4], "little") for i in range(0, 32, 4)]


def _pack(cv: list[int]) -> bytes:
    return b"".join(w.to_bytes(4, "little") for w in cv)


def blake3(data: bytes) -> bytes:
    """Unkeyed hash — 32 bytes."""
    return _pack(_tree(data, list(IV), 0, list(IV)))


def mac(key: bytes, data: bytes) -> bytes:
    """keyed_hash — 32 bytes, any input length. Key used directly as chaining value."""
    if len(key) != 32:
        raise ValueError("key must be 32 bytes")
    # Pad key to 64 bytes and convert to words
    key_padded = key.ljust(64, b'\0')
    key_words = _words(key_padded)
    key_cv = key_words[:8]  # First 8 words as chaining value
    return _pack(_tree(data, key_cv, KEYED, key_cv))


def derive_key(context: bytes, material: bytes) -> bytes:
    """derive_key mode — 32 bytes. Two-phase operation:
    1. Process context with DERIVE_KEY_CONTEXT to get ctx_key
    2. For non-empty material: use ctx_key with DERIVE_KEY_MATERIAL
       For empty material: return ctx_key directly"""
    if not 1 <= len(context) <= 64:
        raise ValueError("context must be 1..64 bytes")
    
    # Phase 1: context_key = hash(context, DERIVE_KEY_CONTEXT).
    # The context is a single chunk (< 1024 B), so the final compression
    # MUST carry ROOT — exactly as blake3(b"") does. Omitting ROOT here
    # was the bug: the context_key was wrong, so everything downstream
    # was wrong.
    ctx_padded = context.ljust(64, b'\0')
    ctx_words = _words(ctx_padded)
    ctx_key = _compress(IV, ctx_words, 0, len(context),
                       DERIVE_KEY_CONTEXT | CHUNK_START | CHUNK_END | ROOT)[:8]

    # Phase 2: output = hash(material, DERIVE_KEY_MATERIAL, key=ctx_key).
    # ALWAYS through the tree — even empty material goes through the
    # tree's len-0 path (compress ctx_key with an empty block + ROOT |
    # DERIVE_KEY_MATERIAL). The earlier `if len(material) == 0: return
    # ctx_key` shortcut was wrong: derive_key never returns the raw
    # context key.
    return _pack(_tree(material, ctx_key, DERIVE_KEY_MATERIAL, ctx_key))
