> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# HARMOS Phase 4 — ASK HARMOS Agent + 70/20/10 Revenue Ring

Two features, both design-approved:

1. **ASK HARMOS floating dock** (frontend + backend) — visitors talk to HARMOS itself. Real local model via Ollama on your server, RAG over your project docs, SSE streaming. Honest CORE OFFLINE state when the model is not deployed — it refuses to fake answers.
2. **REVENUE SPLIT · 70 / 20 / 10 orbital ring** — hero section §23 in Machina + compact echo in the cockpit ECONOMY FLOW panel. Shares come from ONE config file.

---

## PART 1 — Frontend (harmos-frontend-v2)

Download `harmos-phase4-frontend.tar.gz` to the project root (`/data/Omen/AI_Projects/Harmos AI/`), then run these lines one by one:

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-frontend-v2"
mkdir -p ../backups/phase4-pre
for f in src/App.svelte src/lib/api.ts src/components/EconomyFlow.svelte src/routes/MachinaModule.svelte; do cp --parents "$f" ../backups/phase4-pre/; done
tar -xzf ../harmos-phase4-frontend.tar.gz
npm run build
```

New files added (no backup needed, they did not exist): `src/lib/revenue.ts`, `src/components/RevenueSplitRing.svelte`, `src/components/HarmosAgent.svelte`.

Then restart the frontend systemd user service and hard-refresh (Ctrl+Shift+R).

### What you should see
- Every page: a glowing **H orb** bottom-right. Click → chat panel with `CORE OFFLINE` badge until the backend model is live (Part 3).
- Cockpit right rail → ECONOMY FLOW now carries the compact 70/20/10 ring.
- Machina → new §23 REVENUE SPLIT panel with the orbital ring hero.
- The lock still governs everything EXCEPT the agent dock (that was the approved design — talking to HARMOS is the demo).

---

## PART 2 — Backend (harmos-backend)

Download `harmos-phase4-backend.tar.gz` to the project root, then:

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
mkdir -p ../backups/phase4-pre-backend
cp --parents src/harmos/api/v1/router.py ../backups/phase4-pre-backend/
tar -xzf ../harmos-phase4-backend.tar.gz
```

New file: `src/harmos/api/v1/agent.py` (+ `scripts/agent_ingest.py`). `router.py` gains two additive lines only.

---

## PART 3 — Bring the model online (your server, one time)

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:7b-instruct-q4_K_M
ollama pull nomic-embed-text
```

Then build the knowledge index — put the project docs (blueprint, READMEs, module docs) into one folder and run:

```bash
sudo mkdir -p /var/lib/harmos
sudo chown $USER:$USER /var/lib/harmos
cd "/data/Omen/AI_Projects/Harmos AI/harmos-backend"
python3 scripts/agent_ingest.py /path/to/harmos-docs
```

Restart the gateway via systemd as usual. Verify:

```bash
curl -s https://api.harmos.ai/v1/agent/health
```

You want `"status": "live"`. Open harmos.ai → click the H orb → badge flips to `LOCAL MODEL · LIVE` and answers stream in.

Optional env overrides (gateway service): `HARMOS_AGENT_OLLAMA`, `HARMOS_AGENT_MODEL`, `HARMOS_AGENT_EMBED`, `HARMOS_AGENT_INDEX`.

---

## PART 4 — STILL PENDING: your blueprint wording

`src/lib/revenue.ts` holds the three shares with `[ SHARE α · BLUEPRINT PENDING ]` labels. **Paste the 70-20-10 section from your original blueprint** (or drop the file in chat) and I will:
1. Swap in your exact labels/descriptions (one file, both surfaces update).
2. Add the blueprint to the agent's docs so HARMOS explains the split in your words.

**Not pushed anywhere.** Frontend goes to `main`, backend to `master` of `waliahmad-blip/Harmos_Deck` — only when you say.
