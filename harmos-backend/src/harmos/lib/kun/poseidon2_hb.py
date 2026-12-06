"""Poseidon2 over KoalaBear — inner-hash candidate 2/2 (K1 step 2.0).

GOVERNING SPEC: docs/STACK-STRENGTH.md §6.2/§6.4. Status: CANDIDATE —
ADOPTED only after (a) Rust differential, (b) A7 measurement, (c) the
security write-up fixing round counts.

STRUCTURE (Poseidon2, Grassi–Khovratovich–Roy):
  - linear-first: external cheap rounds, then partial rounds, then external
  - S-box x^7 — gcd(7, p-1) = 1 verified on this exact prime
    (p = 2^31 - 2^24 + 1; 2-adicity 24; session facts block 2026-12-04)
  - external layer: circulant C with first row [2,1,...,1]:
        out[i] = 2*x[i] + SUM_{j!=i} x[j]  (= total + x[i])
  - internal layer: diagonal-plus-total: out[i] = d[i]*x[i] + (total - x[i]),
        d = [2,3,5,7,11,13,17,19]  (distinct; pairwise != 1 as required)

PROVENANCE HONESTY: the round constants below are NOT copied from the
Poseidon2 paper's goldilocks instance (different field). They are derived
deterministically for THIS prime via certified blake3:

    rc[r][i] = int.from_bytes(
        blake3(b"HARMOS-P2HB-" + VARIANT + r_u32be + i_u32be).digest()[:4],
        "little") % p

Derivation is byte-exact, reproducible in Rust, and costs no trusted setup.
VARIANT pins width + round counts; changing either forks the tag.
"""
from harmos.lib.kun.blake3_reference import blake3  # staged sibling; repo-copy imports the package twin

P = 2_130_706_433
T = 8
RF_EXT = 8                 # 4 initial + 4 terminal full rounds
RP_INT = 22                # partial rounds — CANDIDATE count, A7 fixes it
SBOX_EXP = 7
DIAG = (2, 3, 5, 7, 11, 13, 17, 19)
VARIANT = f"t{T}-rf{RF_EXT}-rp{RP_INT}-x{SBOX_EXP}".encode()
DOMAIN_LO = 0x4B3A1        # fixed domain lanes (capacity); wire spec —
DOMAIN_HI = 0x5C2B9        # Rust mirror embeds the same pair

def _rc(r: int, i: int) -> int:
    raw = blake3(b"HARMOS-P2HB-" + VARIANT +
                 r.to_bytes(4, "big") + i.to_bytes(4, "big"))
    return int.from_bytes(raw[:4], "little") % P

# Cache the full constant table once at import (deterministic).
RC_FULL = [[_rc(r, i) for i in range(T)] for r in range(RF_EXT // 2)]
RC_TERM = [[_rc(RF_EXT // 2 + RP_INT + r, i) for i in range(T)]
           for r in range(RF_EXT // 2)]
RC_PART = [[_rc(RF_EXT // 2 + r, i) for i in range(T)] for r in range(RP_INT)]

def _sbox(a: int) -> int:
    return pow(a, SBOX_EXP, P)

def _ext(v: list[int]) -> list[int]:
    s = sum(v) % P
    return [(s + x) % P for x in v]

def _int_layer(v: list[int]) -> list[int]:
    s = sum(v) % P
    return [(DIAG[i] * v[i] + s - v[i]) % P for i in range(T)]

def permute(state: list[int]) -> list[int]:
    assert len(state) == T and all(0 <= x < P for x in state)
    v = [x % P for x in state]
    for r in range(RF_EXT // 2):                       # initial full rounds
        v = [_sbox((v[i] + RC_FULL[r][i]) % P) for i in range(T)]
        v = _ext(v)
    for r in range(RP_INT):                            # partial rounds
        lane = r % T
        v[lane] = _sbox((v[lane] + RC_PART[r][lane]) % P)
        v = _int_layer(v)
    for r in range(RF_EXT // 2):                       # terminal full rounds
        v = [_sbox((v[i] + RC_TERM[r][i]) % P) for i in range(T)]
        v = _ext(v)
    return v
def hash_pair(a: int, b: int) -> int:
    """The circuit-facing interface A7 measures: absorb 2 field elements.
    Capacity lanes carry the domain tag fixed at construction."""
    return permute([a, b, 0, 0, DOMAIN_LO, DOMAIN_HI, 0, T])[0]

def hash_elems(elems: list[int]) -> int:
    """Duplex sponge over the width-8 permutation.

    Wire spec: 2 domain lanes (DOMAIN_LO, DOMAIN_HI, fixed) + 6 rate lanes.
        state := [DOMAIN_LO, DOMAIN_HI, 0, 0, 0, 0, 0, 0]
        stream := elems mod p, then 0x1 end-pad, then zeros to a multiple of 6
        per block: state := state[:2] + block; state := permute(state)
    Digest = state[0].

    Width arithmetic (the two prior staging bugs, recorded):
        v1: state[RATE:] = block grew the list (slice-assign extends)
        v2: state[:5] + block(5) = 10 lanes into a width-8 permutation
        v3: 2 + RATE where RATE = T - 2 = 6 -> 8 lanes, invariant asserted
    """
    if not elems:
        raise ValueError("hash_elems needs >= 1 element")
    RATE = T - 2                                   # 6; 2 + 6 == T asserted below
    state = [DOMAIN_LO, DOMAIN_HI, 0, 0, 0, 0, 0, 0]
    assert 2 + RATE == T, "sponge width arithmetic broken"
    stream = [e % P for e in elems] + [1]          # 0x1 end-marker pad
    while len(stream) % RATE != 0:
        stream.append(0)
    for i in range(0, len(stream), RATE):
        block = stream[i:i + RATE]
        assert len(block) == RATE
        state = state[:2] + block
        state = permute(state)                     # permute re-asserts width 8
    return state[0]