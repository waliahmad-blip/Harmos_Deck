#!/usr/bin/env python3
"""Write the HARMOS log off this machine as one digest per object.

Read-only against the source database; the script is incapable of mutating
the log. Transport is rclone (option B): this script only produces a local
destination directory and never talks to a remote, so pushing the directory
into an object-locked bucket is the cron entry's job, not ours.
"""
from __future__ import annotations

import os
from harmos.lib.migration_guard import LIVE_CONFIRM_ENV, LIVE_OVERRIDE_ENV, MigrationGuardError, postgres_database
from harmos.config import settings

def _refuse_live_without_confirmation() -> None:
    url = str(settings.DATABASE_URL or "")
    name = postgres_database(url)
    if name is None:
        return
    if os.environ.get(LIVE_OVERRIDE_ENV) != "1" or os.environ.get(LIVE_CONFIRM_ENV) != name:
        raise MigrationGuardError(
            f"refusing to read the live database; set {LIVE_OVERRIDE_ENV}=1 and {LIVE_CONFIRM_ENV}={name}")

_refuse_live_without_confirmation()

import argparse
import base64
import datetime
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Iterator

EXIT_OK = 0
EXIT_CONFIG = 2
EXIT_HELD = 3
EXIT_WRITE = 4
EXIT_INTERNAL = 5


class ConfigError(Exception):
    """Missing or unusable configuration; nothing was written."""


class DatabaseHeldError(Exception):
    """Another process holds the source database."""


class WriteError(Exception):
    """The destination rejected a write; the record is not complete."""


class VerifyError(Exception):
    """The replica on disk does not match its own manifest."""


REPO_ROOT = Path(__file__).resolve().parents[1]

# The database path is a setting, not a search. harmos.config resolves it from the
# .env in the working directory, which cron supplies by cd-ing here first.

REQUIRED_TABLES = ("ask_receipts", "epoch_anchors", "anchor_proofs",
                   "citadel_keys", "alembic_version")

RECEIPT_COLUMNS = (
    "receipt_id", "receipt_hash", "question_hash", "answer_hash",
    "evidence_root", "prev_hash", "nonce", "signature", "public_key",
    "signed_at", "visibility",
)

SPEC_FILES = (
    ("wire_format", ("docs/WIRE_FORMAT.md",)),
)

MANIFEST_NAME = "manifest.json"
MANIFEST_DIGEST_NAME = "manifest.sha512"

CHUNK = 1024 * 1024


def sha512_of_file(path: Path) -> str:
    h = hashlib.sha512()
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def resolve_database() -> Path:
    """The configured SQLite file, or HARMOS_DB_PATH as an explicit override.

    Never a search path: a probe that falls through to a directory that does not
    exist reports success while replicating nothing.
    """
    override = os.environ.get("HARMOS_DB_PATH")
    if override:
        chosen = Path(override)
        if not chosen.is_file():
            raise ConfigError(f"HARMOS_DB_PATH={override} is not a file")
        return chosen

    from harmos.config import settings


    if not settings.USE_SQLITE:
        raise ConfigError(
            "the configured database is not SQLite; this script replicates a "
            "SQLite file and will not guess at another backend"
        )
    chosen = Path(settings.SQLITE_PATH)
    if not chosen.is_file():
        raise ConfigError(f"settings.SQLITE_PATH={chosen} does not exist")
    return chosen


def note_concurrent_readers(db_path: Path) -> None:
    """Report other pids holding the file. Never refuse.

    A backup that will not run while the database is in use is a backup that never
    runs: the gateway is up continuously. SQLite in WAL mode allows concurrent
    readers and this connection is opened read-only, so concurrency is expected
    rather than dangerous. verify_all.py refuses for a different reason — it runs
    test suites against the same file — and that guard does not belong here.
    """
    holders: list[str] = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit() or int(proc.name) == os.getpid():
            continue
        try:
            fds = list((proc / "fd").iterdir())
        except (FileNotFoundError, PermissionError):
            continue
        for fd in fds:
            try:
                target = os.readlink(fd)
            except OSError:
                continue
            if target == str(db_path):
                holders.append(proc.name)
                break
    if holders:
        print(
            f"note: {db_path.name} is open in pid(s) {', '.join(sorted(holders))};"
            " copying read-only"
        )


def open_read_only(db_path: Path) -> sqlite3.Connection:
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def check_schema(conn: sqlite3.Connection) -> None:
    present = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    missing = [t for t in REQUIRED_TABLES if t not in present]
    if missing:
        raise ConfigError(f"source database lacks tables: {missing}")


def serialize_row(row: sqlite3.Row) -> tuple[dict[str, object], list[str]]:
    record: dict[str, object] = {}
    b64: list[str] = []
    for key in row.keys():
        value = row[key]
        if isinstance(value, (bytes, memoryview)):
            record[key] = base64.b64encode(bytes(value)).decode("ascii")
            b64.append(key)
        else:
            record[key] = value
    return record, b64


def stream_table(conn: sqlite3.Connection, table: str,
                 columns: tuple[str, ...] | None) -> Iterator[bytes]:
    select = (
        ", ".join(f'"{c}"' for c in columns) if columns else "*"
    )
    cur = conn.execute(f"SELECT {select} FROM [{table}] ORDER BY rowid")
    cur.arraysize = 512
    for row in cur:
        record, _ = serialize_row(row)
        yield (json.dumps(record, separators=(",", ":"),
                          sort_keys=True) + "\n").encode("utf-8")


def write_object(dest: Path, name: str,
                 chunks: Iterator[bytes]) -> dict[str, object]:
    """Write to a temp file, then keep or replace the real one untouched."""
    digest = hashlib.sha512()
    total = 0
    tmp = dest / f".{name}.partial"
    with open(tmp, "wb") as f:
        for chunk in chunks:
            digest.update(chunk)
            f.write(chunk)
            total += len(chunk)
    final = dest / name
    sha = digest.hexdigest()
    if final.exists() and sha512_of_file(final) == sha:
        tmp.unlink()
        return {"name": name, "sha512": sha, "bytes": total,
                "status": "unchanged"}
    os.replace(tmp, final)
    return {"name": name, "sha512": sha, "bytes": total,
            "status": "written"}


def spec_object() -> dict[str, object]:
    spec: dict[str, object] = {}
    for label, candidates in SPEC_FILES:
        chosen = next(
            (REPO_ROOT / c for c in candidates
             if (REPO_ROOT / c).is_file()), None
        )
        if chosen is None:
            raise ConfigError(
                f"spec file for '{label}' not found under {REPO_ROOT} "
                f"(looked for {list(candidates)})"
            )
        spec[label] = {"path": str(chosen), "sha512": sha512_of_file(chosen)}
    return spec


def schema_object(conn: sqlite3.Connection) -> Iterator[bytes]:
    alembic = [
        serialize_row(row)[0]
        for row in conn.execute("SELECT * FROM alembic_version")
    ]
    tables = sorted(
        row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    )
    payload = json.dumps({"alembic_version": alembic, "tables": tables},
                          indent=2, sort_keys=True)
    yield (payload + "\n").encode("utf-8")


def build_record(dest: Path, db_path: Path) -> dict[str, object]:
    """Produce the whole record; manifest pieces are returned separately."""
    conn = open_read_only(db_path)
    try:
        check_schema(conn)
        db_sha = sha512_of_file(db_path)

        counts = {
            t: conn.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
            for t in ("ask_receipts", "epoch_anchors")
        }
        state = "empty" if counts["ask_receipts"] == 0 \
            and counts["epoch_anchors"] == 0 else "populated"

        receipt_cur = conn.execute(
            "SELECT " + ", ".join(f'"{c}"' for c in RECEIPT_COLUMNS)
            + " FROM ask_receipts ORDER BY rowid"
        )
        receipt_cur.arraysize = 512

        def receipts() -> Iterator[bytes]:
            for row in receipt_cur:
                yield (json.dumps(serialize_row(row)[0],
                                  separators=(",", ":"), sort_keys=True)
                       + "\n").encode("utf-8")

        objects: list[dict[str, object]] = [
            write_object(dest, "receipts.jsonl", receipts()),
            write_object(dest, "anchors.jsonl",
                         stream_table(conn, "epoch_anchors", None)),
            write_object(dest, "proofs.jsonl",
                         stream_table(conn, "anchor_proofs", None)),
            write_object(dest, "registry.jsonl",
                         stream_table(conn, "citadel_keys", None)),
            write_object(dest, "schema.json", schema_object(conn)),
        ]

        def spec_chunks() -> Iterator[bytes]:
            yield (json.dumps(spec_object(), indent=2,
                              sort_keys=True) + "\n").encode("utf-8")

        objects.append(write_object(dest, "spec.json", spec_chunks()))
    finally:
        conn.close()

    manifest = {
        "state": state,
        "generated_at": datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat(),
        "db_sha512": db_sha,
        "transport": "local-directory (rclone push is cron's job)",
        "immutability": "unverified",
        "objects": objects,
    }
    return manifest


def finish_manifest(dest: Path, manifest: dict[str, object]) -> None:
    payload = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    blob = payload.encode("utf-8")
    tmp = dest / f".{MANIFEST_NAME}.partial"
    with open(tmp, "wb") as f:
        f.write(blob)
    os.replace(tmp, dest / MANIFEST_NAME)
    digest = hashlib.sha512(blob).hexdigest()
    with open(dest / MANIFEST_DIGEST_NAME, "w", encoding="utf-8") as f:
        f.write(digest + "\n")


def run_replication(dest: Path) -> int:
    db_path = resolve_database()
    note_concurrent_readers(db_path)
    dest.mkdir(parents=True, exist_ok=True)

    manifest = build_record(dest, db_path)
    finish_manifest(dest, manifest)

    print("IMMUTABILITY UNVERIFIED: destination is a local directory; "
          "object lock, if any, lives in the remote bucket")
    print(f"state: {manifest['state']}")
    for obj in manifest["objects"]:
        print(f"{obj['name']}  {obj['bytes']} bytes  {obj['sha256']}  "
              f"{obj['status']}")
    return EXIT_OK


def run_verify(dest: Path) -> int:
    manifest_path = dest / MANIFEST_NAME
    if not manifest_path.is_file():
        raise VerifyError(f"no manifest at {manifest_path}")
    recorded = (dest / MANIFEST_DIGEST_NAME).read_text(
        encoding="utf-8"
    ).strip()
    actual = sha512_of_file(manifest_path)
    mismatches: list[str] = []
    if recorded != actual:
        mismatches.append(
            f"{MANIFEST_NAME}: manifest says {recorded}, bytes hash {actual}"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for obj in manifest["objects"]:
        path = dest / obj["name"]
        if not path.is_file():
            mismatches.append(f"{obj['name']}: missing")
            continue
        sha = sha512_of_file(path)
        if sha != obj["sha512"]:
            mismatches.append(
                f"{obj['name']}: manifest says {obj['sha256']}, "
                f"bytes hash {sha}"
            )
    for line in mismatches:
        print(f"MISMATCH {line}", file=sys.stderr)
    print(f"verify: {len(manifest['objects'])} objects, "
          f"{len(mismatches)} mismatches")
    if mismatches:
        return EXIT_WRITE
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write the append-only HARMOS log off this machine."
    )
    parser.add_argument("--destination", default=None,
                        help="local directory to write the record into")
    parser.add_argument("--dry-run", action="store_true",
                        help="local write only, nothing remote is assumed")
    parser.add_argument("--verify", default=None, metavar="DESTINATION",
                        help="re-hash a written record against its manifest")
    args = parser.parse_args(argv)

    try:
        if args.verify:
            return run_verify(Path(args.verify))
        if args.destination is None or not args.destination.strip():
            raise ConfigError(
                "--destination is empty; the record has nowhere to go"
            )
        return run_replication(Path(args.destination))
    except ConfigError as exc:
        print(f"config error (exit {EXIT_CONFIG}): {exc}", file=sys.stderr)
        return EXIT_CONFIG
    except DatabaseHeldError as exc:
        print(f"database held (exit {EXIT_HELD}): {exc}", file=sys.stderr)
        return EXIT_HELD
    except (WriteError, OSError) as exc:
        print(f"write failure (exit {EXIT_WRITE}): {exc}", file=sys.stderr)
        return EXIT_WRITE
    except VerifyError as exc:
        print(f"write failure (exit {EXIT_WRITE}): {exc}", file=sys.stderr)
        return EXIT_WRITE
    except Exception as exc:  # keep exit 5 honest for anything untyped
        print(f"internal error (exit {EXIT_INTERNAL}): {exc!r}",
              file=sys.stderr)
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main())
