> STATUS 2026-11-16: historical snapshot. Where this file disagrees with HARMOS_MASTER_LEDGER_v1.6.md (Appendix J and the Current State block), the ledger governs.

# LIVE FEED SOURCES — registry

| | |
|---|---|
| Compiled | 2026-11-10 |
| Tier | market |
| Sources | endpoint pages verified live 2026-11-10 (each URL below was confirmed on the web the day of drafting — anchors from disk, never memory; the Pakistan endpoints per the re-verification rule): WTO Statistics portal (stats.wto.org); WTO Data (data.wto.org); NIST news-events (nist.gov); NIST CSRC PQC project pages; NY Fed GSCPI page (newyorkfed.org); SBP Economic Data and press releases (sbp.org.pk); Pakistan Bureau of Statistics (pbs.gov.pk); GASTAT (stats.gov.sa); mempool.space API documentation; Blockchain.com charts. This registry is the input contract for load_live_feed.py (9e) and load_pakistan_feed.py (9f). |
| Rule | dated + sourced or it does not exist |

## 0. The feed law (binding on both feed loaders)

- Feeds hit FREE public endpoints only - no keys in any file; if a
  feed ever needs a key, its NAME goes through settings.py's
  key-as-name slot pattern (founder's domain-knowledge order,
  3.5).
- Feeds NEVER auto-write: output is a draft re-date dossier plus a
  one-line ask to the founder. The founder's word applies it
  (order 3.5; 5.5).
- No live network call ever sits inside a question-answer path;
  refreshes are scheduled monthly, not per-question (order 2.1.4).

## 1. WTO Statistics portal + WTO Data

- Endpoints: https://stats.wto.org/ (Statistics portal);
  https://data.wto.org/ (WTO Data API).
- Cadence: monthly merchandise trade values release (WTO portal).
- Refreshes: supply-chain-2027.md §1 (world exports figure);
  machine-economy-2027.md context tables on trade scale.

## 2. NIST news and PQC releases

- Endpoints: https://www.nist.gov/news-events/news; PQC project
  pages under https://csrc.nist.gov/ (Computer Security Resource
  Center).
- Cadence: event-driven (IR publications, CNSA advisories,
  standard milestones) - checked monthly.
- Refreshes: pqc-market-2027.md §1 (IR 8547 milestones), §2 (CNSA
  2.0), §5 (final standards state).

## 3. NY Fed GSCPI

- Endpoints: https://www.newyorkfed.org/research/policy/gscpi
- Cadence: monthly GSCPI release.
- Refreshes: supply-chain-2027.md §2 (pressure series).

## 4. SBP statistics (Pakistan - re-verified on every touch)

- Endpoints: https://www.sbp.org.pk/ecodata/ (Economic Data
  warehouse); https://www.sbp.org.pk/press/ (press releases: MPS,
  weekly FX reserve statements).
- Cadence: MPS per Monetary Policy Committee schedule; reserves
  weekly.
- Refreshes: pakistan-market-2026.md §1 (policy rate, FX
  reserves), §5 (virtual-asset circulars).

## 5. PBS - Pakistan Bureau of Statistics (re-verified on every touch)

- Endpoints: https://www.pbs.gov.pk/
- Cadence: monthly trade summaries and monthly bulletins.
- Refreshes: pakistan-market-2026.md §2 (trade deficit, export
  mix).

## 6. GASTAT (Gulf / Saudi official statistics)

- Endpoints: https://www.stats.gov.sa/
- Cadence: monthly statistical releases.
- Refreshes: middle-east-2027.md trade and corridor figures as
  GASTAT publishes them.

## 7. Bitcoin anchor cost (the 2.9 gap - named here, the registry
   owns it)

- Endpoints: https://mempool.space/api (free open API: fee
  estimates, block data); https://www.blockchain.com/charts
  (fee-rate history charts).
- Cadence: monthly snapshot for the cost-history series.
- Refreshes: bitcoin-anchors-2027.md §4 (anchor cost history - the
  entry that dossier flagged for this registry to name).

## 8. Registry maintenance

- Endpoint URLs are re-verified at every monthly refresh, and the
  Compiled date above moves with each verified re-pull (order
  5.7; Pakistan entries every touch, rule 4).
- A dead endpoint is recorded here with its death date and a
  replacement search - never silently swapped.
- This registry never enters WebUI or the 31-file collection
  (order 5.2); it feeds the two feed loaders only.