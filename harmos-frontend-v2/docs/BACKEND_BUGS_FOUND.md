# Backend defects observed from the frontend

All verified by direct probe against `127.0.0.1:8002`. **No backend code was
modified.** Each item is reproducible with the command shown.

## 1. Three published routes return 500

curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8002/v1/stamp/fx/quotes/EURUSD # 500
curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8002/v1/oracle/telemetry # 500
curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8002/v1/oracle/metrics # 500

`get_fx_quote` (stamp.py L980-1000) normalises the pair with
`pair.upper().replace("-", "/")`, so `EURUSD` stays `EURUSD` while the oracle
keys are presumably `EUR/USD`. The guard checks
`norm_pair not in oracle.rates and not any(p.startswith(norm_pair) ...)` — that
passes only if a key literally starts with `EURUSD`. If the guard rejects, it
should raise 404, not 500; a 500 means the failure is *after* the guard, likely
inside `oracle.get_rate(norm_pair)` or the DTO. Suggest: accept both `EURUSD`
and `EUR/USD`, and return 404 for an unsupported pair rather than falling through.

## 2. `/v1/oracle/health` and `/v1/oracle/subsystems` contradict each other

health -> {"status":"DEGRADED","subsystems":{"embedder":"down","reranker":"down",
"semantic_index":"ok","pqc_signer":"error", ...}}
subsystems -> {"dynamic_risk_router":"OPERATIONAL","epistemic_calibration_engine":"ACTIVE",
"semantic_knowledge_graph":"ONLINE","hybrid_rag_corpus":"READY", ...}

One reports real failures with a timestamp; the other reports every unit
healthy. `subsystems` appears to be a static label table. The frontend builds
its vitals panel from **health** for that reason. Please either derive
`subsystems` from the same source or mark it as a capability catalogue rather
than a status feed — two endpoints disagreeing about whether the PQC signer is
broken is a trust problem, not a cosmetic one.

## 3. `/v1/billing/currencies/quotes` is a seed table (already acknowledged)

Six round values sharing one identical `last_updated` to the millisecond.
`feed_mode` is being added — confirmed. Recorded here for completeness.

## 4. `/v2/verdict/disputes/batch-rule` still answers 401 (under investigation)

`v2_router.py` is deleted and `openapi.json` publishes zero `/v2` paths, yet the
route answers. `/v2/trees` and `/v2/zzz-nonexistent` both 404 correctly, so this
is one surviving registration rather than a stale process — a stale process
would still serve `/v2/trees` too.

## NOT a backend bug — cleared

The RFC 6962 parity failure was **ours**. `scripts/fixtures/rfc6962_vectors.json`
held stale SHA-256 vectors from the pre-move `lib/epoch.py`, and
`scripts/rfc6962.test.mjs` was never wired into the frontend gate, so the drift
was invisible. `src/lib/rfc6962.ts` was correct throughout: SHA-512 with
`0x00`/`0x01`, exactly as `/v1/trees` `wire` declares.

Vectors are now regenerated from `src/harmos/lib/epoch.py` by
`scripts/gen-rfc6962-vectors.py`, and the suite is enforced on every commit.

**One behaviour worth documenting:** `epoch_root` operates on the **sorted**
digest set (D149), so a leaf's `index` is its position in sorted order, not in
insertion order. Our generator initially assumed insertion order and produced
133 wrong vectors. Any other client generating proofs will hit the same trap.
