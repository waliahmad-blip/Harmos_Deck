<div align="center">

# HARMOS

**The receipt system for the machine economy.**

*AI acts. The world verifies.*

[harmos.ai](https://harmos.ai) · [Verify a receipt](https://harmos.ai/ask) · [Read our audit](https://harmos.ai/audit)

</div>

---

## The problem

Machines learned to spend money this year. Nobody taught them to prove it.

An agent buys compute at 3 a.m. A container of roses crosses four borders and
thirty organisations. A model answers a question that ends up in a court filing.
In every case the transaction leaves a trail of logs owned by whoever happened to
be running the server — and nothing a counterparty, an auditor, or a judge can
independently check.

The rails were finished last month. The receipts were never built.

## What HARMOS is

HARMOS is a zero-trust gateway that verifies, seals, and settles autonomous
transactions. Every action produces a receipt signed with a post-quantum
signature. Receipts chain into a daily Merkle root, and that root is anchored
into Bitcoin's public record. Anyone can verify any receipt — free, without an
account, without asking us.

We do not ask you to trust us. We ask you to check us.

## The loop

| | Plain language | What happens |
|---|---|---|
| **Act** | Do it | An agent requests an action — pay, ship, deliver, transfer |
| **Review** | Check it | Scored in milliseconds; high-value decisions go to a review board |
| **Seal** | Lock it | Signed, hashed, chained into the epoch root |
| **Verify** | Prove it | A stranger checks the signature, the fingerprint, the anchor |

## Status

We publish our own audit. This table is the same table that appears in our
blueprint and our deck. If it drifts, that is a bug.

| Capability | Status |
|---|---|
| Merkle tree logic (SHA-256) | **Live** |
| 73-table data model · 21 API routers · 6 migrations | **Live** |
| Post-quantum signing (ML-DSA-87, FIPS 204) | **Building** — library verified at 4,627-byte signatures; signer being rebuilt |
| Zero-knowledge conservation proofs | **Planned** |
| Bitcoin anchoring (OpenTimestamps) | **Planned** |
| Public verification surface (`/ask`) | **Planned** |

## Our ledger begins at receipt #15

Receipts #1–14 were development demos sealed with placeholder cryptography.
Before launch we audited ourselves, caught it, and voided all fourteen —
publicly, at [harmos.ai/audit](https://harmos.ai/audit). Receipt #15 is the
first receipt anyone can fully trust.

That is not a footnote to our story. It is the point of the company.

Standing offer: find a flaw and we publish it. That is not a policy. It is the
product.

## How a stranger verifies

1. Open `harmos.ai/ask`. No account, no cost, no email, nothing to install.
2. Enter a receipt ID.
3. Watch: signature verified · master key fingerprint · Merkle path · daily
   root · Bitcoin block height.

Five seconds. If the proof does not resolve, the receipt is not real — and we
would rather you find that out than take our word for it.

## Architecture

Sixteen modules, each with a permanent internal codename and a plain display
name. The codenames never change; the display names are what users see.

| Module | Plain name | Role |
|---|---|---|
| SYNOD | The Review Board | Three-mind governance, 2-of-3 quorum |
| ORACLE | The Safety Check | Risk routing across four tiers |
| GENESIS | The Safe Workspace | Agent runtime, process-isolated |
| CITADEL | The Digital Vault | Post-quantum key vault |
| CORE | The Master Fingerprint | Merkle anchor aggregation |
| SENTINEL | The Automatic Safety Guard | Circuit breakers |
| VERDICT | Dispute Resolution | Evidence arbitration and appeals |
| CUSTODIAN | Payment Protection | Escrow and settlement |
| STAMP | Proof of Physical Delivery | Physical-to-cryptographic binding |
| CHRONICLE | The Permanent Record | Append-only ledger |
| CONDUIT | The Private Network | Encrypted messaging |
| REALM | The Control Room | Observability |
| MACHINA | Agent Banking & Identity | Agent passports |
| FLEET | Emergency Controls | Containment levels |
| HERALD | Connect to Your Business Tools | ERP delivery |
| AGORA | The Marketplace | Agent services directory |

Two public gateways sit on top: **The Bazar** — verified human-to-machine
commerce — and **Ask**, free account-less proof verification.

## What we do not claim

We do not claim hardware attestation. We do not claim a WASM sandbox. We do not
claim on-chain verification. We do not claim hybrid channels. We do not claim
HSMs.

When any of these becomes true it will appear in the status table above, with a
test that proves it. Until then it is not on this page.

## Team

**Wali Ahmad — Founder & CTO.** Two patents filed (USPTO/PCT) covering
post-quantum verification and escrowed AI commerce. Trained in quantum mechanics
at Stanford, post-quantum cryptography at Maryland, agentic AI at Oxford. Built
this system with a documented AI engineering method and published its audit
himself. Begins a Harvard master's in Cybersecurity in February 2027. His job:
make every proof real.

**Noorish Sabah — Co-Founder & CEO.** Thirteen years in the Pakistan
Administrative Service. Ran a district of 1.2 million people, 22 departments,
5,000 staff. Served as Director of the Karachi Metropolitan Corporation and of
the Pakistan Sports Board. Delivered alongside the World Bank, UN Women, UNICEF,
UNFPA and JICA. MIT policy fellow. Her job: every investor, every government,
every institution, every day.

## The raise

**$5M seed · $15M pre / $20M post · 24 months.**

Use of funds: 50% people · 15% pilots and custody · 10% audit and patent ·
10% sovereign infrastructure · 15% buffer.

This round funds four senior engineers, a security lead, a licensed custody
partner, three design pilots, an external security audit, and a utility patent
filed on what is actually built.

Series A trigger: pilots live · escrow moving on licensed rails · a government
letter of intent on the wall.

## Contact

[harmos.ai](https://harmos.ai)

---

<sub>HARMOS Inc. · Delaware C-Corp · Lahore, Pakistan</sub>
