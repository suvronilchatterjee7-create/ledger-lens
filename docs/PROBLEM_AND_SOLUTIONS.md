# Problem statement, deliverables and solution options

## Problem (Techkathon 2026 · PS 01)

Government departments and local bodies manage funds for infrastructure, welfare, education and healthcare. Weak monitoring, fragmented records and manual auditing make it hard to spot duplicate payments, unusual expenditure, inflated bills, unauthorised transactions and deviations from approved budgets early. The system must analyse financial and project records, highlight potentially irregular patterns and give evidence-based alerts for review by authorised officials. **An algorithmic alert is never proof of fraud or corruption.**

## Deliverables

**A. Working prototype with the 7 components**

| # | Component | Must do |
|---|---|---|
| 1 | Data ingestion and validation | Import CSV / Excel / database records; validate required fields, formats, duplicates |
| 2 | Duplicate-record screening | Compare invoice numbers, vendors, dates, amounts, payment references |
| 3 | Anomaly detection | Statistical / ML methods (e.g. Isolation Forest) or rule thresholds |
| 4 | Budget and expenditure analysis | Sanctioned budget, releases, expenditure, balance, deviation by project or department |
| 5 | Risk scoring with explanations | Transparent score plus the reasons that caused the flag |
| 6 | Alerts and review workflow | Authorised users review, annotate, assign and close flagged items |
| 7 | Dashboard and reports | Trends and exportable summaries for audit |

**B. Dataset:** synthetic or anonymised transactions, invoices, budgets and projects, with documented assumptions and limitations.
**C. AI-tools disclosure table:** tool, purpose, where used, team's contribution / verification (15 marks; quality of use, not number of tools).
**D. Live demo and presentation:** every member must be able to explain code, models and outputs.
**E. Hard rule:** flags are indicators for human review, not proof.

## Judging (100 marks)

Problem understanding 10 · Innovation and originality 15 · Technical implementation 20 · Use of AI tools 15 · Feasibility 10 · Social impact 15 · Presentation 10 · Scalability 5.

## Complexity analysis

| Area | Difficulty | Why |
|---|---|---|
| Ingestion, validation, dashboard | Low | Standard CRUD and charts |
| Exact duplicates | Low | Group by key fields |
| Near-duplicates (`INV-001` vs `INV001`, split bills) | Medium | Fuzzy matching and time windows |
| Anomaly detection | Medium | Easy to run, hard to make meaningful without labels |
| Explainability | Medium–High | Isolation Forest is a black box; reasons need rules or feature attribution |
| Realistic synthetic data | High (hidden risk) | No real data; planting known patterns is what lets you measure precision and recall |
| Review workflow (roles, audit trail) | Medium | Mostly engineering time |

Overall: medium technically, high on time. Polish, explainability and the demo win, not a fancy model.

## Solution options considered

1. **Best: "Ledger Lens", a full pipeline with a reason for every flag** *(chosen)*. Synthetic generator with planted anomalies; rules + fuzzy duplicates + Isolation Forest + Benford; weighted, saturating risk score with reason codes; role-based review workflow; exports. Safest route to marks on every criterion.
2. **Unique: "Follow the Money"**, a vendor–official–project graph to find shell vendors (shared bank account / PAN / address), bid rotation and circular payments, plus a local-LLM case summary that never sends data out.
3. **Risky but eye-catching: "Ground Truth"**, checking claimed physical progress against free Sentinel-2 satellite imagery (change detection), plus a natural-language query box for auditors.

Recommended demo moment: let a judge enter a duplicate invoice live and watch it get flagged with reasons (implemented in the website's *Try it* demo: *Add a test invoice → Fill a likely duplicate*).
