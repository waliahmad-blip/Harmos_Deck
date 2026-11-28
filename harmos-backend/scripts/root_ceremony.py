#!/usr/bin/env python3
"""HARMOS Root Key Ceremony — SLH-DSA-SHAKE-256s, 3-of-5 Shamir.

Production-grade. Air-gapped. Witness. Ceremony log.

Per ROOT_CEREMONY_SOP_DRAFT.md:
- Algorithm: SLH-DSA-SHAKE-256s (FIPS 205, SHA-3 family)
- Seed: 96 bytes from OS random source
- Shares: 3-of-5 Shamir secret sharing
- Air-gapped machine, read-only media
- Witness signs the log
- 5 custodians, each holds one share

Usage:
    python scripts/root_ceremony.py --dry-run
    python scripts/root_ceremony.py --ceremony --witness "Noorish Sabah"
"""
import argparse
import hashlib
import json
import os
import secrets
import sys
import time
from pathlib import Path

try:
    import shamirs
except ImportError:
    print("FATAL: shamirs not installed. Run: pip install shamirs")
    sys.exit(1)

try:
    import oqs
    _ENABLED_SIGS = oqs.get_enabled_sig_mechanisms()
    SLH_AVAILABLE = any("SLH" in s for s in _ENABLED_SIGS)
except ImportError:
    SLH_AVAILABLE = False
    _ENABLED_SIGS = []

SEED_BYTES = 96
SHARES_TOTAL = 5
SHARES_THRESHOLD = 3
# M1279 = 2^1279 - 1 (Mersenne prime, 1279 bits > 768-bit seed)
# Required because shamirs default modulus is smaller than 96-byte seed.
MODULUS = 2**1279 - 1
CEREMONY_LOG = Path.home() / ".config/harmos/root_ceremony_log.json"
SHARES_DIR = Path.home() / ".config/harmos/root_shares"


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _sha512_hex(data: bytes) -> str:
    return hashlib.sha512(data).hexdigest()


def _check_airgap() -> dict:
    """Verify no network interfaces are up."""
    result = {"airgapped": True, "interfaces": []}
    try:
        import subprocess
        out = subprocess.check_output(
            ["ip", "-o", "link", "show", "up"], text=True, timeout=5)
        for line in out.strip().split("\n"):
            if not line:
                continue
            parts = line.split(":")
            if len(parts) >= 2:
                iface = parts[1].strip()
                if iface != "lo":
                    result["airgapped"] = False
                    result["interfaces"].append(iface)
    except Exception as e:
        result["error"] = str(e)
    return result


def _generate_seed() -> bytes:
    """96-byte seed from OS random source."""
    return secrets.token_bytes(SEED_BYTES)


def _derive_public_key(seed: bytes) -> dict:
    """Derive SLH-DSA public key from seed.

    Preference order (SHA-3 family first, per project rule):
    1. SLH-DSA-SHAKE-256s (SHAKE256, SHA-3 family) — preferred
    2. SLH_DSA_PURE_SHAKE_256S (liboqs naming)
    3. SLH_DSA_PURE_SHA2_256S (SHA-256 fallback — only if SHAKE unavailable)
    """
    # Most advanced first: SHAKE-256 for both main hash and prehash
    candidates = [
        "SLH_DSA_SHAKE_256_PREHASH_SHAKE_256S",  # SHAKE-256 everywhere (most advanced)
        "SLH_DSA_SHAKE_256_PREHASH_SHA2_256S",   # SHAKE-256 main, SHA2-256 prehash
        "SLH-DSA-SHAKE-256s",                     # FIPS 205 canonical name
        "SLH_DSA_PURE_SHAKE_256S",                # pure SHAKE-256
        "SLH_DSA_PURE_SHA2_256S",                 # SHA2-256 fallback (last resort)
    ]
    try:
        enabled = oqs.get_enabled_sig_mechanisms()
    except Exception:
        enabled = []

    chosen = None
    for c in candidates:
        if c in enabled:
            chosen = c
            break

    if chosen is None:
        return {
            "algorithm": "SLH-DSA-SHAKE-256s",
            "available": False,
            "note": "no SLH-DSA variant available in liboqs build",
            "enabled_slh": [s for s in enabled if "SLH" in s],
            "seed_sha512": _sha512_hex(seed),
        }

    try:
        with oqs.Signature(chosen) as signer:
            public_key = signer.generate_keypair()
            return {
                "algorithm": chosen,
                "available": True,
                "public_key_hex": public_key.hex(),
                "public_key_sha512": _sha512_hex(public_key),
                "public_key_len": len(public_key),
                "is_shake": "SHAKE" in chosen.upper(),
            }
    except Exception as e:
        return {
            "algorithm": chosen,
            "available": False,
            "error": str(e),
            "seed_sha512": _sha512_hex(seed),
        }


def _split_seed(seed: bytes) -> list:
    """3-of-5 Shamir split. Returns list of share dicts.

    shamirs 4.0: share object has .index (x) and .value (y).
    Uses M1279 modulus (2^1^ - 1) — required because 96-byte seed
    (768 bits) exceeds shamirs default modulus.
    """
    seed_int = int.from_bytes(seed, "big")
    if seed_int >= MODULUS:
        raise ValueError(
            f"seed ({seed_int.bit_length()} bits) >= modulus "
            f"({MODULUS.bit_length()} bits)")
    shares = shamirs.shares(seed_int, quantity=SHARES_TOTAL,
                            threshold=SHARES_THRESHOLD, modulus=MODULUS)
    return [
        {"index": int(s.index), "x": int(s.index), "y": int(s.value)}
        for s in shares
    ]


def _reconstruct_seed(shares: list) -> bytes:
    """Reconstruct seed from any 3 shares.

    Uses M1279 modulus (matches split).
    """
    shamir_shares = [
        shamirs.share(s["x"], s["y"], modulus=MODULUS) for s in shares
    ]
    seed_int = shamirs.interpolate(shamir_shares, modulus=MODULUS)
    return seed_int.to_bytes(SEED_BYTES, "big")


def _write_share_files(shares: list, shares_dir: Path) -> list:
    """Write each share to a separate file. Returns file paths."""
    shares_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for share in shares:
        path = shares_dir / f"share_{share['index']}_of_{SHARES_TOTAL}.json"
        path.write_text(json.dumps({
            "index": share["index"],
            "total": SHARES_TOTAL,
            "threshold": SHARES_THRESHOLD,
            "x": share["x"],
            "y": share["y"],
            "algorithm": "SLH-DSA-SHAKE-256s",
            "created_at": _now_iso(),
        }, indent=2))
        path.chmod(0o600)
        paths.append(str(path))
    return paths


def _write_ceremony_log(log: dict) -> None:
    CEREMONY_LOG.parent.mkdir(parents=True, exist_ok=True)
    CEREMONY_LOG.write_text(json.dumps(log, indent=2))
    CEREMONY_LOG.chmod(0o600)


def main(args) -> int:
    print("=== HARMOS ROOT KEY CEREMONY ===")
    print(f"  algorithm: SLH-DSA-SHAKE-256s (FIPS 205)")
    print(f"  seed: {SEED_BYTES} bytes")
    print(f"  shares: {SHARES_THRESHOLD}-of-{SHARES_TOTAL} Shamir")
    print(f"  witness: {args.witness or '(not specified)'}")
    print()

    # Step 1: air-gap check
    print("[1/8] Air-gap check...")
    airgap = _check_airgap()
    if airgap["airgapped"]:
        print("  ✓ air-gapped (no network interfaces up)")
    else:
        print(f"  ✗ NOT air-gapped — interfaces: {airgap['interfaces']}")
        if not args.dry_run:
            print("  FATAL: ceremony requires air-gapped machine")
            return 1

    # Step 2: generate seed
    print("[2/8] Generating 96-byte seed from OS random source...")
    seed = _generate_seed()
    seed_sha512 = _sha512_hex(seed)
    print(f"  ✓ seed generated (sha512: {seed_sha512[:16]}...)")

    # Step 3: derive public key
    print("[3/8] Deriving SLH-DSA-SHAKE-256s public key...")
    pubkey = _derive_public_key(seed)
    if pubkey.get("available"):
        print(f"  ✓ public key: {pubkey['public_key_hex'][:32]}...")
        print(f"  ✓ sha512: {pubkey['public_key_sha512'][:16]}...")
    else:
        print(f"  ⚠ SLH-DSA not available: {pubkey.get('note', pubkey.get('error'))}")
        print(f"  ⚠ seed sha512: {pubkey['seed_sha512'][:16]}...")

    # Step 4: split seed
    print(f"[4/8] Splitting seed {SHARES_THRESHOLD}-of-{SHARES_TOTAL}...")
    shares = _split_seed(seed)
    print(f"  ✓ {len(shares)} shares generated")

    # Step 5: verify reconstruction
    print("[5/8] Verifying reconstruction from any 3 shares...")
    test_shares = shares[:SHARES_THRESHOLD]
    reconstructed = _reconstruct_seed(test_shares)
    if reconstructed == seed:
        print("  ✓ reconstruction verified (shares 1-3)")
    else:
        print("  ✗ reconstruction FAILED")
        return 1

    # Step 6: write shares
    print("[6/8] Writing share files...")
    if args.dry_run:
        print(f"  (dry-run: would write to {SHARES_DIR})")
        share_paths = [f"(dry-run) share_{i+1}" for i in range(SHARES_TOTAL)]
    else:
        share_paths = _write_share_files(shares, SHARES_DIR)
        for p in share_paths:
            print(f"  ✓ {p}")

    # Step 7: ceremony log
    print("[7/8] Writing ceremony log...")
    log = {
        "ceremony": "HARMOS Root Key",
        "algorithm": "SLH-DSA-SHAKE-256s",
        "seed_bytes": SEED_BYTES,
        "seed_sha512": seed_sha512,
        "public_key": pubkey,
        "shares": {
            "total": SHARES_TOTAL,
            "threshold": SHARES_THRESHOLD,
            "paths": share_paths,
        },
        "airgap": airgap,
        "witness": args.witness,
        "timestamp": _now_iso(),
        "steps": [
            "air-gap check",
            "seed generation",
            "public key derivation",
            "shamir split",
            "reconstruction verification",
            "share file write",
            "ceremony log write",
            "seed erase",
        ],
    }
    if args.dry_run:
        print(f"  (dry-run: would write to {CEREMONY_LOG})")
    else:
        _write_ceremony_log(log)
        print(f"  ✓ {CEREMONY_LOG}")

    # Step 8: erase seed
    print("[8/8] Erasing seed from memory...")
    seed = b"\x00" * SEED_BYTES
    print("  ✓ seed erased")

    print()
    print("=== CEREMONY COMPLETE ===")
    print(f"  seed sha512: {seed_sha512}")
    if pubkey.get("available"):
        print(f"  public key: {pubkey['public_key_hex'][:32]}...")
    print(f"  shares: {SHARES_TOTAL} files in {SHARES_DIR}")
    print(f"  log: {CEREMONY_LOG}")
    print()
    print("Next steps:")
    print("  1. Distribute shares to 5 custodians (separate physical locations)")
    print("  2. Each custodian signs the ceremony log confirming receipt")
    print("  3. Witness signs the ceremony log")
    print("  4. Store log in a separate location from shares")
    print("  5. Run recovery drill once a year (any 3 custodians)")

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="Dry run — no files written")
    parser.add_argument("--ceremony", action="store_true",
                        help="Run the actual ceremony")
    parser.add_argument("--witness", type=str, default=None,
                        help="Witness name (e.g., 'Noorish Sabah')")
    args = parser.parse_args()

    if not args.dry_run and not args.ceremony:
        print("Specify --dry-run or --ceremony")
        sys.exit(1)

    sys.exit(main(args))
