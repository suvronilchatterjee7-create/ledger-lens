# Ledger Lens engine (backend)

The detection engine from the master prompt §4, built on the synthetic *Kalinga Pradesh* public-works dataset. It screens 37 tables (64,634 records), raises signals for 51 kinds of possible irregularity, scores each record with its reasons, explains every flag in plain English, and stores flags for review.

**Result on the dataset's answer key:** 474 of 515 labelled irregularities found (recall 92.0%), every one of 513 flags on a labelled record (precision 100%), 0 of 271 legitimate look-alikes flagged, 99.1% of bands as expected. Full table: [../docs/METRICS.md](../docs/METRICS.md). Choices and trade-offs: [../docs/DECISIONS.md](../docs/DECISIONS.md).

## Setup (Windows)

Use a short venv path: scikit-learn's DLLs fail to load from very long folders.

```powershell
py -3.11 -m venv C:\Users\User\ledger-lens-venv
C:\Users\User\ledger-lens-venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run

```powershell
# engine once, store flags in data\ledger_lens.db, write docs\METRICS.md
C:\Users\User\ledger-lens-venv\Scripts\python.exe -m app.services.engine.pipeline --evaluate

# API on http://127.0.0.1:8000  (interactive docs at /docs)
C:\Users\User\ledger-lens-venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

# tests (unit fixtures, full-dataset quality, API workflow)
C:\Users\User\ledger-lens-venv\Scripts\python.exe -m pytest -q -p no:warnings
```

## How it works

```
CSV tables ─► detectors (16 functions, 51 rule codes) ─► Signals ─► scoring ─► explanation ─► SQLite flags
                                                       (reason + evidence)   (score, band,   (template or   (+ reasons, comments,
                                                                              % per reason)   local LLM)      audit log)
```

| File | What it does |
|---|---|
| `config/rules.yaml` | Every threshold and weight, the score scale, bands and the correlated signal group |
| `app/services/engine/data.py` | Loads and types the CSV tables |
| `duplicates.py` | Exact / near-identical / same-amount / cross-project invoices, reused payment references, over-paid invoices |
| `rules.py` | Round amounts, Sunday and holiday payments, payment before invoice, after closure, unapproved and new contractors, cash, split invoices, invalid or shared GSTIN/PAN/bank/address, all budget and progress checks |
| `procurement.py` | Short bid windows, nominations, single bids, award above estimate, non-bidder and blacklisted awards, sanction arithmetic, amount in words, document order, rates above SOR, unfavourable rates, missing signatures, tender splitting, bid rotation |
| `billing.py` | Billing after completion, missing deductions, duplicate bills, billed vs measured, quantity above estimate, same measurer and checker, material credit, billing above sanction, variations above delegation or repeated just under it, repeated extensions without penalty |
| `anomaly.py` | Peer outlier (robust z on log amounts), contractor spike, Benford's law, Isolation Forest with the top three features named |
| `scoring.py` | `score = min(99, round(100 × (1 − e^(−Σ weight × severity / 60))))`, bands 30 / 60 / 80, contribution % per reason |
| `explain.py` | Plain-English paragraph ending "These are risk indicators for human review, not proof of wrongdoing." |
| `pipeline.py` | `run_engine()`, storage with re-run rules (updates open flags, never reopens closed ones unless new codes appear), CLI |
| `evaluate.py` | Precision, recall and band agreement against `data/labels/` (never read by detectors) |
| `app/main.py` | FastAPI: run engine, list / filter flags, flag detail with reasons and history, assign, comment, status changes with valid transitions and mandatory closing note, stats, metrics |

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| POST | `/api/engine/run` | Run the engine and store flags |
| GET | `/api/engine/runs` | Recent runs |
| GET | `/api/flags` | Filter by `band`, `status`, `entity_type`, `family`, `rule_code`, `assigned_to`, `q`; paginated |
| GET | `/api/flags/{id}` | Reasons, evidence, explanation, comments, history |
| POST | `/api/flags/{id}/assign` | Assign to an official (moves open → in review) |
| POST | `/api/flags/{id}/comments` | Add a note |
| POST | `/api/flags/{id}/status` | `in_review`, `escalated`, `closed_valid`, `closed_false_positive`, `open`; closing needs an assignee and a note |
| GET | `/api/stats` | Counts by band, status, family, record type, rule code |
| GET | `/api/metrics` | Quality against the answer key |

## Not built yet (master prompt phases)

Upload and validation into the database (Phase 3), login and roles (Phase 5), the React dashboard (Phase 6), PDF/Excel reports and the public portal (Phase 8), the natural-language assistant (Phase 9), notebooks (Phase 10). The website's *Try it* demo still runs its own in-browser rules; it can call this API next.
