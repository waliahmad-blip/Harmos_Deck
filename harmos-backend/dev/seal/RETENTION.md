# Retention

Sealed rows are not pruned. A stream outlives its row, so deleting the row
alone makes `verify_stream` report TAMPERED under `--require-live-row`. Pruning
a sealed table therefore means archiving the row *and* its stream together, and
that is a later problem than this policy.

What this policy covers is unsealed telemetry: the tables in
`excluded_tables.txt`. `prune.sh` refuses any table in `sealed_tables.txt`, so
the two lists cannot drift into a wrong delete.

## Windows

| Table | Keep | Rationale |
|---|---|---|
| `identity_login_attempts` | sealed — never pruned | brute-force evidence |
| `bazar_realms` | never pruned | authoritative config, not telemetry |
| `bazar_signers` | never pruned | delegation history |
| `identity_audit_events` | sealed — never pruned | audit mirror |
| `waitlist_entries` | 400 days | conversion analysis |
| `rate_limit_counters` | 30 days | sliding window only |
| `*_telemetry*` | 90 days | operational, not evidentiary |

## Rule of thumb

If a dispute could turn on it, it is sealed and kept. If only an operator reads
it, it expires.

## Pruning

    dev/seal/prune.sh <table> <days> [--db PATH] [--apply]

Dry run by default; `--apply` deletes. Refuses sealed tables and unknown ones.
