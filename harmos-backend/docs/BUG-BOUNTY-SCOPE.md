# Harmos Bug Bounty — Scope (v1, 2026-12-05)

**Status:** ready to launch. Platform: Immunefi or self-hosted.

## The reward ladder

| Severity | Reward | What qualifies |
|---|---|---|
| **Critical** | $10,000 | Forge a seal signature; break the 131-bit soundness; forge a revocation bundle; recover the genesis root from a live system |
| **High** | $5,000 | Bypass the seal guard (unsealed mutation); replay a revoked key; break cross-tenant isolation; forge an OTS anchor |
| **Medium** | $1,500 | DoS the gateway; bypass rate limits; leak a tenant's data; break the Merkle proof verification |
| **Low** | $500 | Information disclosure; minor auth bypass; UI-level XSS |

**Total pool: $25,000.** Paid on fix + disclosure.

## In scope

- `api.harmos.ai` — all `/v1/*` endpoints
- The seal layer — `lib/seal/*`
- The KUN circuit — `lib/kun/*`
- The revocation plane
- The Rust/Go mirrors
- The SDKs (Python, JS)

## Out of scope

- The frontend (separate bounty)
- The pitch deck
- Documentation typos
- The 4 deferred-by-design items (documented)
- The 2 ignored CVEs (justified in `docs/CVE-JUSTIFICATIONS.md`)

## The rules

1. **No destructive testing** on production — use a test tenant.
2. **No social engineering** of the founder.
3. **No DoS** beyond 60 seconds.
4. **Disclose privately first** — 90-day window before public.
5. **One report per issue** — duplicates go to the first reporter.

## The submission

Email `wali.ahmad@harmos.ai` with:
- The vulnerability class
- The reproduction steps
- The impact
- A suggested fix (optional)

## The honest boundary

This is a **seed-stage bounty**. The pool is $25k, not $250k. The scope is the 36 audit surfaces in `docs/AUDIT-SCOPE.md`. The goal is real signal before the paid audit, not a replacement for it.
