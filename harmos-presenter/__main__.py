"""Stdlib launcher for the presenter.

Usage, from the repo root:

    python3 harmos-presenter serve --store <store.sqlite>

This file binds the harmos-presenter directory to the package name
harmos_presenter (see __init__.py), assembles the per-ask pipeline from
the committed modules, and serves api/app.py on the host and port named
by the HARMOS_PRESENTER_HOST and HARMOS_PRESENTER_PORT slots.

Rules this launcher keeps:
  · Zero-dependency law: stdlib only.
  · settings.load() is the only source of host, port, gateway and
    models. The command line carries only the store path, which settings
    has no slot for (corpus/store.py documents that). No default is
    invented.
  · The store must already exist. This launcher never creates one; run
    scripts/ingest_all.sh first. Serving an empty store would answer
    every question with the no-citation reply and look healthy.
  · No module's behaviour changes. app.serve() still refuses any host
    other than 127.0.0.1, and the voice routes stay flag-gated inside
    app.py.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
import threading
from pathlib import Path

PACKAGE = "harmos_presenter"
PKG_DIR = Path(__file__).resolve().parent


def bind_package() -> None:
    """Register PKG_DIR as the package harmos_presenter. Idempotent.

    Running `python3 harmos-presenter` puts PKG_DIR itself on sys.path,
    which would make api, answer and the rest importable as top-level
    packages, a second copy of each module under the wrong name. PKG_DIR
    is removed from sys.path so the only route to these modules is
    harmos_presenter.*.
    """
    sys.path[:] = [p for p in sys.path
                   if Path(p or ".").resolve() != PKG_DIR]
    if PACKAGE in sys.modules:
        return
    spec = importlib.util.spec_from_file_location(
        PACKAGE, PKG_DIR / "__init__.py",
        submodule_search_locations=[str(PKG_DIR)])
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot bind {PKG_DIR} as {PACKAGE}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[PACKAGE] = module
    spec.loader.exec_module(module)


def _voice_callables(settings):
    """The speech callables behind /speak and /transcribe; both refuse by name."""
    import tempfile
    from harmos_presenter.api.app import AppError
    from harmos_presenter.voice.asr import AsrError, faster_whisper_engine, transcribe_file
    from harmos_presenter.voice.tts import TtsError, speak as tts_speak

    def transcribe_fn(wav: bytes) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "utterance.wav"
            clip.write_bytes(wav)
            try:
                segs = transcribe_file(clip, model_id=settings.asr_model,
                                       engine_fn=faster_whisper_engine)
            except AsrError as exc:
                raise AppError(str(exc)) from exc
        return {"segments": [{"start_ms": s.start_ms, "end_ms": s.end_ms, "text": s.text}
                             for s in segs],
                "text": " ".join(s.text for s in segs)}

    def speak_fn(text: str) -> bytes:
        # Consent is the gate: anything but CONSENTED is refused inside tts.speak.
        try:
            return tts_speak(
                text, model=settings.tts_model, base_url=settings.tts_base_url,
                api_key_env=settings.tts_key_env,
                consent="CONSENTED" if settings.voice_clone_consent else "",
                clip_path=settings.voice_clip_path)
        except TtsError as exc:
            raise AppError(str(exc)) from exc

    return speak_fn, transcribe_fn


def cmd_serve(store: Path) -> int:
    """Assemble the real pipeline and serve until interrupted."""
    from harmos_presenter.answer.cite import resolve_citation
    from harmos_presenter.answer.generate import (discover_context_tokens,
                                                  generate_answer)
    from harmos_presenter.answer.guards import check_answer
    from harmos_presenter.api.app import build_pipeline, serve
    from harmos_presenter.config.settings import load
    from harmos_presenter.corpus.store import open_store
    from harmos_presenter.retrieve.search import hybrid_search
    from harmos_presenter.router.intent import classify_intent

    if not store.is_file():
        print(f"serve: store {store} does not exist - run "
              "scripts/ingest_all.sh first; this launcher never "
              "creates a store", file=sys.stderr)
        return 2

    settings = load()
    conn = open_store(store)
    context_tokens = discover_context_tokens(settings.gateway_base_url,
                                             settings.chat_model)

    db_lock = threading.Lock()

    def search_fn(question, tier):
        with db_lock:
            return hybrid_search(conn, question,
                                 base_url=settings.gateway_base_url,
                                 embed_model=settings.embed_model,
                                 rerank_model=settings.rerank_model,
                                 tier=tier)

    def generate_fn(question, results, *, modality=None,
                    asker_name=None):
        return generate_answer(question, results,
                               base_url=settings.gateway_base_url,
                               model=settings.chat_model,
                               modality=modality,
                               asker_name=asker_name,
                               context_tokens=context_tokens)

    def intent_fn(question):
        return classify_intent(question,
                               base_url=settings.gateway_base_url,
                               model=settings.intent_model)

    pipeline = build_pipeline(search_fn=search_fn,
                              generate_fn=generate_fn,
                              intent_fn=intent_fn,
                              guard_fn=check_answer,
                              cite_fn=resolve_citation,
                              names={})
    speak_fn, transcribe_fn = _voice_callables(settings)

    print(f"serve: http://{settings.host}:{settings.port} "
          f"(store {store})", flush=True)
    try:
        serve(pipeline=pipeline, host=settings.host, port=settings.port,
              speak=speak_fn, transcribe=transcribe_fn)
    except KeyboardInterrupt:
        pass
    return 0


RUNNABLE = ("corpus.refresh", "eval.run_eval")


def cmd_run(module: str, rest: list[str]) -> int:
    """Run a committed module's own main() as harmos_presenter.<module>.

    scripts/ingest_all.sh and scripts/eval.sh call this. A bare
    `python3 -m harmos_presenter.<module>` fails with ModuleNotFoundError,
    because no directory on sys.path holds a harmos_presenter package.
    Only the modules in RUNNABLE are accepted; the module's argparse owns
    every argument after the module name.
    """
    import importlib
    if module not in RUNNABLE:
        print(f"run: {module!r} is not runnable; choose from "
              f"{', '.join(RUNNABLE)}", file=sys.stderr)
        return 2
    target = importlib.import_module(f"{PACKAGE}.{module}")
    return int(target.main(rest) or 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="harmos-presenter")
    sub = parser.add_subparsers(dest="command", required=True)
    serve_p = sub.add_parser("serve", help="serve POST /ask and GET /health")
    serve_p.add_argument("--store", type=Path, required=True,
                         help="an existing corpus store (ingest_all.sh)")
    run_p = sub.add_parser("run", help="run corpus.refresh or eval.run_eval")
    run_p.add_argument("module", help=" | ".join(RUNNABLE))
    run_p.add_argument("rest", nargs=argparse.REMAINDER,
                       help="arguments passed to the module's main()")
    args = parser.parse_args(argv)
    bind_package()
    if args.command == "serve":
        return cmd_serve(args.store)
    if args.command == "run":
        return cmd_run(args.module, args.rest)
    return 2


if __name__ == "__main__":
    sys.exit(main())
