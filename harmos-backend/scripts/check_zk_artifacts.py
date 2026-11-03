"""Gate check: committed ZK artefacts are present and self-consistent."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
MANIFEST = ARTIFACTS / "manifest.json"
VK = ARTIFACTS / "vk.key"
PROOF = ARTIFACTS / "proof.json"


def main() -> int:
    if not MANIFEST.exists():
        print("manifest missing")
        return 1
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("post_quantum") is not False:
        print("manifest must declare post_quantum false")
        return 1
    if not VK.exists():
        print("vk.key missing")
        return 1
    digest = hashlib.sha256(VK.read_bytes()).hexdigest()
    if digest != manifest.get("vk_sha256"):
        print("vk hash mismatch: " + digest)
        return 1
    if not PROOF.exists():
        print("example proof missing")
        return 1
    print("zk artefacts ok: vk " + digest[:16] + ", proof present")
    return 0


sys.exit(main())
