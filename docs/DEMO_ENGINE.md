# The in-browser demo engine (`framer-components/LedgerLensDemo.tsx`)

The *Try it* section runs a small, explainable version of the detection engine directly in the browser. Nothing is sent to a server. It follows the rules and scoring of [MASTER_PROMPT.md](MASTER_PROMPT.md) §4; Isolation Forest and the budget checks will live in the backend engine.

## Ingestion and validation

CSV columns (case-insensitive aliases accepted): `invoice_no, vendor, project, category, invoice_date, amount, payment_date`.
Each row is checked for empty required fields, non-numeric or non-positive amounts, impossible dates (`YYYY-MM-DD`, `DD-MM-YYYY` or `DD/MM/YYYY`) and exact copies of earlier rows. Rejected rows are listed with per-row reasons. The built-in *messy file* triggers each error.

## Rules

| Code | Logic | Weight | Strength |
|---|---|---|---|
| `DUP_EXACT_INVOICE` | Same vendor and same invoice number after removing spaces, `/`, `-`, `.` and leading zeros | 40 | 1.0 |
| `DUP_FUZZY_INVOICE` | Same vendor, invoice-number similarity ≥ 90% (Levenshtein), amount within 1%, ≤ 30 days apart | 35 | 0.8 |
| `DUP_AMOUNT_VENDOR_WINDOW` | Same vendor, project and identical amount within 15 days, different invoice number | 30 | 0.6 |
| `RULE_SPLIT_INVOICE` | ≥ 3 invoices, same vendor and project, within 7 days, each 85–100% of the ₹5,00,000 approval limit | 30 | 0.8 |
| `RULE_PAYMENT_BEFORE_INVOICE` | Payment date earlier than invoice date | 30 | 0.8 |
| `RULE_WEEKEND` | Payment on a Sunday | 15 | 0.3 |
| `RULE_ROUND_AMOUNT` | Amount ≥ ₹1,00,000 and divisible by 10,000 | 10 | 0.3 |
| `STAT_AMOUNT_OUTLIER` | Robust z-score (median / MAD) within category ≥ 3.5, category n ≥ 5 | 20 | min(1, \|z\|/7) |
| `STAT_VENDOR_SPIKE` | Amount > 3× the vendor's median of ≥ 5 earlier invoices | 15 | 0.7 |

## Scoring

```
raw   = Σ weight × strength   (one entry per rule code)
score = round(100 × (1 − e^(−raw / 60)))
band  = <30 low (not flagged) · 30–59 medium · 60–79 high · ≥80 critical
share = weight × strength / raw   (shown as % per reason)
```

The saturating curve means many weak signals never add up to certainty. Example: a round amount paid on a Sunday scores 12 and is **not** flagged.

## Synthetic sample (17 invoices) and what it plants

| Vendor (synthetic) | Planted pattern | Expected result |
|---|---|---|
| Kalinga Infra Works | Near-identical numbers `INV-2026-04411/04417`, exact duplicate `INV 2026 04417`, four bills under ₹5 L in a week | `INV-2026-04417` and its copy score 78 (high) |
| Nilgiri Roadways | Three bills under ₹5 L in four days; one paid on a Sunday | Medium |
| Mahanadi Medsupply | ₹12,40,000 against a usual ~₹1,31,000 | Medium (outlier + vendor spike) |
| Konark Learning Aids | Paid four days before the invoice date | Medium |
| Hirakud Earthmovers | Round amount, Sunday payment | Not flagged (weak signals only) |

Result on the sample: **9 of 17 flagged (2 high, 7 medium)**. Adding the *likely duplicate* test invoice (`HE 2203`) flags it and its original as exact duplicates.

## Explanation template

> Invoice INV-2026-04417 for ₹4,98,500 from Kalinga Infra Works (synthetic) scored 78/100 (high). Main reasons: (1) same vendor and invoice number as INV 2026 04417 … (43%); (2) … These are risk indicators for human review, not proof of wrongdoing.

## Review card (`framer-components/ReviewCard.tsx`)

State machine: `open → in_review` (on assign) `→ escalated → closed_valid | closed_false_positive`. Closing requires an assignee and a note of ≥ 10 characters; every action is added to the activity log with time and actor. Officials are configurable in Framer as `Name|Post` strings; defaults are fictional.
