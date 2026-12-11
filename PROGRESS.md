# Progress

## 2026-12-11 · Detection engine (master prompt Phase 4, plus storage and a minimal API)

**Built:** `backend/`: config (`rules.yaml`), typed data loader, 16 detector functions covering all 51 rule codes in the dataset's answer key, Isolation Forest with named top features, saturating risk score with correlated-signal handling, template and optional local-LLM explanations, SQLite storage (runs, flags, reasons, comments, append-only audit log) with re-run rules, CLI, FastAPI endpoints, evaluation against the answer key.

**Verified:**
- `python -m app.services.engine.pipeline --evaluate`: 64,634 records in about 5 s; 513 flags; recall 92.0%, precision 100%, F1 0.959; 0 of 271 legitimate look-alikes flagged; band agreement 99.1% (`docs/METRICS.md`).
- `pytest`: 22 tests pass (unit fixtures with positive and negative cases, full-dataset quality and determinism, API review lifecycle and re-run behaviour).
- API started with uvicorn: `/health`, `/api/stats`, `/api/flags`, `/api/flags/{id}` and `/docs` answered correctly.

**Known gaps:**
- `STAT_AMOUNT_OUTLIER` (25) and `STAT_VENDOR_SPIKE` (15) are not separable from naturally large orders in this dataset; they are supporting evidence only, so these 40 labelled rows are not flagged on their own. One `BILL_DUPLICATE_RA` (a repeat of a whole-number count) is missed. See `docs/DECISIONS.md` #8 and #13.
- Unit fixtures cover the core rules; the remaining codes are covered by the full-dataset test (every code must reach its recall floor) rather than a hand-made fixture each.
- Phases 1–3 and 5–10 of the master prompt (upload into the database, auth, React app, reports, public portal, assistant, notebooks) are not built.
