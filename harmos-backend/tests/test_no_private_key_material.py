"""Repository guard: no private key material is tracked under any filename.

The ignore rules match on names. A secret key saved as ``something.pub`` or
``notes.txt`` would pass those rules. This test checks content instead:

* PEM or PKCS private-key headers in any tracked file.
* Tracked files whose exact byte length equals a private-key or decapsulation-key
  length for a finalized NIST algorithm:
    - ML-DSA-87 secret key      4,896 bytes  (FIPS 204)
    - SLH-DSA-SHA2-256s secret  128 bytes    (FIPS 205)
    - ML-KEM-1024 decapsulation 3,168 bytes  (FIPS 203)

The test prints file paths only. It never prints file contents.
"""

from __future__ import annotations

import pathlib
import subprocess

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]

PRIVATE_KEY_LENGTHS: dict[int, str] = {
    4896: "ML-DSA-87 secret key",
    128: "SLH-DSA-SHA2-256s secret key",
    3168: "ML-KEM-1024 decapsulation key",
}

# Built from parts so this file does not contain the headers it searches for.
_PEM_OPEN = b"-----" + b"BEGIN "
PEM_MARKERS: tuple[bytes, ...] = tuple(
    _PEM_OPEN + label + b"-----"
    for label in (
        b"PRIVATE KEY",
        b"RSA PRIVATE KEY",
        b"EC PRIVATE KEY",
        b"ENCRYPTED PRIVATE KEY",
        b"OPENSSH PRIVATE KEY",
    )
)


def _tracked_files() -> list[pathlib.Path]:
    """Tracked files in the repository, or every file under the root without git."""
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],
            check=True,
            capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return [p for p in REPO_ROOT.rglob("*") if p.is_file()]
    names = [n for n in out.decode("utf-8", errors="replace").split("\0") if n]
    return [REPO_ROOT / n for n in names]


def test_tracked_files_were_found() -> None:
    files = [p for p in _tracked_files() if p.is_file()]
    assert len(files) > 100, "repository listing looks empty; the scan would pass vacuously"


def test_no_pem_private_key_headers() -> None:
    hits: list[str] = []
    for path in _tracked_files():
        if not path.is_file():
            continue
        try:
            head = path.read_bytes()[:4096]
        except OSError:
            continue
        if any(marker in head for marker in PEM_MARKERS):
            hits.append(str(path.relative_to(REPO_ROOT)))
    assert not hits, f"private-key PEM header in tracked files: {hits}"


@pytest.mark.parametrize("length,label", sorted(PRIVATE_KEY_LENGTHS.items()))
def test_no_tracked_file_has_private_key_length(length: int, label: str) -> None:
    hits: list[str] = []
    for path in _tracked_files():
        if path.is_file() and path.stat().st_size == length:
            hits.append(str(path.relative_to(REPO_ROOT)))
    assert not hits, f"tracked files of {length} bytes (a {label} length): {hits}"
