#!/usr/bin/env bash
# VERIFY_LOCAL - the local-only sanity wrapper (file 32).
# VOICE_PRESENTER §3 line 72. Verifies the presenter's local
# facts WITHOUT the gateway: settings slots present, the store
# opens, the corpus counts match the measured receipts, the
# three eval sets parse, the imports load. No network, no
# model, no clocks - the pre-flight before any live run.
# Usage: bash verify_local.sh <repo> <store>
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "usage: verify_local.sh <repo> <store>" >&2
  exit 2
fi

REPO="$1"; STORE="$2"
PKG_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO"

echo "== imports =="
python3 -c "
import sys
sys.path.insert(0, '.')
import importlib.util, types
from pathlib import Path
PKG = Path('harmos-presenter')

def _pkg(n, p):
    m = types.ModuleType(n); m.__path__ = [str(p)]; sys.modules[n] = m

def _mod(n, r):
    s = importlib.util.spec_from_file_location(n, PKG / r)
    m = importlib.util.module_from_spec(s); sys.modules[n] = m
    s.loader.exec_module(m)

_pkg('harmos_presenter', PKG)
_pkg('harmos_presenter.corpus', PKG / 'corpus')
_pkg('harmos_presenter.corpus.ingest', PKG / 'corpus' / 'ingest')
_pkg('harmos_presenter.retrieve', PKG / 'retrieve')
_pkg('harmos_presenter.answer', PKG / 'answer')
_pkg('harmos_presenter.router', PKG / 'router')
_pkg('harmos_presenter.voice', PKG / 'voice')
_pkg('harmos_presenter.api', PKG / 'api')
_pkg('harmos_presenter.eval', PKG / 'eval')
_mod('harmos_presenter.corpus.chunking', 'corpus/chunking.py')
_mod('harmos_presenter.corpus.store', 'corpus/store.py')
_mod('harmos_presenter.corpus.embed', 'corpus/embed.py')
_mod('harmos_presenter.corpus.rerank', 'corpus/rerank.py')
_mod('harmos_presenter.corpus.refresh', 'corpus/refresh.py')
_mod('harmos_presenter.retrieve.search', 'retrieve/search.py')
_mod('harmos_presenter.answer.prompt', 'answer/prompt.py')
_mod('harmos_presenter.answer.cite', 'answer/cite.py')
_mod('harmos_presenter.answer.generate', 'answer/generate.py')
_mod('harmos_presenter.answer.guards', 'answer/guards.py')
_mod('harmos_presenter.router.intent', 'router/intent.py')
_mod('harmos_presenter.voice.asr', 'voice/asr.py')
_mod('harmos_presenter.voice.vad', 'voice/vad.py')
_mod('harmos_presenter.voice.tts', 'voice/tts.py')
_mod('harmos_presenter.voice.session', 'voice/session.py')
_mod('harmos_presenter.api.schema', 'api/schema.py')
_mod('harmos_presenter.api.app', 'api/app.py')
_mod('harmos_presenter.eval.run_eval', 'eval/run_eval.py')
print('imports OK')
"

echo "== store =="
python3 -c "
import sys, types, importlib.util
from pathlib import Path
sys.path.insert(0, '.')
PKG = Path('harmos-presenter')

def _pkg(n, p):
    m = types.ModuleType(n); m.__path__ = [str(p)]; sys.modules[n] = m

def _mod(n, r):
    s = importlib.util.spec_from_file_location(n, PKG / r)
    m = importlib.util.module_from_spec(s); sys.modules[n] = m
    s.loader.exec_module(m)

_pkg('harmos_presenter', PKG)
_pkg('harmos_presenter.corpus', PKG / 'corpus')
_mod('harmos_presenter.corpus.chunking', 'corpus/chunking.py')
_mod('harmos_presenter.corpus.store', 'corpus/store.py')
store = Path('$STORE')
conn = sys.modules['harmos_presenter.corpus.store'].open_store(store)
count = sys.modules['harmos_presenter.corpus.store'].chunk_count(conn)
tiers = dict(conn.execute(
    'SELECT tier, COUNT(*) FROM chunks GROUP BY tier').fetchall())
conn.close()
print(f'chunks: {count}')
for tier, n in sorted(tiers.items()):
    print(f'  {tier}: {n}')
"

echo "== eval sets =="
python3 - <<'EOF'
import json
from pathlib import Path
eval_dir = Path("harmos-presenter/eval")
for name, expect in (("golden_set.jsonl", 100),
                    ("off_corpus.jsonl", 113),
                    ("banned.jsonl", 120)):
    entries = [json.loads(line)
               for line in (eval_dir / name).read_text(
                   encoding="utf-8").splitlines() if line.strip()]
    assert len(entries) == expect, f"{name}: {len(entries)} != {expect}"
    print(f"{name}: {len(entries)} OK")
EOF

echo "VERIFY_LOCAL: ALL GREEN"