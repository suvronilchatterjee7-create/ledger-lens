# Ledger Lens

**AI-powered public fund misuse and financial irregularity detection: website and interactive prototype.**
Built for **Techkathon 2026 · Anti-Corruption Innovation Challenge · Problem Statement 01** (Society of Computer Science and Engineering with NSS, C.V. Raman Global University).

Ledger Lens reads budgets, invoices and payments, finds possible duplicates and unusual spending, and explains every flag so an authorised official can review it. **A flag is a reason to check, never proof.** All data in this repository is synthetic.

![Ledger Lens home page](docs/screenshots/ledger-lens-colour-full.jpg)

## What is in this repository

| Path | What it is |
|---|---|
| `site-local/` | A complete local copy of the published website (HTML, scripts, fonts, 4K hero video), ready to serve offline. |
| `tools/` | `mirror_site.py` downloads the published Framer site into `site-local/`; `serve_local.py` serves it on localhost. |
| `framer-components/` | Source of the two React code components used on the page: the **Try it** demo engine and the interactive **review card**. |
| `media/` | The 1080p hero video (the 4K version is in `site-local/_ext/framerusercontent.com/assets/`). |
| `docs/` | Problem analysis, design system, demo engine, video prompts, AI-tools disclosure, the master build prompt, and screenshots. |

## Run it locally

Requires Python 3.10+ (no packages needed).

```powershell
python -X utf8 tools\serve_local.py 8090
```

Open http://localhost:8090. To refresh the copy after re-publishing in Framer:

```powershell
python -X utf8 tools\mirror_site.py
```

## What the website does

- **Full-screen 4K hero video** of a frosted-glass "engine tower", pinned while three text cards scroll in one at a time, then a white content panel slides over it (scroll story inspired by large corporate sites).
- **Flowing green ribbons** down both sides of the page that drift in opposite directions as you scroll.
- **How it works**: the five engine steps (ingest and validate → duplicates → anomalies → score with reasons → review and report).
- **Dashboard**: sanctioned / released / spent KPIs, cumulative spend line chart, flags per month, spend against physical progress by department, and flag types.
- **Explainable review card** (working): score ring and reasons, field-by-field duplicate comparison, **assign to a named official** (fictional officers with their posts), add notes, escalate, close as valid concern or false positive with a mandatory note, and an activity log of every action.
- **Try it demo** (working, runs in the browser): load synthetic invoices or a messy file, upload a CSV, add a test invoice, run the checks, see scored flags with reasons and plain-English explanations, export flags to CSV. See [docs/DEMO_ENGINE.md](docs/DEMO_ENGINE.md).
- Working navigation (smooth scroll to sections), hover lifts, staggered entrances and scroll-linked drift.

| | |
|---|---|
| ![Video only](docs/screenshots/story-1-video-only.jpg) | ![First card](docs/screenshots/story-2-first-card.jpg) |
| ![Demo](docs/screenshots/demo-run-checks.jpg) | ![Review card](docs/screenshots/review-card-closed.jpg) |

## How the 7 required components map to the prototype

| Required component | Where it is shown |
|---|---|
| 1. Data ingestion and validation | Try it → *Load a messy file* / *Upload CSV*: required fields, dates, amounts, in-file duplicates, per-row errors |
| 2. Duplicate-record screening | Engine rules `DUP_EXACT_INVOICE`, `DUP_FUZZY_INVOICE`, `DUP_AMOUNT_VENDOR_WINDOW`; review card comparison |
| 3. Anomaly detection | Robust z-score per category, vendor spike (browser demo); Isolation Forest planned in the backend engine |
| 4. Budget and expenditure analysis | Dashboard section: sanctioned / released / spent, spend vs physical progress by department |
| 5. Risk scoring with explanations | Score = 100 × (1 − e^(−Σ weight × strength ÷ 60)), bands, % contribution per reason, explanation text |
| 6. Alerts and review workflow | Review card: assign, annotate, escalate, close (valid / false positive), activity log |
| 7. Dashboard and reports | Dashboard section; *Export CSV* of flags |

## Live and source links

- Published site: https://tame-diversity-123377.framer.app
- Design source: Framer project *Ledger Lens* (owner's workspace)

## Status and honest limitations

- This is the **website and front-end prototype**. The full FastAPI + scikit-learn engine described in [docs/MASTER_PROMPT.md](docs/MASTER_PROMPT.md) is not built yet; the browser demo implements a subset of its rules so the experience works today.
- The page has a **desktop layout only** (1200 px and wider).
- The hero video was generated with Google Flow at 640×360 and **upscaled** to 1080p and 4K (denoise, Lanczos scaling, sharpening). It is sharper, but it cannot contain detail the original never had. See the comparison images in `docs/screenshots/`.
- All vendors, invoices, officials and figures are **synthetic / fictional**.
- `site-local/` contains Framer's runtime scripts as served by the published site.

See [docs/](docs) for everything else.
