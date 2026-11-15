"""PROOF BATTERY - load_live_feed.py (loader 9e).

OFFLINE BY DESIGN: the fetch is injected; NO test here touches
the network (the live fetch is an operational run, never a
test). Exit 0 only on all-green. Covers (order 3.4): the real
registry parses with all five owned specs; fail-closed registry
paths; fail-soft fetches; proposal writing (ask, counts, re-date
lines, payload files, cap+truncation); byte-identical
determinism; and the never-writes-base law, proven two ways:
hashes of the real 13 market dossiers + registry unchanged
after a proposal run, and drafts inside the repo refused.

Usage: python3 prove_load_live_feed.py [registry-path]
"""
from __future__ import annotations

import hashlib
import importlib.util
import shutil
import sys
import tempfile
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
DEFAULT_REGISTRY = REPO / "docs" / "DOSSIERS" / "market" / \
    "live-feed-sources.md"
MARKET_DIR = REPO / "docs" / "DOSSIERS" / "market"
STAMP = "2026-11-10"

FAKE_PAYLOADS = {
    "https://stats.wto.org/": b"WTO portal snapshot",
    "https://data.wto.org/": b"WTO data api snapshot",
    "https://www.nist.gov/news-events/news": b"NIST news snapshot",
    "https://csrc.nist.gov/": b"NIST CSRC snapshot",
    "https://www.newyorkfed.org/research/policy/gscpi": b"GSCPI series",
    "https://www.stats.gov.sa/": b"GASTAT snapshot",
    "https://mempool.space/api": b"mempool fee json",
}
DEAD_URL = "https://www.blockchain.com/charts"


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
loader = _mod("harmos_presenter.corpus.ingest.load_live_feed",
              "corpus/ingest/load_live_feed.py")

load_registry = loader.load_registry
fetch_all = loader.fetch_all
propose_live_feeds = loader.propose_live_feeds
LiveFeedError = loader.LiveFeedError
REGISTRY_MIN_BYTES = loader.REGISTRY_MIN_BYTES
PAYLOAD_CAP = loader.PAYLOAD_CAP

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


def expect_raise(name, fn, *needles):
    try:
        fn()
    except LiveFeedError as exc:
        msg = str(exc)
        lacking = [n for n in needles if n not in msg]
        return check(name, not lacking, f"message lacks {lacking}: {msg}")
    except Exception as exc:
        return check(name, False,
                     f"wrong exception {type(exc).__name__}: {exc}")
    return check(name, False, "no exception raised")


def fake_fetch(url, *, timeout):
    if url == DEAD_URL:
        raise RuntimeError("simulated outage")
    return "200", FAKE_PAYLOADS[url]


def fake_fetch_big(url, *, timeout):
    return "200", b"x" * (PAYLOAD_CAP + 10)


registry = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_REGISTRY

# real-registry smoke ----------------------------------------------------
specs = load_registry(registry)
print(f"[obs] registry={registry} bytes={registry.stat().st_size} "
      f"floor={REGISTRY_MIN_BYTES} owned={[s.section_id for s in specs]} "
      f"urls={[len(s.urls) for s in specs]}")

check("A1 five owned specs parse (ids 1,2,3,6,7; names WTO/NIST/GSCPI/"
      "GASTAT/Bitcoin; url counts 2,2,1,1,2)",
      [s.section_id for s in specs] == [1, 2, 3, 6, 7]
      and [len(s.urls) for s in specs] == [2, 2, 1, 1, 2]
      and "WTO" in specs[0].name and "NIST" in specs[1].name
      and "GSCPI" in specs[2].name.upper()
      and "GASTAT" in specs[3].name.upper()
      and "Bitcoin" in specs[4].name,
      f"got ids={[s.section_id for s in specs]} "
      f"names={[s.name for s in specs]}")

s1, s2, _, s6, s7 = specs
check("A2 refresh targets mapped; neighbors (4 SBP, 5 PBS) excluded",
      "supply-chain-2027.md" in s1.refreshes
      and "machine-economy-2027.md" in s1.refreshes
      and "pqc-market-2027.md" in s2.refreshes
      and "middle-east-2027.md" in s6.refreshes
      and "bitcoin-anchors-2027.md" in s7.refreshes,
      f"s1={s1.refreshes} s2={s2.refreshes} s7={s7.refreshes}")

# mocked fetch + proposal battery ---------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    drafts = Path(tmp) / "drafts"
    proposal = propose_live_feeds(registry, drafts, pull_date=STAMP,
                                   fetch=fake_fetch)
    body = proposal.proposal_path.read_text(encoding="utf-8")
    print(f"[obs] fetched urls=7 ok={proposal.ok_count} "
          f"failed={proposal.fail_count} "
          f"payloads={len(proposal.payload_paths)}")

    check("B3 fetch_all fail-soft: 7 ok, 1 failed, error recorded",
          proposal.ok_count == 7 and proposal.fail_count == 1
          and "simulated outage" in body,
          f"ok={proposal.ok_count} fail={proposal.fail_count}")

    check("B4 proposal carries the ask, the pull date, per-endpoint "
          "lines, and 5 re-date targets",
          "your word applies them" in proposal.ask
          and STAMP in body and "FAILED" in body
          and "re-date to " + STAMP in body
          and len(proposal.payload_paths) == 7)

    first = proposal.proposal_path.read_bytes()
    proposal2 = propose_live_feeds(registry, drafts, pull_date=STAMP,
                                   fetch=fake_fetch)
    check("B5 deterministic: two runs, byte-identical proposal",
          first == proposal2.proposal_path.read_bytes())

    specs_big = [s if s.section_id != 7 else
                 type(s)(s.section_id, s.name, (DEAD_URL, s.urls[0]),
                         s.cadence, s.refreshes) for s in specs]
    fetched_big = fetch_all(specs_big, fetch=fake_fetch_big)
    big_hit = [f for f in fetched_big if f.url == DEAD_URL][0]
    check("B6 payload cap enforced with truncation recorded",
          len(big_hit.payload) == PAYLOAD_CAP
          and "truncated at cap" in big_hit.status,
          f"len={len(big_hit.payload)} status={big_hit.status}")

    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(MARKET_DIR.glob("*.md"))}
    propose_live_feeds(registry, Path(tmp) / "drafts2", pull_date=STAMP,
                       fetch=fake_fetch)
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(MARKET_DIR.glob("*.md"))}
    check("B7 never-writes-base: all 13 market dossiers byte-unchanged "
          "after a proposal run", before == after)

    expect_raise("B8 drafts inside the repo refused",
                 lambda: propose_live_feeds(
                     registry, REPO / "docs" / "DOSSIERS" / "_refused",
                     pull_date=STAMP, fetch=fake_fetch),
                 "refuses to write inside the repo")

# fail-closed registry battery ------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    keep = registry.read_bytes()

    expect_raise("C9 str registry path rejected with type named",
                 lambda: load_registry(str(registry)), "pathlib.Path")
    expect_raise("C10 missing registry raises",
                 lambda: load_registry(work / "nope.md"), "no such file")

    (work / "zero.md").write_bytes(b"")
    expect_raise("C11 zero-byte registry raises",
                 lambda: load_registry(work / "zero.md"), "zero bytes")

    (work / "small.md").write_bytes(b"x" * 512)
    expect_raise("C12 under-floor registry raises naming size and floor",
                 lambda: load_registry(work / "small.md"),
                 "512", str(REGISTRY_MIN_BYTES))

    (work / "moji.md").write_bytes(b"\xff" * (REGISTRY_MIN_BYTES + 500))
    expect_raise("C13 mojibake registry raises (UTF-8 guard)",
                 lambda: load_registry(work / "moji.md"), "UTF-8")

    text = keep.decode("utf-8")
    renamed = text.replace("## 7.", "## 9.", 1)
    (work / "noseven.md").write_text(renamed, encoding="utf-8")
    expect_raise("C14 owned section 7 missing is a named refusal",
                 lambda: load_registry(work / "noseven.md"),
                 "owned section 7 is missing")

    broken = text.replace(
        "- Endpoints: https://www.stats.gov.sa/", "- Broken: none", 1)
    (work / "malformed.md").write_text(broken, encoding="utf-8")
    expect_raise("C15 section without Endpoints is a named refusal",
                 lambda: load_registry(work / "malformed.md"),
                 "section 6: no Endpoints URLs")

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)