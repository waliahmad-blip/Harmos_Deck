import sqlite3
from pathlib import Path

LIVE = "file:/data/Omen/AI_Projects/Harmos AI/harmos.db?mode=ro"
REPLAY = "file:/tmp/replay.db?mode=ro"
OUT = Path("migrations/versions/0010_index_parity.py")


def indexes(uri):
    con = sqlite3.connect(uri, uri=True)
    out = {}
    for name, tbl, sql in con.execute(
        "select name, tbl_name, sql from sqlite_master where type = ? and sql is not null and name not like ?",
        ("index", "sqlite_%"),
    ):
        partial = " WHERE " in sql.upper()
        cols = [r[2] for r in con.execute("pragma index_info(" + name + ")")]
        uniq = any(r[2] for r in con.execute("pragma index_list(" + tbl + ")") if r[1] == name)
        out[name] = (tbl, tuple(cols), bool(uniq), partial)
    con.close()
    return out


live = indexes(LIVE)
replay = indexes(REPLAY)
merged = dict(replay)
merged.update(live)
partial = sorted(n for n, v in merged.items() if v[3])
if partial:
    raise SystemExit("partial indexes need hand-written SQL: " + str(partial))

stmts = []
for n, (tbl, cols, uniq, _p) in sorted(merged.items()):
    kind = "UNIQUE INDEX" if uniq else "INDEX"
    stmts.append("CREATE " + kind + " IF NOT EXISTS " + n + " ON " + tbl + "(" + ", ".join(cols) + ")")

head = [
    "\"\"\"Index parity for every baseline table (F39, F40).\"\"\"",
    "from __future__ import annotations",
    "",
    "from alembic import op",
    "",
    "revision = \"0010_index_parity\"",
    "down_revision = \"0009_stage1_baseline\"",
    "",
    "INDEXES = [",
]
body = [f"    {s!r}," for s in stmts]
tail = [
    "]",
    "",
    "",
    "def upgrade() -> None:",
    "    for stmt in INDEXES:",
    "        op.execute(stmt)",
    "",
    "",
    "def downgrade() -> None:",
    "    pass  # indexes are additive; dropping them is not a safe rollback",
]

OUT.write_text("\n".join(head + body + tail), encoding="utf-8")
print("wrote", OUT, "indexes:", len(stmts))
