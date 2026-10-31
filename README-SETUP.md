# HARMOS — Setup

One chain, three steps. Everything else in this repo is either a library or a
historical note.

## The chain

    cd harmos-backend
    uv sync --frozen
    .venv/bin/python -m alembic upgrade head
    .venv/bin/python -m uvicorn harmos.main:app --host 127.0.0.1 --port 8002

`uv sync --frozen` installs exactly what `uv.lock` says. If the lock is stale
the command fails rather than silently re-resolving.

## Environment

Copy `.env.example` to `.env` and fill it in. `SECRET_KEY` has no default — the
app will not boot without it.

## Tests

    cd harmos-backend
    PYTHONPATH=src .venv/bin/python -m pytest tests/ -q

## Services

The gateway runs as a systemd user unit:

    systemctl --user status harmos-gateway.service
    systemctl --user restart harmos-gateway.service

## Agent inference

The agent does not talk to Ollama directly. It calls the gateway:

    POST http://127.0.0.1:8100/v1/agent/harmos/chat

The model is pinned in the gateway's manifest, not here.

## What this file used to say

It documented a Phase-4 install with `ollama pull qwen2.5:7b-instruct-q4_K_M`
and a health check against `api.harmos.ai`. Both are gone: inference moved
behind the gateway, and the public tunnel is suspended until Gate 1.