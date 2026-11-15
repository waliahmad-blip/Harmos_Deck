"""HARMOS PRESENTER - CITATION RESOLUTION (uid -> display string).

File 16 of the presenter build. VOICE_PRESENTER §3 line 57 is
the authority: 'answer/cite.py # resolves slide/section ids to
display strings'.

The uid grammar (the session's receipts, each loader proven):
  deck          slide-N           (file 5)
  ledger        ledger:<sect> or D/C/E/F ids (file 3; the 628-
                chunk census verified the entry ids unique)
  blueprint     blueprint:<n>|preamble      (files 4 + the fix)
  audit family  audit:/threat:/kun:/kun-appb:/proof:/pq:<id>
                (file 6)
  competitors   <stem>:<n>|preamble        (file 7)
  tech notes    wire-format:/cbom:/...:<id> (file 8)
  approved      wali-ahmad:/noorish-sabah:/qa-bank-wali:/qa-bank-noorish:/
                protocol-contacts:<id> (file 9; the loader's file stems)
  dossiers      <stem>:<n>|preamble         (9b/9c/9d)
  ANY uid ending ':pN' is a paragraph part of a parent id.

Design, binding:
1. RESOLUTION IS A PURE MAP over the uid grammar - no store
   reads, no network, no clocks: deterministic, same uid ->
   same display string.
2. EVERY KNOWN PREFIX MAPS; an unknown prefix is REFUSED, named
   (never a garbage citation on any surface). A bare uid with
   no prefix is accepted ONLY in the known bare families
   (deck slide-N, ledger entry ids D/C/E/F) - both proven
   unique corpus-wide.
3. DISPLAY FORM: '<Source>, <locator>' - e.g. 'Deck, Slide 5';
   'Master Ledger, D118'; 'Blueprint, section 3';
   'Supply Chain 2027 dossier, section 2'; 'QA Bank (Wali),
   section A'. The part suffix ':pN' renders as ' (part N)'.
4. WORKS ON BOTH SHAPES: a raw uid ('ledger:D118') or a
   prompt-block id ('[3] ledger:D118') - the block form is
   stripped, so generate.py (17) can cite straight from the
   model output.
5. FAIL CLOSED on shape violations: empty, whitespace, unknown
   prefix, empty locator - each refusal names the uid and the
   rule.
"""
from __future__ import annotations

import re

__all__ = ["CiteError", "SOURCE_MAP", "resolve_citation"]

_ENTRY_ID = re.compile(
    r"^(?:D\d{1,3}|C\d{1,2}|F\d{1,2}|E\d{1,2})(?::p\d+)?$")
_SLIDE_ID = re.compile(r"^slide-(\d+)$")
_BLOCK_ID = re.compile(r"^\[(\d+)\]\s*(.+)$")
_PART_SUFFIX = re.compile(r"^(:p\d+)$")

# prefix -> display source name (the session's receipts, proven)
SOURCE_MAP: dict[str, str] = {
    "ledger": "Master Ledger",
    "blueprint": "Blueprint",
    "audit": "Audit",
    "threat": "Threat Model",
    "kun": "KUN Constraint System",
    "kun-appb": "KUN Implementation Brief",
    "proof": "Proof System ADR",
    "pq": "PQ Verification",
    "wire-format": "Wire Format",
    "cbom": "CBOM",
    "contract": "Interface Contract",
    "ask-contract": "ASK Contract",
    "quality-gate": "Quality Gate",
    "models": "Model Assignment",
    "model-prompts": "Model Prompts",
    "handoff": "Handoff",
    "resume-format": "Resume Format",
    # The approved-answers loader prefixes every uid with the file stem.
    # 2026-11-15: these five keys were "wali", "noorish", "qa-wali" and
    # "qa-noorish" (and protocol-contacts was missing), so 48 of 710 stored
    # chunks could not be cited and eval.sh aborted on the first one.
    "wali-ahmad": "Wali Ahmad dossier",
    "noorish-sabah": "Noorish Sabah dossier",
    "qa-bank-wali": "QA Bank (Wali)",
    "qa-bank-noorish": "QA Bank (Noorish)",
    "protocol-contacts": "Protocol contacts dossier",
    "supply-chain-2027": "Supply Chain 2027 dossier",
    "machine-economy-2027": "Machine Economy 2027 dossier",
    "pqc-market-2027": "PQC Market 2027 dossier",
    "zkml-landscape-2027": "ZKML Landscape 2027 dossier",
    "bigtech-verification": "Bigtech Verification dossier",
    "institutes-2027": "Institutes 2027 dossier",
    "islamic-commerce-2027": "Islamic Commerce 2027 dossier",
    "bitcoin-anchors-2027": "Bitcoin Anchors 2027 dossier",
    "regulatory-2027": "Regulatory 2027 dossier",
    "western-markets-2027": "Western Markets 2027 dossier",
    "pakistan-market-2026": "Pakistan Market 2026 dossier",
    "middle-east-2027": "Middle East 2027 dossier",
    "live-feed-sources": "Live Feed Sources registry",
    "domain-glossary-2027": "Domain Glossary 2027",
    "scientific-canon-2027": "Scientific Canon 2027",
    "kun-equation-2027": "KUN Equation 2027 dossier",
    # competitor dossiers (file 7's nine, stem-loaded)
    "catena-labs": "Catena Labs dossier",
    "natural": "Natural dossier",
    "causa-prima": "Causa Prima dossier",
    "mintive": "Mintive dossier",
    "ultra": "Ultra dossier",
    "beltic": "Beltic dossier",
    "asymptote": "Asymptote dossier",
    "t54": "T54 dossier",
    "skyfire": "Skyfire dossier",
}


class CiteError(RuntimeError):
    """Citation resolution refused; names the uid and the rule."""


def _split_part(uid: str) -> tuple[str, str]:
    """Peel a trailing ':pN' part suffix (chunk sub-split)."""
    match = re.search(r":p\d+$", uid)
    if match:
        return uid[:match.start()], match.group(0)
    return uid, ""


def _resolve_bare(uid: str) -> str | None:
    """The two bare families: deck slide-N; ledger entry ids."""
    slide = _SLIDE_ID.match(uid)
    if slide:
        return f"Deck, Slide {slide.group(1)}"
    if _ENTRY_ID.match(uid):
        return f"Master Ledger, {uid.split(':')[0]}"
    return None


def _resolve_namespaced(uid: str) -> str:
    prefix, separator, locator = uid.partition(":")
    if not separator or not locator.strip():
        raise CiteError(
            f"resolve_citation: uid {uid!r} has a prefix but no "
            "locator - a citation needs both")
    source = SOURCE_MAP.get(prefix)
    if source is None:
        raise CiteError(
            f"resolve_citation: uid prefix {prefix!r} is not a known "
            f"source (uid {uid!r}) - refusing a garbage citation; if "
            "this is a new loader, extend SOURCE_MAP deliberately")
    if locator == "preamble":
        return f"{source}, front matter"
    if prefix == "ledger" and _ENTRY_ID.match(locator):
        return f"{source}, {locator}"
    return f"{source}, section {locator}"


def resolve_citation(uid: str) -> str:
    """A uid or a prompt-block id -> its display string.

    Examples: 'slide-5' -> 'Deck, Slide 5'; '[3] ledger:D118' ->
    'Master Ledger, D118'; 'supply-chain-2027:3:p2' ->
    'Supply Chain 2027 dossier, section 3 (part 2)'.
    """
    label = "resolve_citation"
    if not isinstance(uid, str):
        raise CiteError(f"{label}: uid must be a str, got "
                         f"{type(uid).__name__}")
    text = uid.strip()
    if not text:
        raise CiteError(f"{label}: empty uid - refusing an empty "
                        "citation")
    block = _BLOCK_ID.match(text)
    if block:
        text = block.group(2).strip()
    base, part = _split_part(text)
    if ":" in base:
        display = _resolve_namespaced(base)
    else:
        bare = _resolve_bare(base)
        if bare is None:
            raise CiteError(
                f"{label}: uid {base!r} carries no known prefix and "
                "is not a deck slide or ledger entry id - refusing "
                "a garbage citation")
        display = bare
    if part:
        number = part[2:]
        display = f"{display} (part {number})"
    return display