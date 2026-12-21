// Merkle tree - R4 wide digest (1024-bit: two SHA-512 calls).
// Byte-matches fri.py:
//   _sha(b)         = SHA512(WIDE_A || b) || SHA512(WIDE_B || b || a)
//   leaf_hash(v)    = _sha(LEAF_PREFIX || be4(v))       -> 128 bytes
//   _node_hash(l, r)= _sha(NODE_PREFIX || l || r)       -> 128 bytes
#include <cuda_runtime.h>
#include <stdint.h>
#include <string.h>

__constant__ uint64_t K[80] = {
    0x428a2f98d728ae22ULL,0x7137449123ef65cdULL,0xb5c0fbcfec4d3b2fULL,0xe9b5dba58189dbbcULL,
    0x3956c25bf348b538ULL,0x59f111f1b605d019ULL,0x923f82a4af194f9bULL,0xab1c5ed5da6d8118ULL,
    0xd807aa98a3030242ULL,0x12835b0145706fbeULL,0x243185be4ee4b28cULL,0x550c7dc3d5ffb4e2ULL,
    0x72be5d74f27b896fULL,0x80deb1fe3b1696b1ULL,0x9bdc06a725c71235ULL,0xc19bf174cf692694ULL,
    0xe49b69c19ef14ad2ULL,0xefbe4786384f25e3ULL,0x0fc19dc68b8cd5b5ULL,0x240ca1cc77ac9c65ULL,
    0x2de92c6f592b0275ULL,0x4a7484aa6ea6e483ULL,0x5cb0a9dcbd41fbd4ULL,0x76f988da831153b5ULL,
    0x983e5152ee66dfabULL,0xa831c66d2db43210ULL,0xb00327c898fb213fULL,0xbf597fc7beef0ee4ULL,
    0xc6e00bf33da88fc2ULL,0xd5a79147930aa725ULL,0x06ca6351e003826fULL,0x142929670a0e6e70ULL,
    0x27b70a8546d22ffcULL,0x2e1b21385c26c926ULL,0x4d2c6dfc5ac42aedULL,0x53380d139d95b3dfULL,
    0x650a73548baf63deULL,0x766a0abb3c77b2a8ULL,0x81c2c92e47edaee6ULL,0x92722c851482353bULL,
    0xa2bfe8a14cf10364ULL,0xa81a664bbc423001ULL,0xc24b8b70d0f89791ULL,0xc76c51a30654be30ULL,
    0xd192e819d6ef5218ULL,0xd69906245565a910ULL,0xf40e35855771202aULL,0x106aa07032bbd1b8ULL,
    0x19a4c116b8d2d0c8ULL,0x1e376c085141ab53ULL,0x2748774cdf8eeb99ULL,0x34b0bcb5e19b48a8ULL,
    0x391c0cb3c5c95a63ULL,0x4ed8aa4ae3418acbULL,0x5b9cca4f7763e373ULL,0x682e6ff3d6b2b8a3ULL,
    0x748f82ee5defb2fcULL,0x78a5636f43172f60ULL,0x84c87814a1f0ab72ULL,0x8cc702081a6439ecULL,
    0x90befffa23631e28ULL,0xa4506cebde82bde9ULL,0xbef9a3f7b2c67915ULL,0xc67178f2e372532bULL,
    0xca273eceea26619cULL,0xd186b8c721c0c207ULL,0xeada7dd6cde0eb1eULL,0xf57d4f7fee6ed178ULL,
    0x06f067aa72176fbaULL,0x0a637dc5a2c898a6ULL,0x113f9804bef90daeULL,0x1b710b35131c471bULL,
    0x28db77f523047d84ULL,0x32caab7b40c72493ULL,0x3c9ebe0a15c9bebcULL,0x431d67c49c100d4cULL,
    0x4cc5d4becb3e42b6ULL,0x597f299cfc657e2aULL,0x5fcb6fab3ad6faecULL,0x6c44198c4a475817ULL,
};
__constant__ uint64_t H0[8] = {
    0x6a09e667f3bcc908ULL,0xbb67ae8584caa73bULL,0x3c6ef372fe94f82bULL,0xa54ff53a5f1d36f1ULL,
    0x510e527fade682d1ULL,0x9b05688c2b3e6c1fULL,0x1f83d9abfb41bd6bULL,0x5be0cd19137e2179ULL,
};
__device__ __forceinline__ uint64_t rotr(uint64_t x, int n) {
    return (x >> n) | (x << (64 - n));
}
__device__ void sha512_compress(uint64_t* h, const uint8_t* block) {
    uint64_t w[80];
    for (int i = 0; i < 16; i++) {
        w[i] = 0;
        for (int j = 0; j < 8; j++) w[i] = (w[i] << 8) | block[i*8 + j];
    }
    for (int i = 16; i < 80; i++) {
        uint64_t s0 = rotr(w[i-15], 1) ^ rotr(w[i-15], 8) ^ (w[i-15] >> 7);
        uint64_t s1 = rotr(w[i-2], 19) ^ rotr(w[i-2], 61) ^ (w[i-2] >> 6);
        w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    uint64_t a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
    for (int i = 0; i < 80; i++) {
        uint64_t S1 = rotr(e,14) ^ rotr(e,18) ^ rotr(e,41);
        uint64_t ch = (e & f) ^ (~e & g);
        uint64_t t1 = hh + S1 + ch + K[i] + w[i];
        uint64_t S0 = rotr(a,28) ^ rotr(a,34) ^ rotr(a,39);
        uint64_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint64_t t2 = S0 + maj;
        hh=g; g=f; f=e; e=d+t1; d=c; c=b; b=a; a=t1+t2;
    }
    h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;
}
__device__ void sha512(const uint8_t* msg, int len, uint8_t* out) {
    uint64_t h[8];
    for (int i = 0; i < 8; i++) h[i] = H0[i];
    uint8_t buf[384];
    int total = len + 1 + 16;
    int padded = ((total + 127) / 128) * 128;
    for (int i = 0; i < padded; i++) buf[i] = 0;
    for (int i = 0; i < len; i++) buf[i] = msg[i];
    buf[len] = 0x80;
    uint64_t bitlen = (uint64_t)len * 8;
    for (int i = 0; i < 8; i++) buf[padded - 1 - i] = (bitlen >> (8*i)) & 0xFF;
    for (int off = 0; off < padded; off += 128) sha512_compress(h, buf + off);
    for (int i = 0; i < 8; i++)
        for (int j = 0; j < 8; j++)
            out[i*8 + j] = (h[i] >> (56 - 8*j)) & 0xFF;
}
// out = a || c, a = SHA512(WIDE_A || b), c = SHA512(WIDE_B || b || a)
__device__ void sha512_wide(const uint8_t* b, int blen, uint8_t* out) {
    uint8_t tmp[384];
    const char* wa = "KUN-FRI-WIDE-A-V1";
    const char* wb = "KUN-FRI-WIDE-B-V1";
    for (int j = 0; j < 17; j++) tmp[j] = (uint8_t)wa[j];
    for (int j = 0; j < blen; j++) tmp[17 + j] = b[j];
    sha512(tmp, 17 + blen, out);
    for (int j = 0; j < 17; j++) tmp[j] = (uint8_t)wb[j];
    for (int j = 0; j < 64; j++) tmp[17 + blen + j] = out[j];
    sha512(tmp, 17 + blen + 64, out + 64);
}
__global__ void leaf_hash_kernel(const uint32_t* values, uint8_t* leaves, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    uint8_t b[20];
    const char* prefix = "HARMOS-FRI-LEAF";
    for (int j = 0; j < 16; j++) b[j] = (uint8_t)prefix[j];
    b[16] = (values[i] >> 24) & 0xFF;
    b[17] = (values[i] >> 16) & 0xFF;
    b[18] = (values[i] >> 8) & 0xFF;
    b[19] = values[i] & 0xFF;
    sha512_wide(b, 20, leaves + i * 128);
}
__global__ void node_hash_kernel(const uint8_t* level_in, uint8_t* level_out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n/2) return;
    uint8_t b[272];
    const char* prefix = "HARMOS-FRI-NODE";
    for (int j = 0; j < 16; j++) b[j] = (uint8_t)prefix[j];
    for (int j = 0; j < 128; j++) b[16 + j] = level_in[i*256 + j];
    for (int j = 0; j < 128; j++) b[144 + j] = level_in[i*256 + 128 + j];
    sha512_wide(b, 272, level_out + i * 128);
}
extern "C" int cuda_leaf_hash(const uint32_t* values, uint8_t* leaves, int n) {
    uint32_t* d_v; uint8_t* d_l;
    cudaMalloc(&d_v, (size_t)n * sizeof(uint32_t));
    cudaMalloc(&d_l, (size_t)n * 128);
    cudaMemcpy(d_v, values, (size_t)n * sizeof(uint32_t), cudaMemcpyHostToDevice);
    int threads = 256, blocks = (n + threads - 1) / threads;
    leaf_hash_kernel<<<blocks, threads>>>(d_v, d_l, n);
    cudaError_t err = cudaGetLastError();
    if (err != cudaSuccess) { cudaFree(d_v); cudaFree(d_l); return (int)err; }
    cudaMemcpy(leaves, d_l, (size_t)n * 128, cudaMemcpyDeviceToHost);
    cudaFree(d_v); cudaFree(d_l);
    return 0;
}
extern "C" int cuda_merkle_root(const uint8_t* leaves, int n, uint8_t* root) {
    uint8_t *d_a, *d_b;
    cudaMalloc(&d_a, (size_t)n * 128);
    cudaMalloc(&d_b, (size_t)n * 128);
    cudaMemcpy(d_a, leaves, (size_t)n * 128, cudaMemcpyHostToDevice);
    int cur = n;
    uint8_t *in = d_a, *out = d_b;
    while (cur > 1) {
        int threads = 256, blocks = (cur/2 + threads - 1) / threads;
        node_hash_kernel<<<blocks, threads>>>(in, out, cur);
        cudaError_t err = cudaGetLastError();
        if (err != cudaSuccess) { cudaFree(d_a); cudaFree(d_b); return (int)err; }
        uint8_t* tmp = in; in = out; out = tmp;
        cur /= 2;
    }
    cudaMemcpy(root, in, 128, cudaMemcpyDeviceToHost);
    cudaFree(d_a); cudaFree(d_b);
    return 0;
}
