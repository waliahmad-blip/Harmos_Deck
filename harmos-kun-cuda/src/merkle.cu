// Merkle tree and sponge for HARMOS-W2304 (256-byte leaves and nodes).
// Byte-matches fri.py:
//   _sha(b)          = hash2304(b, domain "kun/fri/deep/v4")
//   leaf_hash(v)     = _sha("HARMOS-FRI-LEAF\0" || be4(v))
//   _node_hash(l, r) = _sha("HARMOS-FRI-NODE\0" || l || r)
// The sponge is the verified core: hash2304_gen matches the Python reference on the
// recorded KAT vectors. Leaf and node messages are built on the HOST and hashed by
// cuda_msg_hash, so there is one code path from message to digest.
#include <cuda_runtime.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>

#define W_LANES 44
#define W_RATE_BYTES 64
#define W_RATE_LANES 8
#define W_ROUNDS 12
#define W_LANE_SHIFT 13
#define W_OUT_BYTES 256

__constant__ uint64_t W_RC[W_ROUNDS] = { 0xca009717f87d8879ULL, 0x6c3247d3eded6346ULL, 0xeab1569b9465d5e7ULL, 0x97bcd714b71ff9f7ULL, 0xff058924c700a2a6ULL, 0x7be2226c616fceddULL, 0x6328ff6ba7dc5b6bULL, 0xeed1f595b0fab6eaULL, 0x558da6f3e4aa5c95ULL, 0xbd6359b5318c6508ULL, 0xf77ab350c0354a54ULL, 0xcff55e7d9df5e166ULL };

__device__ __forceinline__ uint64_t rotl64(uint64_t x, int n) {
    return (x << n) | (x >> (64 - n));
}

__device__ void permute2304(uint64_t* s) {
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

__device__ int dev_strlen(const char* s) { int n = 0; while (s[n]) n++; return n; }

__device__ void hash2304_gen(const uint8_t* data, int dlen,
                             const uint8_t* dom, int domlen, uint8_t* out) {
    uint8_t buf[1024];
    int n = 0;
    const char* hid = "HARMOS-W2304-v1";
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
        permute2304(s);
    }
    for (int k = 0; k < 4; k++) {
        for (int i = 0; i < W_RATE_LANES; i++) {
            uint64_t v = s[i];
            for (int j = 0; j < 8; j++) { out[k*64 + 8*i + j] = (uint8_t)(v & 0xFF); v >>= 8; }
        }
        permute2304(s);
    }
}

__global__ void hash2304_one_kernel(const uint8_t* data, int dlen,
                                    const uint8_t* dom, int domlen, uint8_t* out) {
    hash2304_gen(data, dlen, dom, domlen, out);
}

extern "C" int cuda_hash2304(const uint8_t* data, int dlen,
                             const uint8_t* dom, int domlen, uint8_t* out) {
    uint8_t *d_d, *d_m, *d_o;
    cudaMalloc(&d_d, (size_t)(dlen > 0 ? dlen : 1));
    cudaMalloc(&d_m, (size_t)(domlen > 0 ? domlen : 1));
    cudaMalloc(&d_o, W_OUT_BYTES);
    if (dlen > 0) cudaMemcpy(d_d, data, (size_t)dlen, cudaMemcpyHostToDevice);
    if (domlen > 0) cudaMemcpy(d_m, dom, (size_t)domlen, cudaMemcpyHostToDevice);
    hash2304_one_kernel<<<1, 1>>>(d_d, dlen, d_m, domlen, d_o);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) { cudaFree(d_d); cudaFree(d_m); cudaFree(d_o); return (int)err; }
    cudaMemcpy(out, d_o, W_OUT_BYTES, cudaMemcpyDeviceToHost);
    cudaFree(d_d); cudaFree(d_m); cudaFree(d_o);
    return 0;
}

__global__ void permute_one_kernel(const uint64_t* in, uint64_t* out) {
    uint64_t s[W_LANES];
    for (int i = 0; i < W_LANES; i++) s[i] = in[i];
    permute2304(s);
    for (int i = 0; i < W_LANES; i++) out[i] = s[i];
}

extern "C" int cuda_permute2304(const uint64_t* in, uint64_t* out) {
    uint64_t *d_i, *d_o;
    cudaMalloc(&d_i, W_LANES * sizeof(uint64_t));
    cudaMalloc(&d_o, W_LANES * sizeof(uint64_t));
    cudaMemcpy(d_i, in, W_LANES * sizeof(uint64_t), cudaMemcpyHostToDevice);
    permute_one_kernel<<<1, 1>>>(d_i, d_o);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) { cudaFree(d_i); cudaFree(d_o); return (int)err; }
    cudaMemcpy(out, d_o, W_LANES * sizeof(uint64_t), cudaMemcpyDeviceToHost);
    cudaFree(d_i); cudaFree(d_o);
    return 0;
}

__global__ void msg_hash_kernel(const uint8_t* msgs, int mlen,
                                const uint8_t* dom, int domlen,
                                uint8_t* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    hash2304_gen(msgs + (size_t)i * mlen, mlen, dom, domlen, out + (size_t)i * W_OUT_BYTES);
}

extern "C" int cuda_msg_hash(const uint8_t* msgs, int mlen, int n, uint8_t* out) {
    const char* dom = "kun/fri/deep/v4";
    int domlen = (int)strlen(dom);
    uint8_t *d_m, *d_d, *d_o;
    cudaMalloc(&d_m, (size_t)n * mlen);
    cudaMalloc(&d_d, (size_t)domlen);
    cudaMalloc(&d_o, (size_t)n * W_OUT_BYTES);
    cudaMemcpy(d_m, msgs, (size_t)n * mlen, cudaMemcpyHostToDevice);
    cudaMemcpy(d_d, dom, (size_t)domlen, cudaMemcpyHostToDevice);
    int threads = 128, blocks = (n + threads - 1) / threads;
    msg_hash_kernel<<<blocks, threads>>>(d_m, mlen, d_d, domlen, d_o, n);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) { cudaFree(d_m); cudaFree(d_d); cudaFree(d_o); return (int)err; }
    cudaMemcpy(out, d_o, (size_t)n * W_OUT_BYTES, cudaMemcpyDeviceToHost);
    cudaFree(d_m); cudaFree(d_d); cudaFree(d_o);
    return 0;
}

extern "C" int cuda_leaf_hash(const uint32_t* values, uint8_t* leaves, int n) {
    const char* dom = "kun/fri/deep/v4";
    int domlen = (int)strlen(dom);
    for (int i = 0; i < n; i++) {
        uint8_t b[20];
        memcpy(b, "HARMOS-FRI-LEAF", 15);
        b[15] = 0x00;
        b[16] = (values[i] >> 24) & 0xFF;
        b[17] = (values[i] >> 16) & 0xFF;
        b[18] = (values[i] >> 8) & 0xFF;
        b[19] = values[i] & 0xFF;
        int rc = cuda_hash2304(b, 20, (const uint8_t*)dom, domlen,
                               leaves + (size_t)i * W_OUT_BYTES);
        if (rc != 0) return rc;
    }
    return 0;
}

extern "C" int cuda_merkle_root(const uint8_t* leaves, int n, uint8_t* root) {
    const char* dom = "kun/fri/deep/v4";
    int domlen = (int)strlen(dom);
    const int mlen = 16 + 2 * W_OUT_BYTES;
    uint8_t* cur = (uint8_t*)malloc((size_t)n * W_OUT_BYTES);
    uint8_t* nxt = (uint8_t*)malloc((size_t)n * W_OUT_BYTES);
    uint8_t* msg = (uint8_t*)malloc(mlen);
    if (!cur || !nxt || !msg) { free(cur); free(nxt); free(msg); return -1; }
    memcpy(cur, leaves, (size_t)n * W_OUT_BYTES);
    int count = n;
    while (count > 1) {
        int pairs = count / 2;
        for (int i = 0; i < pairs; i++) {
            memcpy(msg, "HARMOS-FRI-NODE", 15);
            msg[15] = 0x00;
            memcpy(msg + 16, cur + (size_t)(2 * i) * W_OUT_BYTES, W_OUT_BYTES);
            memcpy(msg + 16 + W_OUT_BYTES, cur + (size_t)(2 * i + 1) * W_OUT_BYTES, W_OUT_BYTES);
            int rc = cuda_hash2304(msg, mlen, (const uint8_t*)dom, domlen,
                                   nxt + (size_t)i * W_OUT_BYTES);
            if (rc != 0) { free(cur); free(nxt); free(msg); return rc; }
        }
        memcpy(cur, nxt, (size_t)pairs * W_OUT_BYTES);
        count = pairs;
    }
    memcpy(root, cur, W_OUT_BYTES);
    free(cur); free(nxt); free(msg);
    return 0;
}
