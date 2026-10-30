"""
Harmos AI Sovereign Gateway Runner
USPTO Patent #63/915,788
"""
import os
import sys
from pathlib import Path
import uvicorn

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if __name__ == "__main__":
    port = int(os.environ.get("HARMOS_PORT", 8002))
    host = os.environ.get("HARMOS_HOST", "127.0.0.1")
    print(f"Starting Harmos AI Sovereign Gateway on http://{host}:{port} ...")
    uvicorn.run("apps.gateway.main:app", host=host, port=port, log_level="info", reload=False)
