"""K4 benchmark — honest, multi-size, refuses to claim GPU numbers when absent."""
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

print("── FRI fold round — scaling ──")
for size in (1024, 4096, 16384, 65536):
    evals = [secrets.randbelow(fri.FP) for _ in range(size)]
    dom = fri.domain(size)
    alpha = secrets.randbelow(fri.FP)
    half = size // 2
    cpu = bench(f"CPU size={size}", lambda: [fri._fold(evals[i], evals[i+half], dom[i], alpha) for i in range(half)], n=10)
    gpu = bench(f"GPU size={size}", lambda: cuda_fri.fold_round(evals, dom, alpha), n=10)
    print(f"  speedup: {cpu/gpu:.2f}x")
    print()

print("── Merkle root — scaling ──")
for size in (1024, 4096, 16384):
    leaves = [fri.leaf_hash(secrets.randbelow(fri.FP)) for _ in range(size)]
    cpu = bench(f"CPU size={size}", lambda: fri.merkle_root(leaves), n=10)
    gpu = bench(f"GPU size={size}", lambda: cuda_fri.merkle_root(leaves), n=10)
    print(f"  speedup: {cpu/gpu:.2f}x")
    print()
