#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <stdint.h>
namespace py = pybind11;

extern "C" int fri_fold_round(const uint32_t*, const uint32_t*, uint32_t, uint32_t*, int);
extern "C" int cuda_leaf_hash(const uint32_t*, uint8_t*, int);
extern "C" int cuda_merkle_root(const uint8_t*, int, uint8_t*);

py::array_t<uint32_t> fold_round(py::array_t<uint32_t> evals,
                                  py::array_t<uint32_t> domain, uint32_t alpha) {
    auto e = evals.unchecked<1>();
    auto d = domain.unchecked<1>();
    int n0 = e.shape(0);
    auto out = py::array_t<uint32_t>(n0 / 2);
    auto o = out.mutable_unchecked<1>();
    int rc = fri_fold_round(e.data(0), d.data(0), alpha, o.mutable_data(0), n0);
    if (rc != 0) throw std::runtime_error("fri_fold_round failed: " + std::to_string(rc));
    return out;
}

py::array_t<uint8_t> leaf_hash(py::array_t<uint32_t> values) {
    auto v = values.unchecked<1>();
    int n = v.shape(0);
    auto out = py::array_t<uint8_t>({n, 256});
    int rc = cuda_leaf_hash(v.data(0), out.mutable_data(0), n);
    if (rc != 0) throw std::runtime_error("leaf_hash failed: " + std::to_string(rc));
    return out;
}

py::array_t<uint8_t> merkle_root(py::array_t<uint8_t> leaves) {
    auto l = leaves.unchecked<2>();
    int n = l.shape(0);
    auto out = py::array_t<uint8_t>(256);
    int rc = cuda_merkle_root(l.data(0, 0), n, out.mutable_data(0));
    if (rc != 0) throw std::runtime_error("merkle_root failed: " + std::to_string(rc));
    return out;
}

extern "C" int cuda_hash2304(const uint8_t*, int, const uint8_t*, int, uint8_t*);

py::bytes hash2304(py::bytes data, py::bytes dom) {
    std::string d = data, m = dom;
    auto out = py::array_t<uint8_t>(256);
    int rc = cuda_hash2304((const uint8_t*)d.data(), (int)d.size(),
                           (const uint8_t*)m.data(), (int)m.size(), out.mutable_data(0));
    if (rc != 0) throw std::runtime_error("hash2304 failed: " + std::to_string(rc));
    return py::bytes(std::string((const char*)out.data(0), 256));
}

extern "C" int cuda_permute2304(const uint64_t*, uint64_t*);

py::bytes permute2304(py::bytes state) {
    std::string s = state;
    if (s.size() != 44 * 8) throw std::runtime_error("state must be 352 bytes");
    auto out = py::array_t<uint64_t>(44);
    int rc = cuda_permute2304((const uint64_t*)s.data(), (uint64_t*)out.mutable_data(0));
    if (rc != 0) throw std::runtime_error("permute failed");
    return py::bytes(std::string((const char*)out.data(0), 44 * 8));
}

extern "C" int cuda_hash6144(const uint8_t*, int, const uint8_t*, int, uint8_t*);

py::bytes hash6144(py::bytes data, py::bytes dom) {
    std::string d = data, m = dom;
    auto out = py::array_t<uint8_t>(768);
    int rc = cuda_hash6144((const uint8_t*)d.data(), (int)d.size(),
                           (const uint8_t*)m.data(), (int)m.size(), out.mutable_data(0));
    if (rc != 0) throw std::runtime_error("hash6144 failed: " + std::to_string(rc));
    return py::bytes(std::string((const char*)out.data(0), 768));
}

extern "C" int cuda_leaf6144(const uint32_t*, uint8_t*, int);
extern "C" int cuda_root6144(const uint8_t*, int, uint8_t*);

py::array_t<uint8_t> leaf6144(py::array_t<uint32_t> values) {
    auto v = values.unchecked<1>();
    int n = v.shape(0);
    auto out = py::array_t<uint8_t>({n, 768});
    int rc = cuda_leaf6144(v.data(0), out.mutable_data(0), n);
    if (rc != 0) throw std::runtime_error("leaf6144 failed: " + std::to_string(rc));
    return out;
}

py::bytes root6144(py::array_t<uint8_t> leaves) {
    auto l = leaves.unchecked<2>();
    int n = l.shape(0);
    auto out = py::array_t<uint8_t>(768);
    int rc = cuda_root6144(l.data(0, 0), n, out.mutable_data(0));
    if (rc != 0) throw std::runtime_error("root6144 failed: " + std::to_string(rc));
    return py::bytes(std::string((const char*)out.data(0), 768));
}

PYBIND11_MODULE(harmos_cuda, m) {
    m.doc() = "Harmos K4 CUDA kernels — FRI fold rounds + Merkle tree";
    m.def("fold_round", &fold_round, "FRI fold round (GPU)");
    m.def("leaf_hash", &leaf_hash, "Merkle leaf hashing (GPU)");
    m.def("merkle_root", &merkle_root, "Merkle root (GPU)");
    m.def("hash2304", &hash2304, "HARMOS-W2304 sponge (GPU)");
    m.def("hash6144", &hash6144, "HARMOS-W6144 sponge (GPU)");
    m.def("leaf6144", &leaf6144, "KUN-2000 Merkle leaf (GPU)");
    m.def("root6144", &root6144, "KUN-2000 Merkle root (GPU)");
    m.def("permute2304", &permute2304, "HARMOS-W2304 permutation (GPU)");
}
