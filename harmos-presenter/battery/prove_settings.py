"""PROOF BATTERY - config/settings.py (Task 2: the D122 decomposition).

The byte-identical law is Addition 3's: the fail-closed output, the
slot-naming order, the TTS key existence check, and the language
validation must be IDENTICAL to the pre-refactor build - proven by
the caller's before/after diff (empty) plus this battery's behavior
assertions. Exit 0 only on all-green.

Usage: python3 prove_settings.py
"""
from __future__ import annotations

import ast
import importlib.util
import os
import sys
import types
from pathlib import Path

REPO = Path("/data/Omen/AI_Projects/Harmos AI")
PKG = REPO / "harmos-presenter"
SETTINGS = PKG / "config" / "settings.py"

_results = []


def check(name, ok, detail=""):
    _results.append((bool(ok), name))
    print(("PASS " if ok else "FAIL ") + name
          + (f" - {detail}" if detail and not ok else ""))
    return bool(ok)


_pkg = types.ModuleType("config_pkg")
_pkg.__path__ = [str(PKG / "config")]
sys.modules["config_pkg"] = _pkg
spec = importlib.util.spec_from_file_location("config_settings",
                                             SETTINGS)
mod = importlib.util.module_from_spec(spec)
sys.modules["config_settings"] = mod
spec.loader.exec_module(mod)

load = mod.load
SettingsError = mod.SettingsError

SAVED_ENV = dict(os.environ)


def scrub():
    for key in [k for k in os.environ if k.startswith("HARMOS_PRESENTER_")]:
        os.environ.pop(key, None)


def restore():
    os.environ.clear()
    os.environ.update(SAVED_ENV)


def try_load():
    try:
        load()
    except SettingsError as exc:
        return str(exc)
    return None


# A1: all-unset fail-closed, every slot named, exact order
scrub()
msg = try_load()
restore()
lines = msg.split("\n") if msg else []
first_entries = [ln.split(" — ")[0].strip("  -") for ln in lines[1:14]
                 if " — " in ln]
check("A1 all-unset: refuses, names every slot, refusal header exact",
      msg is not None
      and lines[0] == "HARMOS presenter refuses to start. "
      "Fix every slot below:"
      and "HARMOS_PRESENTER_GATEWAY_BASE_URL" in first_entries[0]
      and "HARMOS_PRESENTER_CHAT_MODEL" in first_entries[1]
      and "HARMOS_PRESENTER_INTENT_MODEL" in first_entries[2],
      f"header={lines[0]!r} first3={first_entries[:3]}")
check("A1b every missing slot named (13 text + 4 path + consent = 18+)",
      len(lines) >= 19, f"got {len(lines)} lines")

# A2: the TTS key existence gate
scrub()
os.environ["HARMOS_PRESENTER_TTS_KEY_ENV"] = "HARMOS_TEST_UNSET_KEY"
msg = try_load()
restore()
check("A2 the named TTS key, unset -> named in the refusal",
      msg is not None
      and "TTS key slot names $HARMOS_TEST_UNSET_KEY" in msg,
      "the key-existence message missing")

# A3: the language validation gate
scrub()
os.environ["HARMOS_PRESENTER_DEFAULT_LANGUAGE"] = "fr"
os.environ["HARMOS_PRESENTER_SUPPORTED_LANGUAGES"] = "en,ur"
msg = try_load()
restore()
check("A3 default not in supported -> the language message",
      msg is not None and "DEFAULT_LANGUAGE 'fr' is not in "
      "SUPPORTED_LANGUAGES 'en,ur'" in msg)

# A4: port and host gates
scrub()
os.environ["HARMOS_PRESENTER_PORT"] = "not-a-port"
os.environ["HARMOS_PRESENTER_HOST"] = "0.0.0.0"
msg = try_load()
restore()
check("A4 a non-digit port and a non-loopback host both refused",
      msg is not None and "PORT — a TCP port number" in msg
      and "Loopback only, unless" in msg)

# A5: the full valid load
scrub()
tmp = Path("/tmp/settings_probe")
tmp.mkdir(exist_ok=True)
os.environ.update({
    "HARMOS_PRESENTER_GATEWAY_BASE_URL": "http://127.0.0.1:9/v1",
    "HARMOS_PRESENTER_CHAT_MODEL": "judge",
    "HARMOS_PRESENTER_INTENT_MODEL": "router",
    "HARMOS_PRESENTER_EMBED_MODEL": "embed",
    "HARMOS_PRESENTER_RERANK_MODEL": "rerank",
    "HARMOS_PRESENTER_ASR_MODEL": "whisper",
    "HARMOS_PRESENTER_TTS_BASE_URL": "https://fish-audio.example",
    "HARMOS_PRESENTER_TTS_MODEL": "fish",
    "HARMOS_PRESENTER_TTS_KEY_ENV": "HARMOS_TEST_SET_KEY",
    "HARMOS_PRESENTER_VOICE_CLONE_CONSENT": "CONSENTED",
    "HARMOS_PRESENTER_VOICE_CLIP_PATH": str(tmp / "owner.wav.mp3"),
    "HARMOS_PRESENTER_CORPUS_DIR": str(tmp),
    "HARMOS_PRESENTER_DOSSIERS_DIR": str(tmp),
    "HARMOS_PRESENTER_LEDGER_PATH": str(tmp / "ledger.md"),
    "HARMOS_PRESENTER_HOST": "127.0.0.1",
    "HARMOS_PRESENTER_PORT": "8080",
    "HARMOS_PRESENTER_DEFAULT_LANGUAGE": "en",
    "HARMOS_PRESENTER_SUPPORTED_LANGUAGES": "en",
    "HARMOS_TEST_SET_KEY": "not-a-real-key",
})
(tmp / "owner.wav.mp3").write_bytes(b"clip")
(tmp / "ledger.md").write_text("ledger", encoding="utf-8")
settings = load()
check("A5 the full valid env loads: every field carried",
      settings.host == "127.0.0.1" and settings.port == 8080
      and settings.voice_clone_consent is True
      and settings.supported_languages == ("en",)
      and settings.tts_api_key == "not-a-real-key")
restore()

# A6: the remote host WITH the token loads
scrub()
os.environ.update({
    "HARMOS_PRESENTER_HOST": "0.0.0.0",
    "HARMOS_PRESENTER_ALLOW_REMOTE": "I-UNDERSTAND-THE-RISK",
    "HARMOS_PRESENTER_TTS_KEY_ENV": "HARMOS_TEST_SET_KEY",
    "HARMOS_TEST_SET_KEY": "x",
})
os.environ["HARMOS_PRESENTER_PORT"] = "8080"
try:
    msg = try_load()
    host_ok = "Loopback only" not in (msg or "")
finally:
    restore()
check("A6 the risk-token host path: no loopback refusal when the "
      "literal token travels", host_ok)

# B1: the D122 proof - the five lengths + tree-wide zero
tree = ast.parse(SETTINGS.read_text(encoding="utf-8"))
lengths = {n.name: n.end_lineno - n.lineno + 1
           for n in ast.walk(tree)
           if isinstance(n, ast.FunctionDef)}
print(f"[obs] lengths={sorted(lengths.items(), key=lambda kv: -kv[1])[:6]}")
check("B1 load <= 25 lines", lengths.get("load", 999) <= 25,
      f"load={lengths.get('load')}")
check("B2 _read_text_slots <= 40", lengths.get("_read_text_slots", 999) <= 40)
check("B3 _read_path_slots <= 40", lengths.get("_read_path_slots", 999) <= 40)
check("B4 _read_gate_slots <= 40", lengths.get("_read_gate_slots", 999) <= 40)
check("B5 _build_settings <= 40", lengths.get("_build_settings", 999) <= 40)

over80 = []
for path in sorted(PKG.rglob("*.py")):
    if ".venv" in path.parts:
        continue
    t = ast.parse(path.read_text(encoding="utf-8"))
    for n in ast.walk(t):
        if isinstance(n, ast.FunctionDef) \
                and n.end_lineno - n.lineno + 1 > 80:
            over80.append(f"{path}:{n.lineno}:{n.name}")
check("B6 the whole presenter tree: zero functions over 80",
      not over80, f"offenders: {over80[:5]}")

passed = sum(1 for ok, _ in _results if ok)
total = len(_results)
print(f"\nBATTERY: {passed}/{total} "
      + ("PASS - gate open for the commit" if passed == total
         else "FAIL - paste this output back; nothing commits"))
sys.exit(0 if passed == total else 1)