"""Regenerate scripts/fixtures/rfc6962_vectors.json from the backend's own
epoch implementation. Run with the backend venv python. The vectors must come
from the code that actually commits the tree — a hand-written or stale fixture
is how a SHA-256/SHA-512 divergence hid in this repo undetected."""
import hashlib, json, sys
from pathlib import Path

# Importing another repo's modules must not litter it with bytecode.
sys.dont_write_bytecode = True

BACKEND = Path(__file__).resolve().parents[2] / "harmos-backend" / "src"
sys.path.insert(0, str(BACKEND))
from harmos.lib import epoch  # noqa: E402

digests = [hashlib.sha512(f"harmos-rfc6962-vector-{i}".encode()).hexdigest() for i in range(17)]
vectors = []
for size in range(1, 18):
    # D149: the day tree is a SORTED SET. Tree order is the sorted digest order,
    # not the order digests were handed in. Index is a position in that order.
    leaves = sorted(digests[:size])
    root = epoch.epoch_root(leaves)
    for index in range(size):
        vectors.append({
            "digest": leaves[index],
            "index": index,
            "size": size,
            "path": epoch.inclusion_path(leaves, leaves[index]),
            "root": root,
        })
out = Path(__file__).resolve().parent / "fixtures" / "rfc6962_vectors.json"
out.write_text(json.dumps(vectors, indent=1) + "\n")
print(f"wrote {len(vectors)} vectors, sizes 1..17, digest {len(digests[0])//2} bytes, root {len(vectors[0]['root'])//2} bytes")
