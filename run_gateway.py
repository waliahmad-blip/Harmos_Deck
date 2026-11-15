"""
Harmos AI Sovereign Gateway Runner
USPTO Patent #63/915,788
"""
import subprocess
import sys
from pathlib import Path

import uvicorn

BACKEND_DIR = Path(__file__).resolve().parent / "harmos-backend"
SRC_DIR = BACKEND_DIR / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

if __name__ == "__main__":
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        check=True,
    )
    # One source of truth: the same Settings the app reads (ENV, HOST, PORT).
    # 2026-11-15: this read HARMOS_PORT / HARMOS_HOST, which config.py ignores.
    from harmos.config import settings
    port = settings.PORT
    host = settings.HOST
    print(f"Starting Harmos AI Sovereign Gateway on http://{host}:{port} ...")
    uvicorn.run("harmos.main:app", host=host, port=port, log_level="info", reload=False)