"""PROOF BATTERY - load_pakistan_feed.py (loader 9f).

OFFLINE BY DESIGN: the fetch is injected; NO test touches the
network. Exit 0 only on all-green. Covers (order 3.4): the real
registry parses with both Pakistan specs (4 SBP urls 2, 5 PBS
url 1); rule 4 carried verbatim in ask and body; fail-closed
registry paths; fail-soft fetch; proposal writing; byte-identical
determinism; and the never-writes-base law proven by hashes of
all 13 market dossiers - pakistan-market-2026.md named - plus the
inside-repo refusal.

Usage: python3 prove_load_pakistan_feed.py [registry-path]
"""
from __future__ import annotations

import hashlib
import importlib.util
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
    "https://www.sbp.org.pk/ecodata/": b"SBP ecodata snapshot",
    "https://www.sbp.org.pk/press/": b"SBP press snapshot",
    "https://www.pbs.gov.pk/": b"PBS trade summary snapshot",
}
DEAD_URL = "https://www.pbs.gov.pk/"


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
_mod("harmos_presenter.corpus.ingest.load_live_feed",
     "corpus/ingest/load_live_feed.py")
loader = _mod("harmos_presenter.corpus.ingest.load_pakistan_feed",
              "corpus/ingest/load_pakistan_feed.py")

load_pakistan_specs = loader.load_pakistan_specs
propose_pakistan_feeds = loader.propose_pakistan_feeds
LiveFeedError = loader.LiveFeedError
REGISTRY_MIN_BYTES = loader.REGISTRY_MIN_BYTES
RULE4_LINE = loader.RULE4_LINE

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
        raise RuntimeError("simulated PBS outage")
    return "200", FAKE_PAYLOADS[url]


registry = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_REGISTRY

# real-registry smoke ----------------------------------------------------
specs = load_pakistan_specs(registry)
print(f"[obs] registry={registry} bytes={registry.stat().st_size} "
      f"owned={[s.section_id for s in specs]} "
      f"urls={[len(s.urls) for s in specs]} "
      f"names={[s.name for s in specs]}")

check("A1 two Pakistan specs parse (ids 4 SBP, 5 PBS; urls 2, 1)",
      [s.section_id for s in specs] == [4, 5]
      and [len(s.urls) for s in specs] == [2, 1]
      and "SBP" in specs[0].name and "PBS" in specs[1].name,
      f"got {[s.section_id for s in specs]} "
      f"{[s.name for s in specs]}")

check("A2 refresh targets = pakistan-market-2026.md only (neighbors "
      "never touched); rule-4 line carried in the module",
      all(s.refreshes == ("pakistan-market-2026.md",) for s in specs)
      and "re-verified live" in RULE4_LINE,
      f"refreshes={[s.refreshes for s in specs]}")

# mocked fetch + proposal battery ---------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    drafts = Path(tmp) / "drafts"
    proposal = propose_pakistan_feeds(registry, drafts,
                                      pull_date=STAMP,
                                      fetch=fake_fetch)
    body = proposal.proposal_path.read_text(encoding="utf-8")
    print(f"[obs] fetched urls=3 ok={proposal.ok_count} "
          f"failed={proposal.fail_count} "
          f"payloads={len(proposal.payload_paths)}")

    check("B3 fail-soft: 2 ok, 1 failed, error recorded",
          proposal.ok_count == 2 and proposal.fail_count == 1
          and "simulated PBS outage" in body,
          f"ok={proposal.ok_count} fail={proposal.fail_count}")

    check("B4 proposal: the ask + rule 4 verbatim + a Rule-4 body "
          "section + re-date targets + 2 payloads + distinct filename",
          "your word applies them" in proposal.ask.lower()
          and RULE4_LINE in proposal.ask
          and "## Rule 4" in body
          and "re-date to " + STAMP in body
          and len(proposal.payload_paths) == 2
          and proposal.proposal_path.name == "proposal-pakistan.md",
          f"ask={proposal.ask!r}")

    first = proposal.proposal_path.read_bytes()
    proposal2 = propose_pakistan_feeds(registry, drafts,
                                       pull_date=STAMP,
                                       fetch=fake_fetch)
    check("B5 deterministic: two runs, byte-identical proposal",
          first == proposal2.proposal_path.read_bytes())

    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(MARKET_DIR.glob("*.md"))}
    propose_pakistan_feeds(registry, Path(tmp) / "drafts2",
                           pull_date=STAMP, fetch=fake_fetch)
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(MARKET_DIR.glob("*.md"))}
    check("B6 never-writes-base: all 13 market dossiers byte-unchanged "
          "(pakistan-market-2026.md included)", before == after)

    expect_raise("B7 drafts inside the repo refused",
                 lambda: propose_pakistan_feeds(
                     registry, REPO / "docs" / "DOSSIERS" / "_refused2",
                     pull_date=STAMP, fetch=fake_fetch),
                 "refuses to write inside the repo")

# fail-closed registry battery ------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    text = registry.read_text(encoding="utf-8")

    expect_raise("C8 str registry path rejected with type named",
                 lambda: load_pakistan_specs(str(registry)),
                 "pathlib.Path")
    expect_raise("C9 missing registry raises",
                 lambda: load_pakistan_specs(work / "nope.md"),
                 "no such file")

    (work / "zero.md").write_bytes(b"")
    expect_raise("C10 zero-byte registry raises",
                 lambda: load_pakistan_specs(work / "zero.md"),
                 "zero bytes")

    (work / "small.md").write_bytes(b"x" * 512)
    expect_raise("C11 under-floor registry raises naming size and floor",
                 lambda: load_pakistan_specs(work / "small.md"),
                 "512", str(REGISTRY_MIN_BYTES))

    (work / "moji.md").write_bytes(b"\xff" * (REGISTRY_MIN_BYTES + 500))
    expect_raise("C12 mojibake registry raises (UTF-8 guard)",
                 lambda: load_pakistan_specs(work / "moji.md"), "UTF-8")

    (work / "no4.md").write_text(text.replace("## 4.", "## 44.", 1),
                                 encoding="utf-8")
    expect_raise("C13 owned section 4 missing is a named refusal",
                 lambda: load_pakistan_specs(work / "no4.md"),
                 "owned section 4 is missing")

    (work / "no5.md").write_text(text.replace("## 5.", "## 55.", 1),
                                 encoding="utf-8")
    expect_raise("C14 owned section 5 missing is a named refusal",
                 lambda: load_pakistan_specs(work / "no5.md"),
                 "owned section 5 is missing")

    broken = text.replace("- Endpoints: https://www.pbs.gov.pk/",
                          "- Broken: https://www.pbs.gov.pk/", 1)
    (work / "noep.md").write_text(broken, encoding="utf-8")
    expect_raise("C15 section 5 without Endpoints is a named refusal",
                 lambda: load_pakistan_specs(work / "noep.md"),
                 "section 5: no Endpoints URLs")

    nocad = text.replace(
        "- Cadence: MPS per Monetary Policy Committee schedule",
        "- Rhythm: MPS per Monetary Policy Committee schedule", 1)
    (work / "nocad.md").write_text(nocad, encoding="utf-8")
    expect_raise("C16 section 4 without Cadence is a named refusal",
                 lambda: load_pakistan_specs(work / "nocad.md"),
                 "section 4: no Cadence line")

# verdict ----------------------------------------------------------------
passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)