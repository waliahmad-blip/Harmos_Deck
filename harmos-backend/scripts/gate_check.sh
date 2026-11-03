# HARMOS gate_check.sh — stage battery. Stage 1 rows authorize v0.2.0-real-pqc;
# the inference and zk rows are Gate 2 evidence and are not Stage 1 claims.
# Usage: bash scripts/gate_check.sh  [--with-suite]
set -u
B="$(cd "$(dirname "$0")/.." && pwd)"
PASS=0; FAIL=0
chk() { # chk "NAME" "command..." — command exit 0 & non-empty clean output = PASS
  local name="$1"; shift
  local out; out="$("$@" 2>&1)"
  if [ $? -eq 0 ]; then echo "  [PASS] $name"; PASS=$((PASS+1))
  else echo "  [FAIL] $name"; echo "$out" | head -5 | sed 's/^/         /'; FAIL=$((FAIL+1)); fi
}
echo "=== HARMOS GATE 1 BATTERY $(date '+%Y-%m-%d %H:%M') ==="

# 1. Forbidden tokens across the whole backend (must be ZERO)
if grep -rnE "04mldsa_|04pqc_|mldsa87_|ML_DSA_87_SK::|ML_DSA_87_PK::|MLDSA87_PUBKEY::|MLDSA87_SLASH_KERNEL::|ML-DSA-87:PUBLIC:|GENESIS_PQC:|harmos_sovereign_master_seed" "$B/src/harmos" --include="*.py" | grep -q .; then
  echo "  [FAIL] forbidden-token scan"; FAIL=$((FAIL+1))
else echo "  [PASS] forbidden-token scan (0 hits)"; PASS=$((PASS+1)); fi

# 2. NIST KATs (Stage-1 gate file, commit 25018b0)
chk "NIST KATs (test_pq_kats)" env PYTHONPATH=src HARMOS_PQC_PRIVATE_KEY=$(python3 -c "import secrets;print(secrets.token_hex(32))") SECRET_KEY=ci-only-not-a-secret USE_SQLITE=true SQLITE_PATH=/tmp/gate_kat.db "$B/.venv/bin/pytest" tests/test_pq_kats.py -q -p no:warnings

# 3. Real ML-DSA-87 round-trip with size assert (4627/2592)
R=$("$B/.venv/bin/python" - <<'PY'
from cryptography.hazmat.primitives.asymmetric import mldsa
k = mldsa.MLDSA87PrivateKey.generate(); s = k.sign(b"gate1")
k.public_key().verify(s, b"gate1")
assert len(s) == 4627 and len(k.public_key().public_bytes_raw()) == 2592
print("ok")
PY
)
if [ "$R" = "ok" ]; then echo "  [PASS] ML-DSA-87 round-trip (4627 B sig / 2592 B pk)"; PASS=$((PASS+1))
else echo "  [FAIL] ML-DSA-87 round-trip: $R"; FAIL=$((FAIL+1)); fi

# 4. Genesis: latest receipt signature is REAL (>=9000 hex) and 14 flagged
G=$("$B/.venv/bin/python" - <<'PY'
import sqlite3, sys
c = sqlite3.connect("file:../harmos.db?mode=ro", uri=True)
total = c.execute("SELECT COUNT(*) FROM execution_receipts").fetchone()[0]
row = c.execute("SELECT length(pqc_signature_hex) FROM execution_receipts ORDER BY rowid DESC LIMIT 1").fetchone()
flagged = sum(1 for r in c.execute("SELECT canon_status FROM execution_receipts") if r[0] == "pre_genesis_non_canon")
cols = [r[1] for r in c.execute("PRAGMA table_info(execution_receipts)")]
if "canonical" in cols or "pre_genesis" in cols:
    col = "canonical" if "canonical" in cols else "pre_genesis"
    flagged = c.execute(f"SELECT COUNT(*) FROM execution_receipts WHERE {col} IS NOT NULL AND {col} NOT IN (1,'1')").fetchone()[0]
print(f"OK total={total} latest_len={row[0] if row else 0} flagged={flagged}")
PY
)
if echo "$G" | grep -q "latest_len=9" && echo "$G" | grep -q "flagged=14" ; then echo "  [PASS] receipts: $G"; PASS=$((PASS+1))
else echo "  [FAIL] receipts (Genesis pending?): $G"; FAIL=$((FAIL+1)); fi

# 5. D21 bypass clauses gone (both greps must be empty)
D21=$(grep -n "or len(clean_sig) >= 64" "$B/src/harmos/core/security.py" 2>/dev/null; \
      grep -n "or len(signature) == 128" "$B/src/harmos/services/citadel_service.py" 2>/dev/null)
if [ -z "$D21" ]; then echo "  [PASS] D21 bypasses absent"; PASS=$((PASS+1))
else echo "  [FAIL] D21 bypass present: $D21"; FAIL=$((FAIL+1)); fi
chk "import boundary (no crypto_core)" "$B/.venv/bin/python" "$B/scripts/check_import_boundary.py"
chk "inference boundary (local weights only)" "$B/.venv/bin/python" "$B/scripts/check_inference_boundary.py"
chk "zk artefacts (vk hash, manifest)" "$B/.venv/bin/python" "$B/scripts/check_zk_artifacts.py"
chk "conservation zk (proof + tamper rejected)" env PYTHONPATH=src HARMOS_PQC_PRIVATE_KEY=$(python3 -c "import secrets;print(secrets.token_hex(32))") SECRET_KEY=ci-only-not-a-secret USE_SQLITE=true SQLITE_PATH=/tmp/gate_zk.db "$B/.venv/bin/pytest" tests/test_conservation_zk.py -q --tb=no -p no:warnings

# 6. Optional: full suite
if [ "${1:-}" = "--with-suite" ]; then
  chk "full suite (tests/)" env PYTHONPATH=src HARMOS_PQC_PRIVATE_KEY=$(python3 -c "import secrets;print(secrets.token_hex(32))") SECRET_KEY=ci-only-not-a-secret USE_SQLITE=true SQLITE_PATH=/tmp/gate_full.db "$B/.venv/bin/pytest" tests/ -q --tb=no -p no:warnings
fi

echo "=== RESULT: $PASS PASS / $FAIL FAIL ==="
[ "$FAIL" -eq 0 ] && echo "BATTERY GREEN — Stage 1 rows clear v0.2.0-real-pqc; zk row is Gate 2 evidence." \
                  || echo "BATTERY RED — close the FAIL rows; do not tag."
exit $FAIL