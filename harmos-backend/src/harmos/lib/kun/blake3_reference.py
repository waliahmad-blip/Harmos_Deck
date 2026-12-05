"""Pure-Python BLAKE3 — inner-hash candidate 1/2 (K1 step 2.0).

Governing spec: docs/STACK-STRENGTH.md §6.2/§6.4 — A7 decides Blake3 vs
Poseidon2; neither is pre-chosen. Status: CANDIDATE until A7 + Rust diff.

COMPRESS STATE = 16 WORDS (the v2 staging bug — recorded so it never
repeats): state[0..8]=cv, state[8..12]=IV[0:4], state[12..16]=
[counter_lo, counter_hi, block_len, flags]. IV[4:8] is NOT in the state.
Output fold: out[i] = s[i]^s[i+8]; chain CV = out[:8] with
out[8+i]^=cv[i]. Tree: chunk=1024B; parents combine at the largest power
of two strictly below n; ROOT rides exactly one compression.
"""
MASK = 0xFFFFFFFF
IV = [0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
      0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19]
MSG_PERM = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
CHUNK_START, CHUNK_END, PARENT, ROOT, KEYED = 1, 2, 4, 8, 16
CHUNK = 1024

def _rotr(x, n): return ((x >> n) | (x << (32 - n))) & MASK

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
        _g(s, 0, 4, 8, 12, m[0], m[1]);   _g(s, 1, 5, 9, 13, m[2], m[3])
        _g(s, 2, 6, 10, 14, m[4], m[5]);  _g(s, 3, 7, 11, 15, m[6], m[7])
        _g(s, 0, 5, 10, 15, m[8], m[9]);  _g(s, 1, 6, 11, 12, m[10], m[11])
        _g(s, 2, 7, 8, 13, m[12], m[13]); _g(s, 3, 4, 9, 14, m[14], m[15])
        if r < 6:
            m = [m[i] for i in MSG_PERM]
    for i in range(8):
        s[i] ^= s[i + 8]
        s[i + 8] ^= cv[i]
    return s

def _words(blk):
    w = [int.from_bytes(blk[j:j + 4], "little") for j in range(0, len(blk), 4)]
    return w + [0] * (16 - len(w))

def _chunk_cv(init_cv, chunk, counter, root):
    cv = list(init_cv)
    nb = max(1, (len(chunk) + 63) // 64)
    for i in range(nb):
        blk = chunk[i * 64:(i + 1) * 64]
        f = (CHUNK_START if i == 0 else 0) | (CHUNK_END if i == nb - 1 else 0)
        if i == nb - 1 and root:
            f |= ROOT
        cv = _compress(cv, _words(blk), counter, len(blk), f)[:8]
    return cv

def _build(cvs, lo, hi, root):
    n = hi - lo
    if n == 1:
        return cvs[lo]
    k = 1 << ((n - 1).bit_length() - 1)
    l = _build(cvs, lo, lo + k, False)
    r = _build(cvs, lo + k, hi, False)
    return _compress(IV, list(l) + list(r), 0, 64, PARENT | (ROOT if root else 0))[:8]

def blake3(data: bytes) -> bytes:
    n = len(data)
    if n == 0:
        cv = _compress(IV, [0]*16, 0, 0, CHUNK_START | CHUNK_END | ROOT)[:8]
    elif n <= CHUNK:
        cv = _chunk_cv(IV, data, 0, root=True)
    else:
        chunks_b = [data[i:i+CHUNK] for i in range(0, n, CHUNK)]
        cvs = [_chunk_cv(IV, ch, ci, root=False)
               for ci, ch in enumerate(chunks_b)]
        cv = _build(cvs, 0, len(cvs), root=True)
    return b"".join(w.to_bytes(4, "little") for w in cv)

def mac(key: bytes, data: bytes) -> bytes:
    """Keyed BLAKE3 (KEYED_HASH mode) — single-chunk scope (<= 1024 B).

    Spec placement of the flag: KEYED_HASH (0x10) rides EVERY compression's
    flags word — chunk blocks and parents alike — because the flags word
    mixes into state[15]; omitting it anywhere changes the whole state mix.
    (v5 bug recorded: delegating to _chunk_cv dropped the flag on every
    block, so all 60 keyed cases diverged while unkeyed stayed perfect.)
    """
    assert len(key) == 32
    kw = [int.from_bytes(key[i:i+4], "little") for i in range(0, 32, 4)]
    nb = max(1, (len(data) + 63) // 64)
    cv = list(kw)
    for i in range(nb):
        blk = data[i * 64:(i + 1) * 64]
        f = KEYED
        if i == 0:
            f |= CHUNK_START
        if i == nb - 1:
            f |= CHUNK_END | ROOT
        cv = _compress(cv, _words(blk), 0, len(blk), f)[:8]
    return b"".join(w.to_bytes(4, "little") for w in cv)


def _chunk_cv_keyed_impl(init_cv, chunk, counter, root):
    return _chunk_cv(init_cv, chunk, counter, root)
