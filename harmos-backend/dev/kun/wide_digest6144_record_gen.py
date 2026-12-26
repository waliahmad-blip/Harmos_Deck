"""HARMOS-W6144 record: shape, KAT, lane order, avalanche (measured)."""
import json
from pathlib import Path
from harmos.lib.kun import wide_digest6144 as W

BASE = Path(__file__).resolve().parents[2] / "dev" / "kun"
REC = BASE / "wide_digest6144_record.json"
rec = W.security_record()
rec["record"] = "generated, never typed"
REC.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print("W6144_RECORD_WRITTEN", rec["hash_id"], "avalanche=%.1f%%" % rec["avalanche_percent"],
      "order=%s" % rec["lane_diffusion_order"])
