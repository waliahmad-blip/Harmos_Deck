import sqlite3
from pathlib import Path

LIVE = "/data/Omen/AI_Projects/Harmos AI/harmos.db"
REPLAY = "/tmp/replay.db"
OUT = Path("migrations/versions/0009_stage1_baseline.py")


def tables(db):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute(
        "select name, sql from sqlite_master where type = ? and name not like ? and sql is not null",
        ("table", "sqlite_%"),
    ).fetchall()
    con.close()
    return dict(rows)


live = tables(LIVE)
replay = tables(REPLAY)
missing = sorted(set(live) - set(replay))
if not missing:
    raise SystemExit("nothing to migrate")

head = [
    "\"\"\"Stage 1 baseline: tables absent from migrations 0001-0008.\"\"\"",
    "from __future__ import annotations",
    "",
    "import sqlalchemy as sa",
    "from alembic import op",
    "",
    "revision = \"0009_stage1_baseline\"",
    "down_revision = \"0008_genesis_epoch\"",
    "",
    "DDL = [",
]
body = [f"    ({name!r}, {live[name]!r})," for name in missing]
tail = [
    "]",
    "",
    "",
    "def upgrade() -> None:",
    "    have = set(sa.inspect(op.get_bind()).get_table_names())",
    "    for name, stmt in DDL:",
    "        if name not in have:",
    "            op.execute(stmt)",
    "",
    "",
    "def downgrade() -> None:",
    "    for name, _stmt in reversed(DDL):",
    "        op.execute(f\"DROP TABLE IF EXISTS {name}\")",
]

OUT.write_text("\n".join(head + body + tail), encoding="utf-8")
print("wrote", OUT, "tables:", len(missing))
