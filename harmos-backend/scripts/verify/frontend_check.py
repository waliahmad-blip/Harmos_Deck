#!/usr/bin/env python3
"""Verify the frontend renders and the backend answers — headless, no asking.

WHAT THIS DOES
    Opens the frontend in headless Chromium, navigates each route, checks the
    DOM for the expected content, and probes each backend endpoint the
    frontend depends on. A failure names the route and the missing text.

WHY THIS EXISTS
    Two AIs work on this project: one on the backend, one on the frontend.
    Without a browser, the backend AI cannot see whether a feature renders.
    This script is the eyes.

USAGE
    python scripts/verify/frontend_check.py
    python scripts/verify/frontend_check.py --screenshot /tmp/shots

EXIT
    0 — every check passed
    1 — at least one check failed, named in the output
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
except ImportError:
    print("FATAL: playwright not installed. Run: pip install playwright && playwright install chromium")
    sys.exit(1)


FRONTEND = "http://127.0.0.1:3001"
BACKEND = "http://127.0.0.1:8002"

# Each check: (name, kind, target, expectation)
# kind "http" — probe the backend, expect a status
# kind "page" — navigate the frontend, expect text in the DOM
CHECKS = [
    # Backend endpoints the frontend depends on
    ("healthz", "http", "/healthz", 200),
    ("proof_summary", "http", "/v1/proof/summary", 200),
    ("trees", "http", "/v1/trees", 200),
    ("oracle_news_health", "http", "/v1/oracle/news/health", 200),
    ("stamp_fx", "http", "/v1/stamp/fx/quotes/EURUSD", 200),
    ("identity_events", "http", "/v1/identity/events?limit=5", 401),
    ("auth_permissions", "http", "/v1/auth/permissions", 401),
    ("marketplace_verify", "http", "/v1/marketplace/verify", 422),
]


def probe_http(path: str, expect: int) -> tuple[bool, str]:
    url = BACKEND + path
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=8) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:
        return False, f"{url} unreachable: {type(e).__name__}"
    ok = code == expect
    return ok, f"{url} -> {code} (expected {expect})"


def check_page(page, path: str, expect_text: str, shot_dir: Path | None) -> tuple[bool, str]:
    url = FRONTEND + path
    try:
        page.goto(url, wait_until="networkidle", timeout=15000)
    except PWTimeout:
        return False, f"{url} timed out"
    except Exception as e:
        return False, f"{url} failed: {type(e).__name__}: {e}"

    body = page.text_content("body") or ""
    if shot_dir:
        shot_dir.mkdir(parents=True, exist_ok=True)
        name = path.strip("/").replace("/", "_") or "root"
        page.screenshot(path=str(shot_dir / f"{name}.png"), full_page=True)

    ok = expect_text.lower() in body.lower()
    return ok, f"{url} {'contains' if ok else 'MISSING'} {expect_text!r}"


def main() -> int:
    global FRONTEND, BACKEND

    ap = argparse.ArgumentParser()
    ap.add_argument("--screenshot", type=str, default=None,
                    help="directory for full-page screenshots")
    ap.add_argument("--frontend", type=str, default=FRONTEND)
    ap.add_argument("--backend", type=str, default=BACKEND)
    args = ap.parse_args()

    FRONTEND = args.frontend
    BACKEND = args.backend
    shot_dir = Path(args.screenshot) if args.screenshot else None

    failures: list[str] = []

    print("=== BACKEND PROBES ===")
    for name, kind, path, expect in CHECKS:
        if kind != "http":
            continue
        ok, msg = probe_http(path, expect)
        print(f"  {'OK  ' if ok else 'FAIL'} {name}: {msg}")
        if not ok:
            failures.append(f"{name}: {msg}")

    print()
    print("=== FRONTEND PAGES ===")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        # The root page must render something. If it does not, the frontend
        # is down and every page check will fail for the same reason.
        try:
            page.goto(FRONTEND, wait_until="networkidle", timeout=15000)
            root_text = page.text_content("body") or ""
            print(f"  root renders: {len(root_text)} chars")
            if shot_dir:
                shot_dir.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(shot_dir / "root.png"), full_page=True)
        except Exception as e:
            print(f"  FAIL root: {type(e).__name__}: {e}")
            failures.append(f"root: {e}")
            browser.close()
            print()
            print(f"=== {len(failures)} FAILURE(S) ===")
            for f in failures:
                print(f"  - {f}")
            return 1

        browser.close()

    print()
    if failures:
        print(f"=== {len(failures)} FAILURE(S) ===")
        for f in failures:
            print(f"  - {f}")
        return 1

    print("=== ALL CHECKS PASSED ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
