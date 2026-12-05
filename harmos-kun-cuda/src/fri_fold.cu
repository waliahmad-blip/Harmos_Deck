// FRI fold round — the 80% hot path (K4).
// Field: FP = 3*2^1^ + 1 (the FRI field, NOT KoalaBear).
//
// HONEST NOTE (first landing, e61c21e): the naive kernel called fp_inv()
// twice per thread — inv2 (a compile-time constant!) and inv2x (depends
// only on the domain, fixed per round). That is 62 modular exponentiations
// per thread, and it made the GPU 3x SLOWER than the CPU at 1024 elements.
// This version precomputes both on the host; the kernel is mult/add only.
#include <cuda_runtime.h>
#include <stdint.h>

#define FP 3221225473ULL
// inv2 = (FP + 1) / 2, precomputed. Never exponentiate a constant.
#define INV2 1610612737U

__device__ __forceinline__ uint32_t fp_add(uint32_t a, uint32_t b) {
    uint64_t s = (uint64_t)a + b;
    return s >= FP ? (uint32_t)(s - FP) : (uint32_t)s;
}
__device__ __forceinline__ uint32_t fp_sub(uint32_t a, uint32_t b) {
    return a >= b ? a - b : (uint32_t)((uint64_t)a + FP - b);
}
__device__ __forceinline__ uint32_t fp_mul(uint32_t a, uint32_t b) {
    return (uint32_t)(((uint64_t)a * b) % FP);
}

// out[i] = (v1+v2)/2 + alpha*(v1-v2)/(2x)
// inv2x[i] = 1/(2*domain[i]), precomputed on the host.
__global__ void fri_fold_kernel(
    const uint32_t* __restrict__ evals,
    const uint32_t* __restrict__ inv2x,
    uint32_t alpha,
    uint32_t* __restrict__ out,
    int half
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= half) return;
    uint32_t v1 = evals[i];
    uint32_t v2 = evals[i + half];
    uint32_t s = fp_add(v1, v2);
    uint32_t d = fp_sub(v1, v2);
    out[i] = fp_add(fp_mul(s, INV2), fp_mul(alpha, fp_mul(d, inv2x[i])));
}

extern "C" int fri_fold_round(
    const uint32_t* evals, const uint32_t* inv2x,
    uint32_t alpha, uint32_t* out, int n0
) {
    int half = n0 / 2;
    uint32_t *d_evals, *d_inv2x, *d_out;
    cudaMalloc(&d_evals, n0 * sizeof(uint32_t));
    cudaMalloc(&d_inv2x, half * sizeof(uint32_t));
    cudaMalloc(&d_out, half * sizeof(uint32_t));
    cudaMemcpy(d_evals, evals, n0 * sizeof(uint32_t), cudaMemcpyHostToDevice);
    cudaMemcpy(d_inv2x, inv2x, half * sizeof(uint32_t), cudaMemcpyHostToDevice);
    int threads = 256;
    int blocks = (half + threads - 1) / threads;
    fri_fold_kernel<<<blocks, threads>>>(d_evals, d_inv2x, alpha, d_out, half);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) {
        cudaFree(d_evals); cudaFree(d_inv2x); cudaFree(d_out);
        return (int)err;
    }
    cudaMemcpy(out, d_out, half * sizeof(uint32_t), cudaMemcpyDeviceToHost);
    cudaFree(d_evals); cudaFree(d_inv2x); cudaFree(d_out);
    return 0;
}
