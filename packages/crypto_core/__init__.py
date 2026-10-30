"""
Harmos Crypto Core Package
NIST FIPS 204 Post-Quantum Signatures, Merkle Flight Recorder, Citadel TEE Attestation, and Halo2 ZKML Circuits.
USPTO Patent #63/915,788
"""
from .merkle import MerkleTree, verify_merkle_proof
from .manifest import generate_code_manifest
from .signer import PQCSigner
from .receipt import ExecutionReceipt, ConclaveVerdict
from .citadel import (
    CitadelKeyVault,
    AttestationQuote,
    TPM2Registers,
    PhysicalUnclonableFunction,
    TrueQuantumEntropy
)
from .zkml import (
    ZKMLProver,
    ZKMLProof,
    BN254_PRIME,
    Fp,
    PolyFp,
    PoseidonHash,
    R1CSCircuit,
    R1CSConstraint,
    QAP
)
from .accelerated_prover import (
    NumberTheoreticTransform,
    SIMDFieldVector,
    AcceleratedZKProof,
    AcceleratedZKMLProver
)

__all__ = [
    "MerkleTree",
    "verify_merkle_proof",
    "generate_code_manifest",
    "PQCSigner",
    "ExecutionReceipt",
    "ConclaveVerdict",
    "CitadelKeyVault",
    "AttestationQuote",
    "TPM2Registers",
    "PhysicalUnclonableFunction",
    "TrueQuantumEntropy",
    "ZKMLProver",
    "ZKMLProof",
    "BN254_PRIME",
    "Fp",
    "PolyFp",
    "PoseidonHash",
    "R1CSCircuit",
    "R1CSConstraint",
    "QAP",
    "NumberTheoreticTransform",
    "SIMDFieldVector",
    "AcceleratedZKProof",
    "AcceleratedZKMLProver"
]
