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
    auto out = py::array_t<uint8_t>({n, 128});
    int rc = cuda_leaf_hash(v.data(0), out.mutable_data(0), n);
    if (rc != 0) throw std::runtime_error("leaf_hash failed: " + std::to_string(rc));
    return out;
}

py::array_t<uint8_t> merkle_root(py::array_t<uint8_t> leaves) {
    auto l = leaves.unchecked<2>();
    int n = l.shape(0);
    auto out = py::array_t<uint8_t>(128);
    int rc = cuda_merkle_root(l.data(0, 0), n, out.mutable_data(0));
    if (rc != 0) throw std::runtime_error("merkle_root failed: " + std::to_string(rc));
    return out;
}

PYBIND11_MODULE(harmos_cuda, m) {
    m.doc() = "Harmos K4 CUDA kernels — FRI fold rounds + Merkle tree";
    m.def("fold_round", &fold_round, "FRI fold round (GPU)");
    m.def("leaf_hash", &leaf_hash, "Merkle leaf hashing (GPU)");
    m.def("merkle_root", &merkle_root, "Merkle root (GPU)");
}
