"""Presenter model router: one loopback base URL for every local model role.

The presenter's local roles (chat, intent, embed, rerank) share one settings
slot, HARMOS_PRESENTER_GATEWAY_BASE_URL. Ollama serves chat, intent and embed,
but has no rerank route (measured 2026-11-15, Ollama 0.40.15: /rerank,
/v1/rerank, /api/rerank and /api/v1/rerank all 404). The reranker is a
separate runtime, llama.cpp llama-server in --reranking mode
(ops/systemd/harmos-reranker.service).

This router puts both behind one base URL:
    POST /v1/rerank      -> the reranker upstream
    every other request  -> the Ollama upstream

Why not the noorix gateway (decision recorded 2026-11-15, ledger D158):
it requires HMAC on every non-exempt POST (noorix-gateway/security.py:333),
and the presenter is unauthenticated by design. Exempting a path would
weaken a live system's auth; adding a key would need a new presenter
settings slot, and settings.py is founder-only.

Rules this router keeps:
  - Stdlib only (the presenter's zero-dependency law).
  - Loopback only: it refuses to bind anything except 127.0.0.1 or ::1.
  - A transparent proxy: method, path, query, body, status and the
    Content-Type header pass through unchanged. It does not read, cache or
    log request bodies, which carry audience questions.
  - Fail loud: an unreachable upstream is a 502 with a JSON error naming the
    upstream role, never an empty 200.

Usage:
    python3 model_router.py --port 11437 \\
        --ollama http://127.0.0.1:11434 --reranker http://127.0.0.1:8091
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

LOOPBACK = ("127.0.0.1", "::1")
RERANK_PATHS = ("/v1/rerank", "/rerank")
UPSTREAM_TIMEOUT_S = 300.0
_PASS_HEADERS = ("Content-Type", "Accept", "Authorization")


def choose_upstream(path: str, *, ollama: str, reranker: str) -> tuple[str, str]:
    """(role, base) for a request path. Pure; the routing table as data."""
    route = urlsplit(path).path.rstrip("/") or "/"
    if route in RERANK_PATHS:
        return "reranker", reranker
    return "ollama", ollama


def _validate_upstream(label: str, url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError(f"{label} upstream must be a loopback http URL, got {url!r}")
    return url.rstrip("/")


def make_handler(*, ollama: str, reranker: str):
    """The request handler class, closed over the two upstreams."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # no bodies, no queries in logs
            sys.stderr.write(f"model_router {self.command} "
                             f"{urlsplit(self.path).path} {args[1] if len(args) > 1 else ''}\n")

        def _forward(self):
            role, base = choose_upstream(self.path, ollama=ollama, reranker=reranker)
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None
            headers = {h: self.headers[h] for h in _PASS_HEADERS if self.headers.get(h)}
            request = urllib.request.Request(base + self.path, data=body,
                                             method=self.command, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=UPSTREAM_TIMEOUT_S) as resp:
                    self._reply(resp.status, resp.headers.get("Content-Type"), resp.read())
            except urllib.error.HTTPError as exc:
                self._reply(exc.code, exc.headers.get("Content-Type"), exc.read())
            except (urllib.error.URLError, OSError) as exc:
                self._reply(502, "application/json", json.dumps(
                    {"error": f"model_router: {role} upstream unreachable: "
                              f"{type(exc).__name__}: {exc}"}).encode("utf-8"))

        def _reply(self, status: int, content_type: str | None, payload: bytes):
            self.send_response(status)
            self.send_header("Content-Type", content_type or "application/octet-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_DELETE = do_HEAD = _forward

    return Handler


class _V6Server(ThreadingHTTPServer):
    import socket as _socket
    address_family = _socket.AF_INET6


def serve(*, host: str, port: int, ollama: str, reranker: str) -> None:
    if host not in LOOPBACK:
        raise SystemExit(f"model_router: host {host!r} refused - loopback only "
                         f"({', '.join(LOOPBACK)})")
    handler = make_handler(ollama=_validate_upstream("ollama", ollama),
                           reranker=_validate_upstream("reranker", reranker))
    server_cls = _V6Server if ":" in host else ThreadingHTTPServer
    with server_cls((host, port), handler) as httpd:
        httpd.daemon_threads = True
        print(f"model_router: http://{host}:{port} -> ollama {ollama}, "
              f"reranker {reranker}", flush=True)
        httpd.serve_forever()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="model_router")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--ollama", required=True)
    parser.add_argument("--reranker", required=True)
    args = parser.parse_args(argv)
    try:
        serve(host=args.host, port=args.port, ollama=args.ollama, reranker=args.reranker)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
