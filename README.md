# Ledger Lens

**Explainable screening of public-fund records for possible irregularities: detection engine, API and website.**
Built for **Techkathon 2026 · Anti-Corruption Innovation Challenge · Problem Statement 01** (Society of Computer Science and Engineering with NSS, C.V. Raman Global University).

Ledger Lens reads budgets, tenders, sanctions, bills, invoices and payments, finds possible duplicates, rule breaches, budget gaps and unusual spending, scores each record with the reasons behind it, and explains every flag so an authorised official can review it. **A flag is a reason to check, never proof.** All data in this repository is synthetic.

![Ledger Lens home page](docs/screenshots/ledger-lens-colour-full.jpg)

## Quick start

| I want to… | Do this |
|---|---|
| Run the detection engine and its API | `cd backend` then `.\run.ps1` (Windows) or `./run.sh` (macOS/Linux). Needs Python 3.11+. API at http://127.0.0.1:8000, docs at `/docs`. |
| Run the tests | `cd backend` then `.\run.ps1 test` or `./run.sh test` |
| See the engine's accuracy | [docs/METRICS.md](docs/METRICS.md) (refresh with `.\run.ps1 engine`) |
| Open the website offline | `python -X utf8 tools/serve_local.py 8090`, then http://localhost:8090 (no packages needed) |
| See the live website | https://tame-diversity-123377.framer.app |

## Results on the synthetic dataset

| Measure | Result |
|---|---|
| Records screened | 64,634 across 37 tables, about 5 seconds |
| Irregularity types covered | 51 (payment, budget, procurement, billing) |
| Planted irregularities found | 474 of 515 (recall 92.0%) |
| Flags that are planted irregularities | 513 of 513 (precision 100%) |
| Legitimate look-alikes flagged | 0 of 271 |
| Risk band matches the answer key | 99.1% |

The 41 misses are mostly large amounts that this dataset's normal orders cannot be told apart from; see [docs/DECISIONS.md](docs/DECISIONS.md) #13.

## What is in this repository

| Path | What it is |
|---|---|
| `backend/` | **Detection engine** (Python, pandas, scikit-learn), SQLite storage, FastAPI, tests, the synthetic dataset and its answer key. See [backend/README.md](backend/README.md). |
| `site-local/` | A complete local copy of the published website (HTML, scripts, fonts, 4K hero video). |
| `tools/` | `mirror_site.py` downloads the published Framer site into `site-local/`; `serve_local.py` serves it on localhost. |
| `framer-components/` | Source of the website's two React code components: the **Try it** demo and the interactive **review card**. |
| `media/` | The 1080p hero video. |
| `docs/` | Architecture, decisions, metrics, problem analysis, design system, demo, video prompts, AI-tools disclosure, the master build prompt, screenshots. |
| `PROGRESS.md` | What has been built, how it was verified, known gaps. |

## How the 7 required components map to the project

| Required component | Where it is |
|---|---|
| 1. Data ingestion and validation | Engine loads and types 37 tables; website *Try it* validates uploads row by row (sample clean and dirty files in `backend/data/upload_samples/`) |
| 2. Duplicate-record screening | `backend/app/services/engine/duplicates.py`: exact, near-identical, same-amount, cross-project invoices; reused payment references; over-paid invoices |
| 3. Anomaly detection | `rules.py`, `procurement.py`, `billing.py` (40+ rule checks) and `anomaly.py` (robust z-score, contractor spikes, Benford's law, Isolation Forest with named top features) |
| 4. Budget and expenditure analysis | `rules.py` budget checks (releases, spending, sanction, idle funds, progress gap, reported vs actual, year-end surge); website dashboard section |
| 5. Risk scoring with explanations | `scoring.py` (saturating score, bands, % per reason) and `explain.py` (plain English, ends with the disclaimer) |
| 6. Alerts and review workflow | API: assign, comment, status changes with valid transitions and a mandatory closing note, append-only audit log; website review card |
| 7. Dashboard and reports | Website dashboard; API `/api/stats` and `/api/flags` (filter, paginate); CSV export in the demo |

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Status and limitations

- Built: the detection engine (master prompt Phase 4), its storage and a minimal API, the website and offline copy.
- Not built yet: uploads into the database, login and roles, a React review app, PDF/Excel reports, the public transparency portal, the natural-language assistant, notebooks (master prompt phases 1–3 and 5–10). The website's *Try it* demo runs a smaller rule set in the browser and does not call the API yet.
- The website has a desktop layout only (1200 px and wider).
- The hero video was generated with Google Flow at 640×360 and upscaled to 1080p and 4K; it is sharper but has no detail the original lacked.
- Thresholds are illustrative and need calibration on real departmental data. Every flag is an indicator for human review.
- All vendors, invoices, officials and figures are synthetic or fictional. `site-local/` contains Framer's runtime scripts as served by the published site.
