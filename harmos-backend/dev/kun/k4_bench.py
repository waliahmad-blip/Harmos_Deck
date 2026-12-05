"""K4 benchmark — honest: refuses to claim GPU numbers when CUDA is absent."""
import time, secrets, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))
from harmos.lib.kun import fri, cuda_fri

if not cuda_fri.available():
    print("CUDA extension NOT available — no GPU numbers to report")
    sys.exit(1)

def bench(label, fn, n=20):
    t0 = time.perf_counter()
    for _ in range(n): fn()
    dt = (time.perf_counter() - t0) / n
    print(f"  {label:<40} {dt*1e3:9.3f} ms")
    return dt

print("── FRI fold round (1024 evals) ──")
evals = [secrets.randbelow(fri.FP) for _ in range(1024)]
dom = fri.domain(1024)
alpha = secrets.randbelow(fri.FP)
cpu = bench("CPU", lambda: [fri._fold(evals[i], evals[i+512], dom[i], alpha) for i in range(512)])
gpu = bench("GPU", lambda: cuda_fri.fold_round(evals, dom, alpha))
print(f"  speedup: {cpu/gpu:.1f}x")

print()
print("── Merkle root (1024 leaves) ──")
leaves = [fri.leaf_hash(secrets.randbelow(fri.FP)) for _ in range(1024)]
cpu = bench("CPU", lambda: fri.merkle_root(leaves))
gpu = bench("GPU", lambda: cuda_fri.merkle_root(leaves))
print(f"  speedup: {cpu/gpu:.1f}x")
