// FRI fold round — the 80% hot path (K4).
// Field: FP = 3*2^30 + 1 (the FRI field, NOT KoalaBear).
// One thread per pair: out[i] = (f(x)+f(-x))/2 + alpha*(f(x)-f(-x))/(2x).
#include <cuda_runtime.h>
#include <stdint.h>

#define FP 3221225473ULL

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
__device__ __forceinline__ uint32_t fp_pow(uint32_t base, uint64_t exp) {
    uint64_t r = 1, b = base;
    while (exp > 0) {
        if (exp & 1) r = (r * b) % FP;
        b = (b * b) % FP;
        exp >>= 1;
    }
    return (uint32_t)r;
}
__device__ __forceinline__ uint32_t fp_inv(uint32_t a) {
    return fp_pow(a, FP - 2);
}

__global__ void fri_fold_kernel(
    const uint32_t* __restrict__ evals,
    const uint32_t* __restrict__ domain,
    uint32_t alpha,
    uint32_t* __restrict__ out,
    int half
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= half) return;
    uint32_t v1 = evals[i];
    uint32_t v2 = evals[i + half];
    uint32_t x  = domain[i];
    uint32_t inv2 = fp_inv(2);
    uint32_t s = fp_add(v1, v2);
    uint32_t d = fp_sub(v1, v2);
    uint32_t inv2x = fp_inv(fp_mul(2, x));
    out[i] = fp_add(fp_mul(s, inv2), fp_mul(alpha, fp_mul(d, inv2x)));
}

extern "C" int fri_fold_round(
    const uint32_t* evals, const uint32_t* domain,
    uint32_t alpha, uint32_t* out, int n0
) {
    int half = n0 / 2;
    uint32_t *d_evals, *d_domain, *d_out;
    cudaMalloc(&d_evals, n0 * sizeof(uint32_t));
    cudaMalloc(&d_domain, n0 * sizeof(uint32_t));
    cudaMalloc(&d_out, half * sizeof(uint32_t));
    cudaMemcpy(d_evals, evals, n0 * sizeof(uint32_t), cudaMemcpyHostToDevice);
    cudaMemcpy(d_domain, domain, n0 * sizeof(uint32_t), cudaMemcpyHostToDevice);
    int threads = 256;
    int blocks = (half + threads - 1) / threads;
    fri_fold_kernel<<<blocks, threads>>>(d_evals, d_domain, alpha, d_out, half);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) {
        cudaFree(d_evals); cudaFree(d_domain); cudaFree(d_out);
        return (int)err;
    }
    cudaMemcpy(out, d_out, half * sizeof(uint32_t), cudaMemcpyDeviceToHost);
    cudaFree(d_evals); cudaFree(d_domain); cudaFree(d_out);
    return 0;
}
