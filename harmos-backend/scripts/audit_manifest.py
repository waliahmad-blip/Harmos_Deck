#!/usr/bin/env python3
"""Audit manifest generator (B6).

Walks every in-scope path from docs/AUDIT-SCOPE.md §2, hashes each file
with SHA-256, and emits a deterministic JSON manifest. The manifest is the
audit boundary: a file not in it is not audited; a file in it that changes
after the audit commit invalidates the audit for that file.

Usage:
    python scripts/audit_manifest.py                     # write audit_manifest.json
    python scripts/audit_manifest.py --output PATH       # custom output
    python scripts/audit_manifest.py --check PATH        # verify against existing
    python scripts/audit_manifest.py --json              # stdout only
    python scripts/audit_manifest.py --sections          # list sections + counts
    python scripts/audit_manifest.py --strict            # fail if any optional section is absent

Exit codes:
    0  success
    1  a required path is missing
    2  --check found drift
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent

EXCLUDED_DIRS = frozenset({
    ".git", ".venv", "__pycache__", "node_modules", ".pytest_cache",
    ".hypothesis", "mutants", ".mypy_cache", ".ruff_cache", "dist", "build",
})
EXCLUDED_SUFFIXES = frozenset({".pyc", ".pyo", ".so", ".pyd"})

# Every section from docs/AUDIT-SCOPE.md §2. The tuple is (root, patterns).
# root is "backend" (relative to harmos-backend/), "repo" (relative to the
# git root), or "external" (absolute paths, host-specific).
IN_SCOPE: dict[str, tuple[str, tuple[str, ...]]] = {
    # §2.1
    "seal_layer": ("backend", (
        "src/harmos/lib/seal/*.py",
        "src/harmos/lib/merkle.py",
        "src/harmos/lib/bazar_event_seal.py",
        "src/harmos/lib/revocation.py",
        "src/harmos/lib/revocation_store.py",
        "src/harmos/lib/key_class.py",
    )),
    # §2.2
    "rust_seal": ("repo", (
        "harmos-seal-rs/src/**/*.rs",
        "harmos-seal-rs/Cargo.toml",
        "harmos-seal-rs/Cargo.lock",
    )),
    "rust_seal_client": ("backend", (
        "src/harmos/lib/seal_microservice_client.py",
        "tests/test_cross_implementation.py",
    )),
    # §2.3
    "rust_bridge": ("backend", (
        "src/harmos/lib/rust_bridge.py",
        "tests/test_rust_bridge_differential.py",
    )),
    # §2.4
    "kun_circuit": ("backend", (
        "src/harmos/lib/kun/section*.py",
        "src/harmos/lib/kun/biorthogonality_r1cs.py",
        "src/harmos/lib/kun/r1cs_types.py",
        "tests/test_kun_fourteen.py",
        "tests/test_kun_r1cs_count_ratchet.py",
        "tests/test_kun_no_srs.py",
        "tests/test_kun_cross_field.py",
        "docs/DECISIONS/KUN-SOUNDNESS-LEDGER.md",
        "docs/DECISIONS/KUN-ADVISOR-REVIEW-3.md",
    )),
    "kun_circuit_rust": ("repo", (
        "harmos-kun-rs/src/**/*.rs",
        "harmos-kun-rs/Cargo.toml",
        "harmos-kun-rs/Cargo.lock",
    )),
    # §2.5
    "kun_prover": ("backend", (
        "src/harmos/lib/kun/sos_prover.py",
        "src/harmos/lib/kun/descent_driver.py",
        "src/harmos/lib/kun/kun_residual.py",
        "src/harmos/lib/kun/kun_problem.py",
        "src/harmos/lib/kun/kun_operator_adapter.py",
        "src/harmos/lib/kun/blinded_prover.py",
    )),
    # §2.6
    "kun_b3": ("backend", (
        "src/harmos/lib/kun/batched.py",
        "src/harmos/lib/kun/batched_r1cs.py",
        "src/harmos/lib/kun/recursion.py",
        "src/harmos/lib/kun/accumulate.py",
        "src/harmos/lib/kun/fri.py",
        "docs/DECISIONS/B3-*.md",
        "dev/kun/b3_baseline.json",
    )),
    # §2.7
    "revocation": ("backend", (
        "scripts/rotate_revocation.py",
        "src/harmos/lib/revocation_store.py",
        "src/harmos/api/v1/verify.py",
        "tests/test_revocation_rotation.py",
    )),
    # §2.8
    "migrations": ("backend", (
        "migrations/versions/*.py",
        "migrations/env.py",
        "src/harmos/lib/migration_guard.py",
    )),
    # §2.9
    "identity": ("backend", (
        "src/harmos/services/identity_sso_service.py",
        "src/harmos/services/identity_service.py",
        "src/harmos/api/v1/identity_sso.py",
        "src/harmos/models/identity.py",
        "src/harmos/models/identity_sso.py",
    )),
    # §2.10
    "bazar": ("backend", (
        "src/harmos/services/bazar_*.py",
        "src/harmos/models/bazar.py",
    )),
    # §2.11
    "custody": ("backend", (
        "src/harmos/services/custodian_service.py",
    )),
    # §2.12
    "agora": ("backend", (
        "src/harmos/services/agora_service.py",
    )),
    # §2.13
    "conclave": ("backend", (
        "src/harmos/services/conclave_service.py",
        "src/harmos/api/v1/conclave.py",
    )),
    # §2.14
    "synod": ("backend", (
        "src/harmos/services/synod_service.py",
    )),
    # §2.15
    "ask": ("backend", (
        "src/harmos/services/ask_pipeline.py",
    )),
    # §2.16
    "oracle": ("backend", (
        "src/harmos/services/oracle_news_service.py",
        "src/harmos/services/oracle_semantic.py",
        "src/harmos/services/oracle_service.py",
        "src/harmos/api/v1/oracle.py",
        "scripts/fetch_news.py",
    )),
    # §2.17
    "verdict": ("backend", (
        "src/harmos/services/verdict_service.py",
    )),
    # §2.18
    "herald": ("backend", (
        "src/harmos/services/herald_service.py",
    )),
    # §2.19
    "chronicle": ("backend", (
        "src/harmos/services/chronicle_service.py",
    )),
    # §2.20
    "proxy": ("backend", (
        "src/harmos/services/proxy_service.py",
    )),
    # §2.21
    "citadel": ("backend", (
        "src/harmos/services/citadel_service.py",
    )),
    # §2.22
    "conduit": ("backend", (
        "src/harmos/services/conduit_service.py",
        "src/harmos/models/conduit_membership.py",
    )),
    # §2.23
    "sentinel": ("backend", (
        "src/harmos/services/sentinel_service.py",
    )),
    # §2.24
    "stamp": ("backend", (
        "src/harmos/services/stamp_service.py",
    )),
    # §2.25
    "proof_trees": ("backend", (
        "src/harmos/services/trees_service.py",
        "src/harmos/services/proof_service.py",
        "src/harmos/models/anchors.py",
        "scripts/anchor_epoch.py",
    )),
    # §2.26
    "marketplace": ("backend", (
        "src/harmos/api/v1/marketplace.py",
        "src/harmos/schemas/marketplace.py",
        "docs/MARKETPLACE_CONTRACT.md",
    )),
    # §2.27
    "api_surface": ("backend", (
        "src/harmos/api/v1/*.py",
        "src/harmos/default_deny.py",
        "src/harmos/middleware/__init__.py",
        "tests/test_route_auth_ratchet.py",
    )),
    # §2.28
    "auth": ("backend", (
        "src/harmos/api/v1/auth.py",
        "src/harmos/deps.py",
    )),
    # §2.29
    "genesis": ("backend", (
        "src/harmos/services/genesis_seed.py",
    )),
    # §2.30
    "root_ceremony": ("backend", (
        "scripts/root_ceremony.py",
    )),
    # §2.31 — external, host-specific
    "deploy": ("external", (
        "~/.config/systemd/user/harmos-gateway.service",
        "~/.config/systemd/user/harmos-model-router.service",
        "~/.config/systemd/user/harmos-presenter.service",
        "~/.config/systemd/user/harmos-seal-service.service",
        "~/.config/systemd/user/harmos-news-fetch.service",
        "~/.config/systemd/user/harmos-news-fetch.timer",
        "~/.config/systemd/user/harmos-rotate-revocation.timer",
        "~/.config/systemd/user/harmos-sweep-engines.timer",
        "/etc/ld.so.conf.d/00-liboqs-016.conf",
    )),
    # §2.32
    "ci": ("repo", (
        ".github/workflows/*.yml",
    )),
    # §2.33
    "gates": ("backend", (
        "tests/test_acvp_nist.py",
        "dev/seal/mutation_gate.sh",
        "tests/test_seal_properties.py",
        "tests/differential/**/*.py",
        "tests/test_seal_table_partition.py",
        "tests/test_stage5_tombstone_ratchet.py",
        "tests/test_pq_boundary_ratchet.py",
        "tests/test_naming_doctrine.py",
    )),
    # §2.34
    "sdks": ("backend", (
        "sdk/python/**/*.py",
        "sdk/python/pyproject.toml",
        "sdk/js/**/*.ts",
        "sdk/js/package.json",
    )),
    # §2.35 — optional, cross-repo
    "frontend_contract": ("repo", (
        "harmos-frontend-v2/src/lib/api-contract.ts",
    )),
}

OPTIONAL_SECTIONS = frozenset({"deploy", "frontend_contract"})


def _is_excluded(path: pathlib.Path) -> bool:
    for part in path.parts:
        if part in EXCLUDED_DIRS:
            return True
        if part.endswith(".egg-info"):
            return True
    return path.suffix in EXCLUDED_SUFFIXES


def _resolve(root: str, pattern: str) -> list[pathlib.Path]:
    if root == "external":
        p = pathlib.Path(pattern).expanduser()
        return [p] if p.is_file() else []
    base = BACKEND_ROOT if root == "backend" else REPO_ROOT
    return sorted(
        p for p in base.glob(pattern)
        if p.is_file() and not _is_excluded(p)
    )


def _hash_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _relpath(path: pathlib.Path) -> str:
    for base in (BACKEND_ROOT, REPO_ROOT):
        try:
            return str(path.relative_to(base))
        except ValueError:
            continue
    return str(path)


def _commit_hash() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True, timeout=5)
        return out.stdout.strip()
    except Exception:
        return "unknown"


def _collect() -> tuple[dict[str, dict[str, str]], list[str], list[str]]:
    """Return (sections, missing_required, absent_optional)."""
    sections: dict[str, dict[str, str]] = {}
    missing: list[str] = []
    absent_optional: list[str] = []

    for name, (root, patterns) in IN_SCOPE.items():
        files: dict[str, str] = {}
        for pattern in patterns:
            matches = _resolve(root, pattern)
            if not matches:
                if name in OPTIONAL_SECTIONS:
                    continue
                missing.append(f"{name}: {pattern}")
                continue
            for p in matches:
                rel = _relpath(p)
                files[rel] = _hash_file(p)
        if files:
            sections[name] = dict(sorted(files.items()))
        elif name in OPTIONAL_SECTIONS:
            absent_optional.append(name)

    return sections, missing, absent_optional


def _build_manifest(sections: dict[str, dict[str, str]],
                    missing: list[str],
                    absent_optional: list[str]) -> dict[str, Any]:
    flat: dict[str, str] = {}
    for files in sections.values():
        flat.update(files)
    return {
        "manifest_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": _commit_hash(),
        "algorithm": "sha256",
        "sections": sections,
        "files": dict(sorted(flat.items())),
        "summary": {
            "total_files": len(flat),
            "total_sections": len(sections),
            "missing_required": missing,
            "absent_optional": absent_optional,
        },
    }


def _check(existing_path: pathlib.Path) -> int:
    existing = json.loads(existing_path.read_text())
    old_files: dict[str, str] = existing.get("files", {})
    sections, missing, absent_optional = _collect()
    new_files: dict[str, str] = {}
    for files in sections.values():
        new_files.update(files)

    added = sorted(set(new_files) - set(old_files))
    removed = sorted(set(old_files) - set(new_files))
    changed = sorted(
        p for p in set(new_files) & set(old_files)
        if new_files[p] != old_files[p]
    )
    unchanged = len(set(new_files) & set(old_files)) - len(changed)

    drift = bool(added or removed or changed or missing)
    print(f"manifest: {existing_path}")
    print(f"commit:   {existing.get('commit', 'unknown')}")
    print(f"status:   {'DRIFT' if drift else 'MATCH'}")
    print(f"  added:     {len(added)}")
    print(f"  removed:   {len(removed)}")
    print(f"  changed:   {len(changed)}")
    print(f"  unchanged: {unchanged}")
    if missing:
        print(f"  missing required: {len(missing)}")
        for m in missing:
            print(f"    {m}")
    for label, items in (("added", added), ("removed", removed), ("changed", changed)):
        if items:
            print(f"  --- {label} ---")
            for p in items:
                print(f"    {p}")
    return 2 if drift else 0


def _print_sections() -> int:
    sections, missing, absent_optional = _collect()
    print(f"{'section':24s} {'files':>6s}")
    print("-" * 32)
    for name in sorted(sections):
        print(f"{name:24s} {len(sections[name]):>6d}")
    if absent_optional:
        print(f"\noptional absent: {', '.join(absent_optional)}")
    if missing:
        print("\nmissing required:")
        for m in missing:
            print(f"  {m}")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=pathlib.Path,
                        default=BACKEND_ROOT / "audit_manifest.json",
                        help="manifest output path (default: audit_manifest.json)")
    parser.add_argument("--check", type=pathlib.Path, metavar="PATH",
                        help="verify the current tree against an existing manifest")
    parser.add_argument("--json", action="store_true",
                        help="write the manifest to stdout instead of a file")
    parser.add_argument("--sections", action="store_true",
                        help="list sections and file counts, then exit")
    parser.add_argument("--strict", action="store_true",
                        help="fail if any optional section is absent")
    args = parser.parse_args(argv)

    if args.sections:
        return _print_sections()

    if args.check:
        return _check(args.check)

    sections, missing, absent_optional = _collect()
    if missing:
        print("missing required paths:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        return 1
    if args.strict and absent_optional:
        print(f"optional sections absent (--strict): {', '.join(absent_optional)}",
              file=sys.stderr)
        return 1

    manifest = _build_manifest(sections, missing, absent_optional)

    if args.json:
        json.dump(manifest, sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
        return 0

    args.output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(f"manifest written: {args.output}", file=sys.stderr)
    print(f"  commit:   {manifest['commit']}", file=sys.stderr)
    print(f"  sections: {manifest['summary']['total_sections']}", file=sys.stderr)
    print(f"  files:    {manifest['summary']['total_files']}", file=sys.stderr)
    if absent_optional:
        print(f"  optional absent: {', '.join(absent_optional)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
