"""PROOF BATTERY - refresh.py (presenter file 13).

OFFLINE BY DESIGN: the embed route is an injected fake; the whole
ten-loader pipeline runs on the REAL corpus; NO test touches the
network. Exit 0 only on all-green.

The MEASURED table is the session's receipts (each loader's own
green battery). A red count means a source changed - re-measure
and update the table DELIBERATELY, never to make a red go away.

Usage: python3 prove_refresh.py
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
STAMP = "2026-11-10"
DIM = 12

# 2026-11-15: the expected counts were a frozen table (total 638, measured
# 2026-11-10). The corpus is live - the ledger and HANDOFF grow - so the
# table went red on every append, and updating it by hand is exactly the
# "make a red go away" this docstring forbids. The expectation is now
# MEASURED at run time: each loader runs on its own, from this battery's
# own copy of the path map (independent of refresh._loader_specs), and
# refresh must reproduce those counts, that total and that tier census
# exactly. What is proven is unchanged: refresh drops nothing, duplicates
# nothing and routes every loader. Only the source size is no longer frozen.
LOADER_ORDER = ("ledger", "blueprint", "deck", "audit", "competitors",
                "tech_notes", "approved_answers", "market_data",
                "glossary", "scientific_canon")
MEASURED: dict = {}        # filled below by measure_independently()
MEASURED_TOTAL = -1
TIER_CENSUS: dict = {}
SOURCE_FILES = -1


def _pkg(name, path):
    mod = types.ModuleType(name)
    mod.__path__ = [str(path)]
    sys.modules[name] = mod
    return mod


def _mod(name, relpath):
    spec = importlib.util.spec_from_file_location(name, PKG / relpath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_pkg("harmos_presenter", PKG)
_pkg("harmos_presenter.corpus", PKG / "corpus")
_pkg("harmos_presenter.corpus.ingest", PKG / "corpus" / "ingest")
_mod("harmos_presenter.corpus.chunking", "corpus/chunking.py")
_mod("harmos_presenter.corpus.store", "corpus/store.py")
_mod("harmos_presenter.corpus.embed", "corpus/embed.py")
for _rel in ("load_ledger", "load_blueprint", "load_deck", "load_audit",
            "load_competitors", "load_tech_notes",
            "load_approved_answers", "load_market_data",
            "load_domain_glossary", "load_scientific_canon"):
    _mod(f"harmos_presenter.corpus.ingest.{_rel}",
         f"corpus/ingest/{_rel}.py")
refresh_mod = _mod("harmos_presenter.corpus.refresh", "corpus/refresh.py")

Chunk = sys.modules["harmos_presenter.corpus.chunking"].Chunk
open_store = sys.modules["harmos_presenter.corpus.store"].open_store
dense_search = sys.modules["harmos_presenter.corpus.store"].dense_search
refresh_corpus = refresh_mod.refresh_corpus
check_global_uniqueness = refresh_mod.check_global_uniqueness
RefreshError = refresh_mod.RefreshError
main = refresh_mod.main

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except RefreshError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def cli_run(name, argv, want_code=None, want_ret=None, needles=()):
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            ret = main(argv)
    except SystemExit as exc:
        ok = want_code is not None and exc.code == want_code \
            and all(n in out.getvalue() + err.getvalue() for n in needles)
        return check(name, ok,
                     f"code={exc.code} out={out.getvalue()[:80]!r} "
                     f"err={err.getvalue()[:80]!r}")
    ok = want_ret is not None and ret == want_ret \
        and all(n in out.getvalue() + err.getvalue() for n in needles)
    return check(name, ok, f"ret={ret} err={err.getvalue()[:100]!r}")


def _vec_for(text: str) -> list[float]:
    v = [1.0, float(len(text) % 97)]
    v += [float(ord(c) % 89) for c in text[:9]]
    while len(v) < DIM:
        v.append(0.125)
    return v[:DIM]


def fake_embed(texts, *, base_url, model, timeout):
    return {"data": [{"embedding": _vec_for(t), "index": i}
                    for i, t in enumerate(texts)]}


def measure_independently():
    """Run every loader on its own; return counts, total, census, files."""
    ing = "harmos_presenter.corpus.ingest."
    dossiers = REPO / "docs" / "DOSSIERS"
    path_map = {
        "ledger": ("load_ledger", REPO / "HARMOS_MASTER_LEDGER_v1.6.md"),
        "blueprint": ("load_blueprint", REPO / "docs" / "BLUEPRINT.v2.md"),
        "deck": ("load_deck", REPO / "harmos-pitch" / "pitch-deck.md"),
        "audit": ("load_audit", REPO),
        "competitors": ("load_competitors",
                        dossiers / "market" / "competitors-2027"),
        "tech_notes": ("load_tech_notes", REPO),
        "approved_answers": ("load_approved_answers", dossiers),
        "market_data": ("load_market_data", dossiers / "market"),
        "glossary": ("load_domain_glossary", dossiers / "canon"),
        "scientific_canon": ("load_scientific_canon", dossiers / "canon"),
    }
    counts, census, files, total = {}, {}, set(), 0
    for name in LOADER_ORDER:
        fn_name, arg = path_map[name]
        chunks = getattr(sys.modules[ing + fn_name], fn_name)(
            arg, ingest_date=STAMP, max_chars=refresh_mod.CORPUS_MAX_CHARS)
        counts[name] = len(chunks)
        total += len(chunks)
        for c in chunks:
            census[c.tier] = census.get(c.tier, 0) + 1
            files.add(c.source_file)
    return counts, total, census, len(files)


MEASURED, MEASURED_TOTAL, TIER_CENSUS, SOURCE_FILES = measure_independently()
print(f"[obs] independently measured: total={MEASURED_TOTAL} "
      f"files={SOURCE_FILES} counts={MEASURED}")


def _syn(uid):
    return Chunk(text=f"text for {uid}", source_id=uid, heading="h",
                 kind="synthetic", source_file="syn.md",
                 ingest_date=STAMP, tier="project facts", part=None)


with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / "store" / "harmos.sqlite"
    db.parent.mkdir()

    receipt = refresh_corpus(REPO, db, ingest_date=STAMP,
                             base_url="http://127.0.0.1:9/v1",
                             model="noorix-embed", embed_fn=fake_embed)
    print(f"[obs] total={receipt.total} "
          f"counts={dict(receipt.loader_counts)}")
    check(f"A1 receipt: total {MEASURED_TOTAL}, every per-loader count equals its "
          "independently measured count",
          receipt.total == MEASURED_TOTAL
          and dict(receipt.loader_counts) == MEASURED,
          f"total={receipt.total} counts={dict(receipt.loader_counts)}")

    conn = open_store(db)
    n = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    check(f"A2 the store holds exactly {MEASURED_TOTAL} chunks", n == MEASURED_TOTAL,
          f"count={n}")

    dupes = conn.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT uid) FROM chunks").fetchone()[0]
    check("A3 zero duplicate uids in the live store (the cross-loader "
          "proof)", dupes == 0, f"dupes={dupes}")

    dated = conn.execute(
        "SELECT COUNT(*) FROM chunks WHERE ingest_date=?",
        (STAMP,)).fetchone()[0]
    files_n = conn.execute(
        "SELECT COUNT(DISTINCT source_file) FROM chunks").fetchone()[0]
    check(f"A4 every chunk carries the run date; {SOURCE_FILES} source files",
          dated == MEASURED_TOTAL and files_n == SOURCE_FILES,
          f"dated={dated} files={files_n}")

    census = dict(conn.execute(
        "SELECT tier, COUNT(*) FROM chunks GROUP BY tier").fetchall())
    check(f"A5 exact tier census equals the loaders' own census {TIER_CENSUS}",
          census == TIER_CENSUS, f"census={census}")

    _cite = _mod("harmos_presenter.answer.cite", "answer/cite.py")
    unresolved = []
    for (uid,) in conn.execute("SELECT uid FROM chunks"):
        try:
            _cite.resolve_citation(uid)
        except Exception as exc:  # noqa: BLE001 - collected and reported
            unresolved.append(f"{uid}: {type(exc).__name__}")
    check("A7 every stored uid resolves to a citation (cite.SOURCE_MAP "
          "covers every loader prefix)", unresolved == [],
          f"{len(unresolved)} unresolvable, e.g. {unresolved[:3]}")

    row = conn.execute(
        "SELECT text FROM chunks WHERE uid='slide-1'").fetchone()
    qvec = _vec_for(row[0])
    r1 = dense_search(conn, qvec, top_k=3)
    conn.close()

    receipt2 = refresh_corpus(REPO, db, ingest_date=STAMP,
                              base_url="http://127.0.0.1:9/v1",
                              model="noorix-embed", embed_fn=fake_embed)
    conn = open_store(db)
    r2 = dense_search(conn, _vec_for(row[0]), top_k=3)
    n2 = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    conn.close()
    check(f"A6 idempotent re-refresh: count stays {MEASURED_TOTAL}, retrieval "
          "identical, slide-1 retrievable",
          receipt2.total == MEASURED_TOTAL and n2 == MEASURED_TOTAL
          and r1 == r2 and "slide-1" in [u for u, _ in r1],
          f"n2={n2} r1={r1[:2]} r2={r2[:2]}")

    expect_raise("B1 cross-loader duplicate uid refused, named",
                 lambda: check_global_uniqueness(
                     [_syn("dup:1"), _syn("dup:1")]),
                 "dup:1", "silently swallow")
    expect_raise("B2 str repo_root refused with type named",
                 lambda: refresh_corpus(str(REPO), db,
                                        ingest_date=STAMP,
                                        base_url="http://b/v1",
                                        model="m", embed_fn=fake_embed),
                 "pathlib.Path")

    db3 = Path(tmp) / "store3" / "h.sqlite"
    db3.parent.mkdir()
    expect_raise("B3 a refused load is wrapped, naming the loader",
                 lambda: refresh_corpus(Path(tmp) / "nope", db3,
                                        ingest_date=STAMP,
                                        base_url="http://b/v1",
                                        model="m",
                                        embed_fn=fake_embed),
                 "loader 'ledger' refused")
    check("B3b zero writes: the refused run created no store file",
          not db3.exists())

    db4 = Path(tmp) / "store4" / "h.sqlite"
    db4.parent.mkdir()
    expect_raise("B4 the embed refusal is wrapped, naming the stage",
                 lambda: refresh_corpus(REPO, db4, ingest_date=STAMP,
                                        base_url=" ", model="m",
                                        embed_fn=fake_embed),
                 "embed of 'ledger' refused")
    conn = open_store(db4)
    n4 = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    conn.close()
    check("B4b that store holds zero chunks (loads wrote nothing)",
          n4 == 0, f"count={n4}")

    cli_run("C1 main([]) exits 2: required args named", [], want_code=2)
    cli_run("C2 malformed --ingest-date exits 2, named",
            ["--repo", str(REPO), "--store", str(db),
             "--ingest-date", "2026/11/10"],
            want_code=2, needles=("YYYY-MM-DD",))
    cli_run("C3 --help exits 0 and documents --repo", ["--help"],
            want_code=0, needles=("--repo",))

    saved = {k: os.environ.pop(k, None) for k in
             ("HARMOS_PRESENTER_GATEWAY_BASE_URL",
              "HARMOS_PRESENTER_EMBED_MODEL")}
    try:
        cli_run("C4 missing embed slots exit 2, env names in the "
                "message", ["--repo", str(REPO), "--store", str(db)],
                want_code=2,
                needles=("HARMOS_PRESENTER_GATEWAY_BASE_URL",))
        cli_run("C5 a refused refresh returns 1, stderr names the "
                "loader",
                ["--repo", str(Path(tmp) / "nope"), "--store",
                 str(db), "--gateway-base-url", "http://b/v1",
                 "--embed-model", "m"],
                want_ret=1, needles=("loader 'ledger' refused",))
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)