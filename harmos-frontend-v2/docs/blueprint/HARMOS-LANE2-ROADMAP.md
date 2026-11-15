> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS AI — LANE 2 ROADMAP (The Verdict App)
**Design document — 2026-10-18**
Core spec (Boss, verbatim): "The purpose for a normal user to integrate HARMOS is to verify whether the answer of any model they are using — Gemini, Claude, Kimi, Qwen, etc. — is accurate or false. The user never pastes an answer. Before the user gets the answer from their AI, HARMOS gives the verdict along with it."

---

## 1. THE TWO-LANE HIERARCHY

```
HARMOS AI
│
├── LANE 1 — THE ENGINE (live today)
│   ├── Gateway (api.harmos.ai)
│   │   · Conclave — evaluation engine
│   │   · Synod — multi-model deliberation + transcripts
│   │   · Sentinel — anomalies, quarantine, circuit breaker
│   │   · Chronicle — hash-chained memory (merkle DAG)
│   │   · Receipts — ML-DSA-87 sealed, publicly verifiable
│   │   · Proxy plane — OpenAI-compatible, hmk_ keys,
│   │     cascades across models (local enclave → upstreams)
│   │   · Bazar — herald identity, verdict reputation
│   │   · Notify — WhatsApp outbox pipeline (hash-chained)
│   └── Q-Deck (harmos.ai) — operator console + bazar.
│       Power users. Never the masses.
│
└── LANE 2 — THE VERDICT APP (Phases 24–30)
    The consumer face. HARMOS sits in the path of the
    answer itself: ask anything → get the model's answer
    with HARMOS's verdict already sealed onto it.
```

Lane 1 is the courtroom. Lane 2 is the ruling, served with every single answer.

## 2. CORE FLOW (the product in one breath)

```
User asks a question (HARMOS app, WhatsApp, or any client
pointed at api.harmos.ai instead of the provider)
        │
        ▼
HARMOS proxy fetches the answer from the user's chosen model
(Gemini / Claude / Kimi / Qwen / …)
        │
        ▼
IN THE SHADOW OF THE ANSWER — in parallel, never serial:
Conclave cross-examines, Synod debates, Sentinel screens
        │
        ▼
User receives ONE thing:  ANSWER + VERDICT SEAL
  · ACCURATE / PARTLY / FALSE + confidence score
  · one-line "why"
  · ML-DSA-87 receipt underneath — provable by anyone
```

**"Every AI answer, delivered with its verdict already sealed."**

## 3. WHAT HARMOS GIVES BEYOND THE VERDICT

### The Council (the interactive heart)
- **3-Agent Debate, live** — three agents from different model families argue the user's question in front of them. Live transcript (Synod already produces these). The user watches positions shift, then the gavel: verdict + receipt.
- **Interject** — the user can jump into the debate: "Agent 2, defend that claim." The council answers. No other product on earth lets a user cross-examine the models themselves.
- **Trial mode** — put one model on the stand: prosecutor agent attacks, defender agent defends, Conclave judges. Receipt reads like a court record.

### Day-to-day value (why a normal person opens it daily)
- **One box for all models** — ask once; HARMOS fetches from the model you trust that day, or picks the strongest performer for that topic (from the honesty league data).
- **Sealed memory** — everything HARMOS ever verified for you is hash-chained (Chronicle). Ask the same thing twice → instant sealed answer, zero wait.
- **Second opinion tiers** — every answer offers three depths: instant seal (default) → council debate (one tap) → full trial (when it matters).
- **Watchtower** — "a claim you verified last week was later overturned." Push over WhatsApp (the notify pipeline already exists).
- **Daily falsehoods digest** — trending wrong answers the world's models gave today (anonymized, aggregated). Addictive reading.
- **Receipt wallet** — your personal trail of sealed truths in My Passport. Share any receipt as a public link.
- **Packs** — homework check, news check, health-claim check, code-answer check. Same engine, friendly doors.

### The viral objects (why it spreads)
- **Public verify pages** — `harmos.ai/verify/<id>` — "My AI said X. HARMOS verdict: FALSE." Linkable proof.
- **Model Honesty League** — public leaderboard: which model lied most this week, per topic. Press magnets.
- **Personal honesty report** — "Your Claude: 94% accurate this month. Your Gemini: 81%." Shareable.

### The sleeper feature (emerging markets)
- **WhatsApp-native HARMOS** — no app install. Message HARMOS on WhatsApp, get answer + verdict in chat. The OTP is already WhatsApp; the notify sender is already WhatsApp. For hundreds of millions of users, WhatsApp IS the internet — HARMOS meets them there.

## 4. ROADMAP

| Phase | Deliverable | Depends on |
|-------|-------------|------------|
| **24** | Lane 2 app v1: ask → answer + seal, local enclave, receipt wallet, My Passport integration | existing infra |
| **25** | Upstream adapters (Gemini / Claude / Kimi / Qwen) + parallel-council latency diet + 3-agent live debate UI | 24 |
| **26** | Key Day: WhatsApp OTP + R2 + upstream provider keys → real consumer signups | keys (Boss) |
| **27** | Public verify pages + share cards (the viral loop) | 24 |
| **28** | WhatsApp-native HARMOS (answer + verdict inside chat) | 26 |
| **29** | Council interject + trial mode; second-opinion tiers | 25 |
| **30** | Honesty League + daily falsehoods digest + watchtower alerts | verdict volume |
| **31** | Browser extension (verdict inside Gemini/Claude/Kimi tabs) | 25 |
| **32** | Paid tiers flip (billing plans already in config) | M2 money fix |

## 5. STANDING ITEMS BEFORE PHASE 24 CODE

1. Gate + GATEWAY LIVE + MY PASSPORT confirmation (post-rotation deploy)
2. Herald token re-mint (kill the chat-exposed one)
3. M2 — float → integer money fields
4. Proxy E2E — hmk_ key → real chat call → sealed receipt verify
5. Laptop re-clone (history rewritten)
6. If Drop-8/9 notes surface: diff against this document, merge

## 6. KEYS NEEDED AT KEY DAY (running list)

- Meta WhatsApp: WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, approved harmos_otp template (+ optional notice template)
- Cloudflare R2: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET, R2_PUBLIC_BASE
- Upstream model providers (Phase 25): Anthropic, OpenAI, Google (Gemini), Moonshot (Kimi), Alibaba (Qwen) — each an API key slot in the proxy cascade
