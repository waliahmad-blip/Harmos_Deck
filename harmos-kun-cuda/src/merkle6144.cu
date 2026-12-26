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
