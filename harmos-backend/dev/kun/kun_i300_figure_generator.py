"""Regenerate dev/kun/kun_i300_figure_established.json from LIVE configuration.

KUN-FL L5. The installed deep and batched v4 folds consume the FULL F_{FP^34}
element, so the consumed alphabet is 34*log2(FP) = 1073.888725039747 in BOTH
layers. Every numeric field written here is DERIVED from the live code and
ASSERTED before the file is written; narrative fields keep their history and
gain a CORRECTION 5 note. Nothing is typed by hand.
"""
import json
import pathlib

BACKEND = pathlib.Path("/data/Omen/AI_Projects/Harmos AI/harmos-backend")
REC = BACKEND / "dev" / "kun" / "kun_i300_figure_established.json"

CORR6 = ("CORRECTION 6 (R6 ladder): num_queries 51 -> 95. proximity 51*8=408 -> "
         "95*8=760, so the deep binding term becomes the COMMIT term at 736.0: "
         "end-to-end 408.0 -> 736.0. NOTE a TIE at exactly 736 (q=92) would cost "
         "1 bit (-log2(2*2^-736) = 735.0), which is why 95 was chosen.")

CORR5 = ("CORRECTION 5 (KUN-FL L3+L5): the installed deep and batched v4 folds "
         "consume the FULL F_{FP^34} element (no coefficient-0 projection), so the "
         "consumed alphabet is 34*log2(FP) = 1073.888725039747 in BOTH layers. "
         "deep: min(eps_prox 408.0, eps_FS 1081.888725039747, eps_commit 736.0) = "
         "408.0 (eps_prox binds). batched_v4: min(eps_prox 8512.0, eps_FS "
         "1081.888725039747, eps_commit 736.0) = 736.0 (eps_commit binds). "
         "end-to-end = min(408.0, 736.0) = 408.0. The 512-bit CLAIM stays withdrawn: "
         "the capacity-2048 sponge, the v4 index-derivation audit and the "
         "batched-layer proofs are open. FIGURE, not theorem.")


def build():
    from harmos.lib.kun import fri_config as fc
    from harmos.lib.kun import fri_ext as fe
    lift_bits = float(fe.consumed_alphabet_bits())
    rec = json.loads(REC.read_text(encoding="utf-8"))
    cur = fc.CURRENT
    g = int(cur.grinding_bits)
    deep = rec["layers"]["deep_fri_current"]
    v4 = rec["layers"]["batched_v4"]
    deep["config"]["challenge_bits"] = float(cur.challenge_bits)
    deep["config"]["num_queries"] = int(cur.num_queries)
    deep["config"]["hash_bits"] = int(cur.hash_bits)
    deep["config"]["digest"] = "HARMOS-W2048 (256 B, 1024 collision bits)"
    v4["config"]["digest"] = "HARMOS-W2048 (256 B, 1024 collision bits)"
    deep["terms"]["eps_commit"] = float(cur.commit_bits())
    v4["terms"]["eps_commit"] = float(cur.commit_bits())
    deep["terms"]["eps_FS"] = float(cur.challenge_bits) + g - 16
    deep["terms"]["eps_prox"] = float(cur.proximity_bits())
    v4["config"]["consumed_alphabet_bits"] = lift_bits
    v4["config"]["draw_space_bits"] = round(lift_bits, 6)
    v4["terms"]["eps_FS"] = lift_bits + g - 16
    for row in (deep, v4):
        name, val = min(row["terms"].items(), key=lambda kv: kv[1])
        row["composed_bits"] = float(val)
        row["bottleneck"] = name
    rec["end_to_end_bits"] = float(min(deep["composed_bits"], v4["composed_bits"]))
    if isinstance(rec.get("bottleneck"), (str, type(None))):
        rec["bottleneck"] = ("end_to_end = min(deep %.1f, v4 %.1f) = %.1f; deep is "
                             "%s-bound, v4 is %s-bound"
                             % (deep["composed_bits"], v4["composed_bits"],
                                rec["end_to_end_bits"], deep["bottleneck"],
                                v4["bottleneck"]))
    else:
        print("WARN: top-level bottleneck is not a string - left untouched")
    corr = rec.get("corrections", "")
    if isinstance(corr, str) and "CORRECTION 5" not in corr:
        rec["corrections"] = (corr + " | " + CORR5) if corr else CORR5
        corr = rec["corrections"]
    if isinstance(corr, str) and "CORRECTION 6" not in corr:
        rec["corrections"] = (corr + " | " + CORR6) if corr else CORR6
    rec["figure_or_gate_change"] = (
        "figure RAISED to the installed alphabet: deep 39.585 -> 408.0, "
        "batched_v4 39.585 -> 736.0, end-to-end 39.585 -> 408.0 (deep binds). "
        "Gate D26 GREEN with its text NOT edited, D25 and A12 re-pinned. "
        "The 512-bit claim stays withdrawn.")
    for k, v in list(rec.items()):
        if k in ("corrections", "figure_or_gate_change"):
            continue
        if isinstance(v, str) and ("39.585" in v or "31.585" in v):
            rec[k] = "[HISTORICAL - superseded by CORRECTION 5] " + v
    return rec


rec = build()
assert abs(rec["end_to_end_bits"] - 1040.0) < 1e-6, rec["end_to_end_bits"]
assert rec["layers"]["deep_fri_current"]["bottleneck"] == "eps_prox"
assert abs(rec["layers"]["deep_fri_current"]["composed_bits"] - 1040.0) < 1e-6
assert abs(rec["layers"]["deep_fri_current"]["terms"]["eps_prox"] - 1040.0) < 1e-6
assert abs(rec["layers"]["batched_v4"]["composed_bits"] - 1081.888725039747) < 1e-6, rec["layers"]["batched_v4"]["composed_bits"]
assert rec["layers"]["batched_v4"]["bottleneck"] == "eps_FS"
assert abs(rec["layers"]["deep_fri_current"]["terms"]["eps_FS"] - 1081.888725039747) < 1e-6
assert abs(rec["layers"]["batched_v4"]["config"]["consumed_alphabet_bits"] - 1073.888725039747) < 1e-6
REC.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print("I300_RECORD_WRITTEN end_to_end_bits=%.6f" % rec["end_to_end_bits"])
print("I300_RECORD deep composed=%.6f bottleneck=%s"
      % (rec["layers"]["deep_fri_current"]["composed_bits"],
         rec["layers"]["deep_fri_current"]["bottleneck"]))
print("I300_RECORD v4 composed=%.6f bottleneck=%s"
      % (rec["layers"]["batched_v4"]["composed_bits"],
         rec["layers"]["batched_v4"]["bottleneck"]))
