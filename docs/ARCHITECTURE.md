# Architecture

```mermaid
flowchart LR
    A[Dataset CSVs<br/>37 tables] --> B[Loader<br/>data.py]
    B --> C1[Duplicates]
    B --> C2[Payment and contractor rules]
    B --> C3[Budget and progress]
    B --> C4[Procurement]
    B --> C5[Billing]
    B --> C6[Statistics and<br/>Isolation Forest]
    C1 & C2 & C3 & C4 & C5 & C6 --> D[Signals<br/>reason + evidence]
    D --> E[Scoring<br/>score, band, % per reason]
    E --> F[Explanation<br/>template or local LLM]
    F --> G[(SQLite<br/>runs, flags, reasons,<br/>comments, audit log)]
    G --> H[FastAPI<br/>/api/flags, /api/stats]
    H --> I[Review: assign, note,<br/>escalate, close]
    I --> G
    R[rules.yaml<br/>thresholds and weights] -.-> C1 & C2 & C3 & C4 & C5 & C6 & E
    L[Answer key<br/>labels/] -.-> M[evaluate.py<br/>docs/METRICS.md]
    E --> M
```

## Flow

1. **Load.** `data.py` reads each CSV and types dates and true/false columns.
2. **Detect.** 16 detector functions return `Signal`s: rule code, title, one-sentence description with the real numbers, severity 0–1, and evidence (values, thresholds and `table:id` links to related records). Detectors never decide; they describe.
3. **Score.** `scoring.py` groups signals by record, keeps the strongest signal per rule code, counts correlated amount statistics once, and computes `score = min(99, round(100 × (1 − e^(−Σ weight × severity / 60))))`. Bands: 30 medium, 60 high, 80 critical. Records below 30 are not flagged.
4. **Explain.** `explain.py` writes a paragraph from the top three reasons with their shares, ending "These are risk indicators for human review, not proof of wrongdoing." Optional local-LLM rewrite; a filter removes words that imply a finding.
5. **Store.** `pipeline.py` records the run (config version, thresholds, weights), inserts new flags and updates open ones. A flag a person closed stays closed unless a new rule code appears, which reopens it with a comment.
6. **Review.** The API moves flags through `open → in_review → escalated → closed_valid | closed_false_positive` (reopen allowed), requires an assignee and a note to close, and writes every action to the audit log.
7. **Evaluate.** `evaluate.py` compares signals and flags with the answer key and legitimate look-alikes. The answer key is never read by detectors.

## Website

The website (Framer, mirrored in `site-local/`) presents the product and contains a browser-only demo (`framer-components/LedgerLensDemo.tsx`) and review card (`ReviewCard.tsx`). Connecting them to this API is the next integration step (CORS already allows `localhost:8090` and the published site).
