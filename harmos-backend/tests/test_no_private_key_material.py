"""Repository guard: no private key material is tracked under any filename.

The ignore rules match on names. A secret key saved as ``something.pub`` or
``notes.txt`` would pass those rules. This test checks content instead:

* PEM or OpenSSH private-key markers anywhere in any tracked file.
* Tracked files whose exact byte length equals a private-key or
  decapsulation-key length for a finalized NIST algorithm:
    - ML-DSA-87 secret key      4,896 bytes  (FIPS 204)
    - SLH-DSA-SHA2-256s secret  128 bytes    (FIPS 205)
    - ML-KEM-1024 decapsulation 3,168 bytes  (FIPS 203)

Positive controls plant each shape in a temp file, so a broken marker list or
a broken length map cannot pass vacuously. The test prints paths only.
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
# Assembled so this file does not contain the marker it searches for.
OPENSSH_BINARY_MARKER = b"openssh" + b"-key-v1"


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


def _relative(path: pathlib.Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _pem_hits(paths) -> list[str]:
    """Paths whose whole content carries a private-key marker."""
    hits: list[str] = []
    for path in paths:
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        if any(marker in data for marker in PEM_MARKERS) or OPENSSH_BINARY_MARKER in data:
            hits.append(_relative(path))
    return hits


def _files_of_length(paths, length: int) -> list[str]:
    return [_relative(p) for p in paths if p.is_file() and p.stat().st_size == length]


def test_tracked_files_were_found() -> None:
    files = [p for p in _tracked_files() if p.is_file()]
    assert len(files) > 100, "repository listing looks empty; the scan would pass vacuously"


def test_pem_scan_catches_a_header_past_the_first_4k(tmp_path) -> None:
    planted = tmp_path / "planted.txt"
    planted.write_bytes(b"x" * 8192 + PEM_MARKERS[0] + b"\n")
    assert _pem_hits([planted]) == [str(planted)]


def test_pem_scan_catches_the_openssh_binary_marker(tmp_path) -> None:
    planted = tmp_path / "planted.bin"
    planted.write_bytes(OPENSSH_BINARY_MARKER + b"\x00" * 64)
    assert _pem_hits([planted]) == [str(planted)]


def test_pem_scan_ignores_ordinary_content(tmp_path) -> None:
    planted = tmp_path / "plain.txt"
    planted.write_bytes(b"just some text, no key here\n")
    assert _pem_hits([planted]) == []


def test_length_map_is_the_documented_set() -> None:
    assert set(PRIVATE_KEY_LENGTHS) == {4896, 128, 3168}


@pytest.mark.parametrize("length,label", sorted(PRIVATE_KEY_LENGTHS.items()))
def test_length_scan_catches_a_planted_key_of_each_length(tmp_path, length, label) -> None:
    planted = tmp_path / f"key-{length}.bin"
    planted.write_bytes(b"\x00" * length)
    assert _files_of_length([planted], length) == [str(planted)]


def test_no_pem_private_key_headers() -> None:
    hits = _pem_hits(_tracked_files())
    assert not hits, f"private-key marker in tracked files: {hits}"


@pytest.mark.parametrize("length,label", sorted(PRIVATE_KEY_LENGTHS.items()))
def test_no_tracked_file_has_private_key_length(length: int, label: str) -> None:
    hits = _files_of_length(_tracked_files(), length)
    assert not hits, f"tracked files of {length} bytes (a {label} length): {hits}"
