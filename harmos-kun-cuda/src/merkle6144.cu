// HARMOS-W6144 in CUDA: 104 lanes, capacity 6144, output 768 bytes (12 squeezes).
#include <cuda_runtime.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>

#define W_LANES 104
#define W_RATE_BYTES 64
#define W_RATE_LANES 8
#define W_ROUNDS 12
#define W_LANE_SHIFT 11
#define W_OUT_BYTES 768

__constant__ uint64_t W_RC[W_ROUNDS] = { 0xca009717f87d8879ULL, 0x6c3247d3eded6346ULL, 0xeab1569b9465d5e7ULL, 0x97bcd714b71ff9f7ULL, 0xff058924c700a2a6ULL, 0x7be2226c616fceddULL, 0x6328ff6ba7dc5b6bULL, 0xeed1f595b0fab6eaULL, 0x558da6f3e4aa5c95ULL, 0xbd6359b5318c6508ULL, 0xf77ab350c0354a54ULL, 0xcff55e7d9df5e166ULL };

__device__ __forceinline__ uint64_t rotl64(uint64_t x, int n) {
    return (x << n) | (x >> (64 - n));
}

__device__ void permute6144(uint64_t* s) {
    for (int r = 0; r < W_ROUNDS; r++) {
        for (int i = 0; i < W_LANES; i += 4) {
            uint64_t a = s[i], b = s[i+1], c = s[i+2], d = s[i+3];
            a += b; d ^= a; d = rotl64(d, 16);
            c += d; b ^= c; b = rotl64(b, 12);
            a += b; d ^= a; d = rotl64(d, 8);
            c += d; b ^= c; b = rotl64(b, 7);
            s[i] = a; s[i+1] = b; s[i+2] = c; s[i+3] = d;
        }
        uint64_t t[W_LANES];
        for (int j = 0; j < W_LANES; j++) t[j] = s[(j + W_LANE_SHIFT) % W_LANES];
        for (int j = 0; j < W_LANES; j++) s[j] = t[j];
        s[0] ^= W_RC[r];
    }
}

__device__ void hash6144_gen(const uint8_t* data, int dlen,
                             const uint8_t* dom, int domlen, uint8_t* out) {
    uint8_t buf[2048];
    int n = 0;
    const char* hid = "HARMOS-W6144-v1";
    for (int i = 0; hid[i]; i++) buf[n++] = (uint8_t)hid[i];
    buf[n++] = 0x00;
    for (int i = 0; i < domlen; i++) buf[n++] = dom[i];
    buf[n++] = 0x00;
    for (int i = 0; i < dlen; i++) buf[n++] = data[i];
    buf[n++] = 0x01;
    while (n % W_RATE_BYTES) buf[n++] = 0x00;
    buf[n - 1] |= 0x80;

    uint64_t s[W_LANES];
    for (int i = 0; i < W_LANES; i++) s[i] = 0;
    for (int off = 0; off < n; off += W_RATE_BYTES) {
        for (int i = 0; i < W_RATE_LANES; i++) {
            uint64_t w = 0;
            for (int j = 7; j >= 0; j--) w = (w << 8) | (uint64_t)buf[off + 8*i + j];
            s[i] ^= w;
        }
        permute6144(s);
    }
    for (int k = 0; k < 12; k++) {
        for (int i = 0; i < W_RATE_LANES; i++) {
            uint64_t v = s[i];
            for (int j = 0; j < 8; j++) { out[k*64 + 8*i + j] = (uint8_t)(v & 0xFF); v >>= 8; }
        }
        permute6144(s);
    }
}

__global__ void hash6144_one_kernel(const uint8_t* data, int dlen,
                                    const uint8_t* dom, int domlen, uint8_t* out) {
    hash6144_gen(data, dlen, dom, domlen, out);
}

extern "C" int cuda_hash6144(const uint8_t* data, int dlen,
                             const uint8_t* dom, int domlen, uint8_t* out) {
    uint8_t *d_d, *d_m, *d_o;
    cudaMalloc(&d_d, (size_t)(dlen > 0 ? dlen : 1));
    cudaMalloc(&d_m, (size_t)(domlen > 0 ? domlen : 1));
    cudaMalloc(&d_o, W_OUT_BYTES);
    if (dlen > 0) cudaMemcpy(d_d, data, (size_t)dlen, cudaMemcpyHostToDevice);
    if (domlen > 0) cudaMemcpy(d_m, dom, (size_t)domlen, cudaMemcpyHostToDevice);
    hash6144_one_kernel<<<1, 1>>>(d_d, dlen, d_m, domlen, d_o);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) { cudaFree(d_d); cudaFree(d_m); cudaFree(d_o); return (int)err; }
    cudaMemcpy(out, d_o, W_OUT_BYTES, cudaMemcpyDeviceToHost);
    cudaFree(d_d); cudaFree(d_m); cudaFree(d_o);
    return 0;
}

// ---- KUN-2000 leaf and node kernels (768-byte children) ----
__global__ void leaf6144_kernel(const uint32_t* values, uint8_t* leaves, int n,
                                const uint8_t* dom, int domlen) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    uint8_t b[25];
    const char* p = "HARMOS-FRI-LEAF-2000";
    for (int j = 0; j < 20; j++) b[j] = (uint8_t)p[j];
    b[20] = 0x00;
    b[21] = (values[i] >> 24) & 0xFF;
    b[22] = (values[i] >> 16) & 0xFF;
    b[23] = (values[i] >> 8) & 0xFF;
    b[24] = values[i] & 0xFF;
    uint8_t out[W_OUT_BYTES];
    hash6144_gen(b, 25, dom, domlen, out);
    for (int j = 0; j < W_OUT_BYTES; j++) leaves[i * W_OUT_BYTES + j] = out[j];
}

__global__ void node6144_kernel(const uint8_t* level_in, uint8_t* level_out, int n,
                                const uint8_t* dom, int domlen) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n / 2) return;
    uint8_t b[21 + 2 * W_OUT_BYTES];
    const char* p = "HARMOS-FRI-NODE-2000";
    for (int j = 0; j < 20; j++) b[j] = (uint8_t)p[j];
    b[20] = 0x00;
    size_t base = (size_t)i * 2 * W_OUT_BYTES;
    for (int j = 0; j < W_OUT_BYTES; j++) b[21 + j] = level_in[base + j];
    for (int j = 0; j < W_OUT_BYTES; j++) b[21 + W_OUT_BYTES + j] = level_in[base + W_OUT_BYTES + j];
    uint8_t out[W_OUT_BYTES];
    hash6144_gen(b, 21 + 2 * W_OUT_BYTES, dom, domlen, out);
    for (int j = 0; j < W_OUT_BYTES; j++) level_out[i * W_OUT_BYTES + j] = out[j];
}

extern "C" int cuda_leaf6144(const uint32_t* values, uint8_t* leaves, int n) {
    const char* dom = "kun/fri/deep/v5-2000";
    int domlen = (int)strlen(dom);
    uint32_t* d_v; uint8_t* d_l; uint8_t* d_dom;
    cudaMalloc(&d_v, (size_t)n * sizeof(uint32_t));
    cudaMalloc(&d_l, (size_t)n * W_OUT_BYTES);
    cudaMalloc(&d_dom, (size_t)domlen);
    cudaMemcpy(d_v, values, (size_t)n * sizeof(uint32_t), cudaMemcpyHostToDevice);
    cudaMemcpy(d_dom, dom, (size_t)domlen, cudaMemcpyHostToDevice);
    int threads = 128, blocks = (n + threads - 1) / threads;
    leaf6144_kernel<<<blocks, threads>>>(d_v, d_l, n, d_dom, domlen);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) { cudaFree(d_v); cudaFree(d_l); cudaFree(d_dom); return (int)err; }
    cudaMemcpy(leaves, d_l, (size_t)n * W_OUT_BYTES, cudaMemcpyDeviceToHost);
    cudaFree(d_v); cudaFree(d_l); cudaFree(d_dom);
    return 0;
}

extern "C" int cuda_root6144(const uint8_t* leaves, int n, uint8_t* root) {
    const char* dom = "kun/fri/deep/v5-2000";
    int domlen = (int)strlen(dom);
    uint8_t *d_a, *d_b, *d_dom;
    cudaMalloc(&d_a, (size_t)n * W_OUT_BYTES);
    cudaMalloc(&d_b, (size_t)n * W_OUT_BYTES);
    cudaMalloc(&d_dom, (size_t)domlen);
    cudaMemcpy(d_a, leaves, (size_t)n * W_OUT_BYTES, cudaMemcpyHostToDevice);
    cudaMemcpy(d_dom, dom, (size_t)domlen, cudaMemcpyHostToDevice);
    int cur = n;
    uint8_t *in = d_a, *out = d_b;
    while (cur > 1) {
        int threads = 128, blocks = (cur/2 + threads - 1) / threads;
        node6144_kernel<<<blocks, threads>>>(in, out, cur, d_dom, domlen);
        cudaError_t err = cudaGetLastError();
        if (err != cudaSuccess) { cudaFree(d_a); cudaFree(d_b); cudaFree(d_dom); return (int)err; }
        uint8_t* tmp = in; in = out; out = tmp;
        cur /= 2;
    }
    cudaMemcpy(root, in, W_OUT_BYTES, cudaMemcpyDeviceToHost);
    cudaFree(d_a); cudaFree(d_b); cudaFree(d_dom);
    return 0;
}
