"""NIST ACVP runner for the local vector tree.

This is a KAT of the installed library against the files in
tests/vectors/acvp. It is not a post-quantum proof of the platform.
SHA-512 is not involved. A directory that executes zero cases is a
failure, not a pass.

Prompt and expectedResults are joined on (tgId, tcId). Group flags that
this binding cannot execute are unsupported, not silently run under a
weaker mode. The two 14-byte stubs are corrupt.
"""
from __future__ import annotations

import inspect
import json
from dataclasses import dataclass, field
from pathlib import Path

VECTOR_ROOT = Path(__file__).resolve().parents[3] / "tests" / "vectors" / "acvp"

REQUIRED = (
    "ML-DSA-keyGen-FIPS204",
    "ML-DSA-sigGen-FIPS204",
    "ML-DSA-sigGen-FIPS204-tr1",
    "ML-DSA-sigVer-FIPS204",
    "ML-KEM-encapDecap-FIPS203",
    "ML-KEM-encapDecap-FIPS203-tr1",
    "ML-KEM-keyGen-FIPS203",
    "SLH-DSA-keyGen-FIPS205",
    "SLH-DSA-sigGen-FIPS205",
    "SLH-DSA-sigVer-FIPS205",
)


class Unsupported(Exception):
    """The installed binding cannot execute this group honestly."""


@dataclass
class DirectoryReport:
    name: str
    executed: int = 0
    passed: int = 0
    failed: int = 0
    unsupported: int = 0
    corrupt: str = ""
    notes: list[str] = field(default_factory=list)

    def line(self) -> str:
        if self.corrupt:
            return f"{self.name} CORRUPT {self.corrupt} executed=0"
        return (
            f"{self.name} executed={self.executed} passed={self.passed} "
            f"failed={self.failed} unsupported={self.unsupported}"
        )

    def ok(self) -> bool:
        return (
            not self.corrupt
            and self.executed > 0
            and self.failed == 0
            and self.unsupported == 0
            and self.passed == self.executed
        )


def unhex(value: object, field_name: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} is not a hex string")
    text = value.strip()
    if text.startswith(("0x", "0X")):
        text = text[2:]
    if len(text) % 2:
        raise ValueError(f"{field_name} has odd hex length")
    try:
        return bytes.fromhex(text)
    except ValueError as exc:
        raise ValueError(f"{field_name} is not hex") from exc


def first_diff(got: bytes, expected: bytes) -> str:
    if len(got) != len(expected):
        return f"len {len(got)} != {len(expected)}"
    for index, (left, right) in enumerate(zip(got, expected)):
        if left != right:
            return f"mismatch at byte {index}"
    return "equal"


def load_json(path: Path) -> dict:
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        preview = repr(raw[:32])
        raise ValueError(f"{path.name} unreadable {exc}; bytes={preview}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("testGroups"), list):
        raise ValueError(f"{path.name} is not an ACVP object with testGroups")
    return data


def index_expected(data: dict) -> dict[tuple[int, int], dict]:
    found: dict[tuple[int, int], dict] = {}
    for group in data["testGroups"]:
        tg_id = group.get("tgId")
        for test in group.get("tests", []):
            key = (tg_id, test.get("tcId"))
            if key in found:
                raise ValueError(f"duplicate expected result {key}")
            found[key] = test
    return found


def _accepts(func: object, name: str) -> bool:
    try:
        return name in inspect.signature(func).parameters
    except (TypeError, ValueError):
        return False


def _oqs():
    try:
        import oqs
    except ImportError as exc:
        raise Unsupported("liboqs python binding is not importable") from exc
    return oqs


def backend_banner() -> str:
    oqs = _oqs()
    sigs = getattr(oqs, "get_enabled_sig_mechanisms", lambda: [])()
    kems = getattr(oqs, "get_enabled_kem_mechanisms", lambda: [])()
    sig_names = [name for name in sigs if name.startswith(("ML-DSA", "SLH-DSA"))]
    kem_names = [name for name in kems if name.startswith("ML-KEM")]
    keygen = getattr(oqs.Signature, "generate_keypair", None)
    sign = getattr(oqs.Signature, "sign", None)
    return (
        f"ml_dsa_slh={sig_names} ml_kem={kem_names} "
        f"keypair={_accepts(keygen, 'seed')} "
        f"sign_ctx={_accepts(sign, 'ctx_str') or hasattr(oqs.Signature, 'sign_with_ctx_str')}"
    )


def _mechanism(parameter_set: str) -> str:
    if not isinstance(parameter_set, str) or not parameter_set:
        raise Unsupported("group has no parameterSet")
    return parameter_set


def _require_flags(group: dict, algorithm: str = "") -> None:
    test_type = group.get("testType", "AFT")
    if test_type not in ("AFT", "VAL"):
        raise Unsupported(f"testType {test_type} not executed")
    pre_hash = group.get("preHash")
    # SLH-DSA prehash has its own liboqs mechanisms. ML-DSA prehash needs the
    # HashML-DSA entry point, which builds M' with domain byte 0x01; the exported
    # pure API hardcodes 0x00 and this build ships no prehash mechanism.
    if pre_hash not in (None, "pure") and algorithm != "SLH-DSA":
        raise Unsupported(f"preHash {pre_hash} not executed")
    interface = group.get("signatureInterface")
    if interface not in (None, "external"):
        raise Unsupported(f"signatureInterface {interface} not executed")



_ZERO_CB = None
_OQS_LIB = None
_RND = b"\x00" * 32


def set_sign_rnd(rnd: bytes) -> None:
    global _RND
    _RND = rnd if rnd else b"\x00" * 32


def install_zero_randombytes() -> None:
    """ACVP deterministic sigGen uses a zero rnd. liboqs hedged sign does not."""
    global _ZERO_CB, _OQS_LIB
    if _ZERO_CB is not None:
        _OQS_LIB.OQS_randombytes_custom_algorithm(_ZERO_CB)
        return
    import ctypes
    lib_path = None
    for line in Path("/proc/self/maps").read_text(encoding="utf-8", errors="replace").splitlines():
        if "liboqs" in line and ".so" in line:
            lib_path = line.split()[-1]
            break
    if not lib_path:
        raise Unsupported("liboqs not mapped; cannot force deterministic rnd")
    lib = ctypes.CDLL(lib_path)
    if not hasattr(lib, "OQS_randombytes_custom_algorithm"):
        raise Unsupported("OQS_randombytes_custom_algorithm absent")
    callback_type = ctypes.CFUNCTYPE(None, ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t)

    def fill(buf, count) -> None:
        data = _RND
        if len(data) < count:
            data = data + b"\x00" * (count - len(data))
        ctypes.memmove(buf, data, count)

    _ZERO_CB = callback_type(fill)
    _OQS_LIB = lib
    lib.OQS_randombytes_custom_algorithm(_ZERO_CB)


def restore_system_randombytes() -> None:
    import ctypes
    lib = _OQS_LIB
    if lib is None or not hasattr(lib, "OQS_randombytes_switch_algorithm"):
        return
    lib.OQS_randombytes_switch_algorithm.argtypes = [ctypes.c_char_p]
    lib.OQS_randombytes_switch_algorithm(b"system")


def _sign(mechanism: str, secret_key: bytes, message: bytes, context: bytes, rnd: bytes = b"\x00" * 32) -> bytes:
    oqs = _oqs()
    signer = oqs.Signature(mechanism, secret_key)
    try:
        if hasattr(signer, "sign_with_ctx_str"):
            set_sign_rnd(rnd)
            install_zero_randombytes()
            try:
                return signer.sign_with_ctx_str(message, context)
            finally:
                restore_system_randombytes()
        if _accepts(signer.sign, "ctx_str"):
            return signer.sign(message, ctx_str=context)
        if context:
            raise Unsupported("sign has no context argument")
        return signer.sign(message)
    finally:
        closer = getattr(signer, "free", None)
        if closer:
            closer()


def _verify(mechanism: str, public_key: bytes, message: bytes, signature: bytes, context: bytes) -> bool:
    oqs = _oqs()
    verifier = oqs.Signature(mechanism)
    try:
        if hasattr(verifier, "verify_with_ctx_str"):
            return bool(verifier.verify_with_ctx_str(message, signature, context, public_key))
        if _accepts(verifier.verify, "ctx_str"):
            return bool(verifier.verify(message, signature, ctx_str=context, public_key=public_key))
        if context:
            raise Unsupported("verify has no context argument")
        return bool(verifier.verify(message, signature, public_key))
    except Unsupported:
        raise
    finally:
        closer = getattr(verifier, "free", None)
        if closer:
            closer()


def _keygen_sig(mechanism: str, seed: bytes) -> tuple[bytes, bytes]:
    oqs = _oqs()
    signer = oqs.Signature(mechanism)
    try:
        if _accepts(signer.generate_keypair, "seed"):
            public_key = signer.generate_keypair(seed)
        else:
            # No *_derand symbol is exported, but OQS_SIG_keypair draws its seed
            # from OQS_randombytes, so the ACVP seed through the callback
            # reproduces keypair_derand exactly. Restore unconditionally.
            set_sign_rnd(seed)
            install_zero_randombytes()
            try:
                public_key = signer.generate_keypair()
            finally:
                restore_system_randombytes()
        secret_key = signer.export_secret_key()
        return public_key, secret_key
    finally:
        closer = getattr(signer, "free", None)
        if closer:
            closer()


def _keygen_kem(mechanism: str, seed: bytes) -> tuple[bytes, bytes]:
    return _kem_keypair_derand(mechanism, seed)


def _keygen_kem_unused(mechanism: str, seed: bytes) -> tuple[bytes, bytes]:
    oqs = _oqs()
    kem = oqs.KeyEncapsulation(mechanism)
    try:
        if not _accepts(kem.generate_keypair, "seed"):
            raise Unsupported("KeyEncapsulation.generate_keypair has no seed argument")
        encapsulation_key = kem.generate_keypair(seed)
        decapsulation_key = kem.export_secret_key()
        return encapsulation_key, decapsulation_key
    finally:
        closer = getattr(kem, "free", None)
        if closer:
            closer()


def _decap(mechanism: str, decapsulation_key: bytes, ciphertext: bytes) -> bytes:
    oqs = _oqs()
    kem = oqs.KeyEncapsulation(mechanism, decapsulation_key)
    try:
        return kem.decap_secret(ciphertext)
    finally:
        closer = getattr(kem, "free", None)
        if closer:
            closer()


def _oqs_cdll():
    import ctypes
    for line in Path("/proc/self/maps").read_text(encoding="utf-8", errors="replace").splitlines():
        if "liboqs" in line and ".so" in line:
            return ctypes.CDLL(line.split()[-1])
    raise Unsupported("liboqs not mapped")


def _encap(mechanism: str, encapsulation_key: bytes, coins: bytes) -> tuple[bytes, bytes]:
    import ctypes
    oqs = _oqs()
    kem = oqs.KeyEncapsulation(mechanism)
    try:
        lib = _oqs_cdll()
        if not hasattr(lib, "OQS_KEM_encaps_derand"):
            raise Unsupported("OQS_KEM_encaps_derand absent")
        ciphertext = ctypes.create_string_buffer(kem.details["length_ciphertext"])
        shared = ctypes.create_string_buffer(kem.details["length_shared_secret"])
        lib.OQS_KEM_encaps_derand.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.OQS_KEM_encaps_derand.restype = ctypes.c_int
        status = lib.OQS_KEM_encaps_derand(
            ctypes.cast(kem._kem, ctypes.c_void_p),
            ciphertext,
            shared,
            encapsulation_key,
            coins,
        )
        if status != 0:
            raise RuntimeError(f"encaps_derand status {status}")
        return (
            bytes(ciphertext)[:kem.details["length_ciphertext"]],
            bytes(shared)[:kem.details["length_shared_secret"]],
        )
    finally:
        closer = getattr(kem, "free", None)
        if closer:
            closer()



def _kem_keypair_derand(mechanism: str, seed: bytes) -> tuple[bytes, bytes]:
    import ctypes
    oqs = _oqs()
    kem = oqs.KeyEncapsulation(mechanism)
    try:
        lib = _oqs_cdll()
        public_key = ctypes.create_string_buffer(kem.details["length_public_key"])
        secret_key = ctypes.create_string_buffer(kem.details["length_secret_key"])
        lib.OQS_KEM_keypair_derand.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        ]
        lib.OQS_KEM_keypair_derand.restype = ctypes.c_int
        status = lib.OQS_KEM_keypair_derand(
            ctypes.cast(kem._kem, ctypes.c_void_p), public_key, secret_key, seed
        )
        if status != 0:
            raise RuntimeError(f"keypair_derand status {status}")
        return (
            bytes(public_key)[:kem.details["length_public_key"]],
            bytes(secret_key)[:kem.details["length_secret_key"]],
        )
    finally:
        closer = getattr(kem, "free", None)
        if closer:
            closer()


def _decapsulation_key(mechanism: str, prompt: dict) -> bytes:
    if "dk" in prompt:
        return unhex(prompt["dk"], "dk")
    if "seed" in prompt:
        _public, secret = _kem_keypair_derand(mechanism, unhex(prompt["seed"], "seed"))
        return secret
    if "d" in prompt and "z" in prompt:
        seed = unhex(prompt["d"], "d") + unhex(prompt["z"], "z")
        _public, secret = _kem_keypair_derand(mechanism, seed)
        return secret
    raise Unsupported("decapsulation key form not executed")



def _kem_check(mechanism: str, kind: str, key: bytes) -> bool:
    import ctypes
    import platform
    num = mechanism.rsplit("-", 1)[-1]
    arch = "X86_64" if platform.machine() == "x86_64" else "C"
    lib = _oqs_cdll()
    name = f"PQCP_MLKEM_NATIVE_MLKEM{num}_{arch}_check_{kind}"
    if not hasattr(lib, name):
        name = f"PQCP_MLKEM_NATIVE_MLKEM{num}_C_check_{kind}"
    if not hasattr(lib, name):
        raise Unsupported(f"{name} absent")
    fn = getattr(lib, name)
    fn.argtypes = [ctypes.c_void_p]
    fn.restype = ctypes.c_int
    buf = ctypes.create_string_buffer(key)
    return fn(buf) == 0



def _slh_pure_mechanism(parameter_set: str) -> str:
    body = parameter_set.removeprefix("SLH-DSA-")
    family, rest = body.split("-", 1)
    return f"SLH_DSA_PURE_{family}_{rest[:-1].upper()}{rest[-1].upper()}"


def _slh_prehash_mechanism(parameter_set: str, hash_alg: str) -> str:
    body = parameter_set.removeprefix("SLH-DSA-").replace("-", "_").upper()
    alg = hash_alg.upper().replace("-", "_").replace("/", "_")
    return f"SLH_DSA_{alg}_PREHASH_{body}"


def _slh_mechanism(group: dict, prompt: dict) -> str:
    """Pure mechanism, or the prehash variant when the group is prehash."""
    if group.get("preHash") not in (None, "pure"):
        return _slh_prehash_mechanism(group["parameterSet"], prompt["hashAlg"])
    return _slh_pure_mechanism(group["parameterSet"])


def _run_case(algorithm: str, mode: str, group: dict, prompt: dict) -> dict[str, bytes] | bool:
    mechanism = _mechanism(group.get("parameterSet"))
    if algorithm == "ML-DSA" and mode == "keyGen":
        public_key, secret_key = _keygen_sig(mechanism, unhex(prompt["seed"], "seed"))
        return {"pk": public_key, "sk": secret_key}
    if algorithm == "ML-DSA" and mode == "sigGen":
        if "sk" in prompt:
            secret_key = unhex(prompt["sk"], "sk")
        elif group.get("keyFormat") == "seed" and "seed" in prompt:
            _, secret_key = _keygen_sig(mechanism, unhex(prompt["seed"], "seed"))
        else:
            raise Unsupported("sigGen has neither sk nor seed keyFormat")
        rnd = unhex(prompt["rnd"], "rnd") if "rnd" in prompt else b"\x00" * 32
        message = unhex(prompt["message"], "message")
        signature = _sign(
            mechanism,
            secret_key,
            message,
            unhex(prompt.get("context", ""), "context"),
            rnd,
        )
        return {"signature": signature}
    if algorithm == "ML-DSA" and mode == "sigVer":
        message = unhex(prompt["message"], "message")
        return _verify(
            mechanism,
            unhex(prompt["pk"], "pk"),
            message,
            unhex(prompt["signature"], "signature"),
            unhex(prompt.get("context", ""), "context"),
        )
    if algorithm == "ML-KEM" and mode == "keyGen":
        seed = unhex(prompt["d"], "d") + unhex(prompt["z"], "z")
        encapsulation_key, decapsulation_key = _keygen_kem(mechanism, seed)
        return {"ek": encapsulation_key, "dk": decapsulation_key}
    if algorithm == "ML-KEM" and mode == "encapDecap":
        function = group.get("function")
        if function == "encapsulation":
            ciphertext, shared = _encap(
                mechanism,
                unhex(prompt["ek"], "ek"),
                unhex(prompt["m"], "m"),
            )
            return {"c": ciphertext, "k": shared}
        if function == "decapsulation":
            shared = _decap(
                mechanism,
                _decapsulation_key(mechanism, prompt),
                unhex(prompt["c"], "c"),
            )
            return {"k": shared}
        if function == "encapsulationKeyCheck":
            return _kem_check(mechanism, "pk", unhex(prompt["ek"], "ek"))
        if function == "decapsulationKeyCheck":
            return _kem_check(mechanism, "sk", unhex(prompt["dk"], "dk"))
        raise Unsupported(f"function {function} not executed")
    if algorithm == "SLH-DSA" and mode == "keyGen":
        # FIPS 205 keygen takes sk_seed||sk_prf||pub_seed; the vectors carry
        # them as three fields, and the RNG callback supplies the concatenation.
        seed = (unhex(prompt["skSeed"], "skSeed")
                + unhex(prompt["skPrf"], "skPrf")
                + unhex(prompt["pkSeed"], "pkSeed"))
        public_key, secret_key = _keygen_sig(
            _slh_pure_mechanism(group["parameterSet"]), seed)
        return {"pk": public_key, "sk": secret_key}
    if algorithm == "SLH-DSA" and mode == "sigGen":
        # FIPS 205 sk layout is sk.seed||sk.prf||pk.seed||pk.root, n bytes each.
        # Deterministic signing sets opt_rand = PK.seed, so the RNG buffer is
        # PK.seed repeated to 4n bytes; hedged signing supplies its own
        # additionalRandomness instead.
        secret_key = unhex(prompt["sk"], "sk")
        if group.get("deterministic") is False:
            rnd = unhex(prompt["additionalRandomness"], "additionalRandomness")
        else:
            n = len(secret_key) // 4
            rnd = secret_key[2 * n:3 * n] * 4
        return {"signature": _sign(
            _slh_mechanism(group, prompt),
            secret_key,
            unhex(prompt["message"], "message"),
            unhex(prompt.get("context", ""), "context"),
            rnd,
        )}
    if algorithm == "SLH-DSA" and mode == "sigVer":
        return _verify(
            _slh_mechanism(group, prompt),
            unhex(prompt["pk"], "pk"),
            unhex(prompt["message"], "message"),
            unhex(prompt["signature"], "signature"),
            unhex(prompt.get("context", ""), "context"),
        )
    if algorithm == "SLH-DSA":
        raise Unsupported(f"SLH-DSA {mode} not executed")
    raise Unsupported(f"{algorithm} {mode} not executed")


def _compare(got: dict[str, bytes] | bool, expected: dict) -> str | None:
    if "testPassed" in expected:
        if not isinstance(got, bool):
            return "verify did not return a bool"
        if got != bool(expected["testPassed"]):
            return f"testPassed got={got} expected={expected['testPassed']}"
        return None
    if not isinstance(got, dict):
        return "operation did not return fields"
    for key, raw in expected.items():
        if key == "tcId":
            continue
        if key not in got:
            return f"missing computed {key}"
        try:
            wanted = unhex(raw, key)
        except ValueError as exc:
            return str(exc)
        if got[key] != wanted:
            return f"{key} {first_diff(got[key], wanted)}"
    return None


def run_directory(name: str, root: Path = VECTOR_ROOT) -> DirectoryReport:
    report = DirectoryReport(name)
    folder = root / name
    prompt_path = folder / "prompt.json"
    expected_path = folder / "expectedResults.json"
    if not prompt_path.is_file() or not expected_path.is_file():
        report.corrupt = "missing prompt or expectedResults"
        return report
    try:
        prompt = load_json(prompt_path)
        expected = index_expected(load_json(expected_path))
    except ValueError as exc:
        report.corrupt = str(exc)
        return report
    if prompt.get("algorithm") is None or prompt.get("mode") is None:
        report.corrupt = "prompt missing algorithm or mode"
        return report
    for group in prompt["testGroups"]:
        tg_id = group.get("tgId")
        tests = group.get("tests", [])
        try:
            _require_flags(group, prompt.get("algorithm", ""))
        except Unsupported as exc:
            report.unsupported += len(tests)
            note = f"tgId={tg_id} {exc}"
            if note not in report.notes:
                report.notes.append(note)
            continue
        for test in tests:
            key = (tg_id, test.get("tcId"))
            report.executed += 1
            if key not in expected:
                report.failed += 1
                report.notes.append(f"{key} missing expected result")
                continue
            try:
                got = _run_case(prompt["algorithm"], prompt["mode"], group, test)
                mismatch = _compare(got, expected[key])
            except Unsupported as exc:
                report.executed -= 1
                report.unsupported += 1
                note = f"tgId={tg_id} {exc}"
                if note not in report.notes:
                    report.notes.append(note)
                continue
            except Exception as exc:
                report.failed += 1
                report.notes.append(f"{key} {type(exc).__name__}: {exc}")
                continue
            if mismatch:
                report.failed += 1
                report.notes.append(f"{key} {mismatch}")
            else:
                report.passed += 1
    return report


def run_all(root: Path = VECTOR_ROOT) -> list[DirectoryReport]:
    present = {path.name for path in root.iterdir() if path.is_dir()} if root.is_dir() else set()
    missing = [name for name in REQUIRED if name not in present]
    reports = [run_directory(name, root) for name in REQUIRED if name in present]
    for name in missing:
        reports.append(DirectoryReport(name, corrupt="directory missing"))
    return reports
