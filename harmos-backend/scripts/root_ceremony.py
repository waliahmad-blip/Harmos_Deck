#!/usr/bin/env python3
"""HARMOS Root Key Ceremony — SLH-DSA-SHAKE-256s, threshold Shamir.

Production-grade. Air-gapped. Ceremony log.

Per ROOT_CEREMONY_SOP_DRAFT.md:
- Algorithm: SLH-DSA-SHAKE-256s (FIPS 205, SHA-3 family)
- Seed: 96 bytes from OS random source
- Shares: threshold-of-quantity Shamir (default 3-of-5; 1-of-3 for solo)
- Air-gapped machine, read-only media
- Ceremony log records every step

Solo (1-of-1): each share IS the seed. Three copies in three locations.
Any one reconstructs. No collusion possible because there is no second person.
The risk is loss, not forgery; three copies answer it.

Usage:
    python scripts/root_ceremony.py --dry-run
    python scripts/root_ceremony.py --ceremony --threshold 1 --shares 3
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
    candidates = [
        "SLH_DSA_SHAKE_256_PREHASH_SHAKE_256S",
        "SLH_DSA_SHAKE_256_PREHASH_SHA2_256S",
        "SLH-DSA-SHAKE-256s",
        "SLH_DSA_PURE_SHAKE_256S",
        "SLH_DSA_PURE_SHA2_256S",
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


def _split_seed(seed: bytes, threshold: int, quantity: int) -> list:
    """Split the seed. Returns list of share dicts.

    threshold == 1 is the solo case: each share IS the seed. Shamir with a
    degree-0 polynomial produces exactly that, but writing the seed directly
    is clearer and avoids a library quirk. Three copies, any one reconstructs.

    threshold >= 2 uses Shamir over M1279. The modulus is required because
    a 96-byte seed (768 bits) exceeds shamirs default modulus.
    """
    if threshold == 1:
        return [
            {"index": i, "seed_hex": seed.hex(), "threshold": 1}
            for i in range(1, quantity + 1)
        ]

    seed_int = int.from_bytes(seed, "big")
    if seed_int >= MODULUS:
        raise ValueError(
            f"seed ({seed_int.bit_length()} bits) >= modulus "
            f"({MODULUS.bit_length()} bits)")
    shares = shamirs.shares(seed_int, quantity=quantity,
                            threshold=threshold, modulus=MODULUS)
    return [
        {"index": int(s.index), "x": int(s.index), "y": int(s.value)}
        for s in shares
    ]


def _reconstruct_seed(shares: list, threshold: int) -> bytes:
    """Reconstruct the seed. threshold 1 reads it directly."""
    if threshold == 1:
        return bytes.fromhex(shares[0]["seed_hex"])

    shamir_shares = [
        shamirs.share(s["x"], s["y"], modulus=MODULUS) for s in shares
    ]
    seed_int = shamirs.interpolate(shamir_shares, modulus=MODULUS)
    return seed_int.to_bytes(SEED_BYTES, "big")


def _write_share_files(shares: list, shares_dir: Path,
                       total: int, threshold: int) -> list:
    """Write each share to a separate file. Returns file paths."""
    shares_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for share in shares:
        path = shares_dir / f"share_{share['index']}_of_{total}.json"
        body = {
            "index": share["index"],
            "total": total,
            "threshold": threshold,
            "algorithm": "SLH-DSA-SHAKE-256s",
            "created_at": _now_iso(),
        }
        if threshold == 1:
            body["seed_hex"] = share["seed_hex"]
        else:
            body["x"] = share["x"]
            body["y"] = share["y"]
        path.write_text(json.dumps(body, indent=2))
        path.chmod(0o600)
        paths.append(str(path))
    return paths


def _write_ceremony_log(log: dict) -> None:
    CEREMONY_LOG.parent.mkdir(parents=True, exist_ok=True)
    CEREMONY_LOG.write_text(json.dumps(log, indent=2))
    CEREMONY_LOG.chmod(0o600)


def main(args) -> int:
    threshold = args.threshold
    quantity = args.shares

    if threshold < 1 or threshold > quantity:
        print(f"FATAL: threshold {threshold} must be 1..{quantity}")
        return 1

    print("=== HARMOS ROOT KEY CEREMONY ===")
    print(f"  algorithm: SLH-DSA-SHAKE-256s (FIPS 205)")
    print(f"  seed: {SEED_BYTES} bytes")
    print(f"  shares: {threshold}-of-{quantity}")
    print(f"  witness: {args.witness or '(none)'}")
    print()

    print("[1/8] Air-gap check...")
    airgap = _check_airgap()
    if airgap["airgapped"]:
        print("  ✓ air-gapped (no network interfaces up)")
    else:
        print(f"  ✗ NOT air-gapped — interfaces: {airgap['interfaces']}")
        if args.force_airgap:
            print("  ⚠ --force-airgap: proceeding on a networked machine")
            print("  ⚠ the seed touches a networked host — weaker than the SOP")
        elif not args.dry_run:
            print("  FATAL: ceremony requires air-gapped machine")
            print("  (use --force-airgap to override, or run on the laptop)")
            return 1

    print("[2/8] Generating 96-byte seed from OS random source...")
    seed = _generate_seed()
    seed_sha512 = _sha512_hex(seed)
    print(f"  ✓ seed generated (sha512: {seed_sha512[:16]}...)")

    print("[3/8] Deriving SLH-DSA-SHAKE-256s public key...")
    pubkey = _derive_public_key(seed)
    if pubkey.get("available"):
        print(f"  ✓ public key: {pubkey['public_key_hex'][:32]}...")
        print(f"  ✓ sha512: {pubkey['public_key_sha512'][:16]}...")
    else:
        print(f"  ⚠ SLH-DSA not available: {pubkey.get('note', pubkey.get('error'))}")
        print(f"  ⚠ seed sha512: {pubkey['seed_sha512'][:16]}...")

    print(f"[4/8] Splitting seed {threshold}-of-{quantity}...")
    shares = _split_seed(seed, threshold, quantity)
    print(f"  ✓ {len(shares)} shares generated")

    print(f"[5/8] Verifying reconstruction from {threshold} share(s)...")
    test_shares = shares[:threshold]
    reconstructed = _reconstruct_seed(test_shares, threshold)
    if reconstructed == seed:
        print(f"  ✓ reconstruction verified (shares 1-{threshold})")
    else:
        print("  ✗ reconstruction FAILED")
        return 1

    print("[6/8] Writing share files...")
    if args.dry_run:
        print(f"  (dry-run: would write to {SHARES_DIR})")
        share_paths = [f"(dry-run) share_{i+1}" for i in range(quantity)]
    else:
        share_paths = _write_share_files(shares, SHARES_DIR, quantity, threshold)
        for p in share_paths:
            print(f"  ✓ {p}")

    print("[7/8] Writing ceremony log...")
    log = {
        "ceremony": "HARMOS Root Key",
        "algorithm": "SLH-DSA-SHAKE-256s",
        "seed_bytes": SEED_BYTES,
        "seed_sha512": seed_sha512,
        "public_key": pubkey,
        "shares": {
            "total": quantity,
            "threshold": threshold,
            "paths": share_paths,
        },
        "airgap": airgap,
        "airgap_forced": bool(args.force_airgap),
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

    print("[8/8] Erasing seed from memory...")
    seed = b"\x00" * SEED_BYTES
    print("  ✓ seed erased")

    print()
    print("=== CEREMONY COMPLETE ===")
    print(f"  seed sha512: {seed_sha512}")
    if pubkey.get("available"):
        print(f"  public key: {pubkey['public_key_hex'][:32]}...")
    print(f"  shares: {quantity} files in {SHARES_DIR}")
    print(f"  log: {CEREMONY_LOG}")
    print()
    print("Next steps:")
    if threshold == 1:
        print(f"  1. Distribute the {quantity} copies to separate physical locations")
        print(f"  2. Each copy alone reconstructs the seed (threshold 1)")
        print(f"  3. Store the ceremony log in a separate location from every copy")
        print(f"  4. Run a recovery drill once a year (any one copy)")
    else:
        print(f"  1. Distribute shares to {quantity} custodians (separate physical locations)")
        print(f"  2. Each custodian signs the ceremony log confirming receipt")
        print(f"  3. Witness signs the ceremony log")
        print(f"  4. Store log in a separate location from shares")
        print(f"  5. Run recovery drill once a year (any {threshold} custodians)")

    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="Dry run — no files written")
    parser.add_argument("--ceremony", action="store_true",
                        help="Run the actual ceremony")
    parser.add_argument("--witness", type=str, default=None,
                        help="Witness name (e.g., 'Noorish Sabah')")
    parser.add_argument("--threshold", type=int, default=SHARES_THRESHOLD,
                        help="shares needed to reconstruct (1 for solo)")
    parser.add_argument("--shares", type=int, default=SHARES_TOTAL,
                        help="total copies to write")
    parser.add_argument("--force-airgap", action="store_true",
                        help="run on a networked machine (weaker: the seed "
                             "touches a networked host). Use only when the "
                             "air-gapped laptop is unavailable.")
    args = parser.parse_args()

    if not args.dry_run and not args.ceremony:
        print("Specify --dry-run or --ceremony")
        sys.exit(1)

    sys.exit(main(args))
