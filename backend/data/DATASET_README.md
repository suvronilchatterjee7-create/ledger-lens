# FundSight synthetic public-works finance dataset

This dataset is a fully synthetic record of public-works procurement, execution, billing, payments and budgets for an invented state, the **State of Kalinga Pradesh (Synthetic)**. It was built for a hackathon demo of a system that screens government financial records for possible irregularities and ranks them for human review. Every person, company, project, place, letter number, GSTIN, PAN and bank account is invented; nothing describes a real government, official, company or project. Irregularities are planted on purpose and listed in a separate answer key (`labels/`); a flag on a record is an indicator for review, not a finding against anyone. Data covers fiscal years 2024-25 to 2026-27 and stops on 2026-11-30. All money is INR with 2 decimals.

## Fit to the problem statement (TECHKATHON 2026, PS 01)

| PS objective / component | Where it is in this dataset |
|---|---|
| Analyse budgets, approved expenditure, invoices, payments | `budget_allocations`, `fund_releases`, `sanction_orders`, `invoices`, `payments` |
| Find possible duplicate invoices, claims, payment references | `DUP_*` codes; `invoices.invoice_no`, `payments.payment_ref` |
| Detect unusual expenditure and deviations from benchmarks | `STAT_*`, `RULE_*`, `PROC_ITEM_RATE_ABOVE_SOR` (benchmark = `schedule_of_rates`) |
| Compare sanctioned, released, reported expenditure and progress | `BUD_*` codes; `projects`, `fund_releases`, `progress_reports` |
| Explainable risk indicators | each ground-truth row has a plain-language `description` and `related_entity_ids` as evidence links |
| Data ingestion and validation | `upload_samples/clean` and `upload_samples/dirty` with `expected_errors.csv` |
| Synthetic data with documented assumptions and limits | this README, sections "Assumptions and limitations" |

## Files and row counts

| File | Rows | Contents |
|---|---:|---|
| `data/departments.csv` | 6 | Six state departments. |
| `data/districts.csv` | 12 | Twelve invented districts. |
| `data/offices.csv` | 114 | Engineering hierarchy EIC > CE/CCE > SE > EE > AE per department. |
| `data/officials.csv` | 308 | People in posts; a transfer ends one row and starts a second row for the same person. |
| `data/schemes.csv` | 20 | Funding schemes. |
| `data/heads_of_account.csv` | 40 | Budget heads. |
| `data/schedule_of_rates.csv` | 1,842 | SOR rates for 3 fiscal years; district_id blank = state-wide. |
| `data/material_price_index.csv` | 144 | Monthly price index for four materials. |
| `data/holidays.csv` | 84 | Listed public holidays (Sundays handled in logic). |
| `data/contractors.csv` | 180 | Contractor register. |
| `data/projects.csv` | 60 | Projects under schemes. |
| `data/works.csv` | 193 | Works (packages) under projects. |
| `data/budget_allocations.csv` | 180 | Budget estimate / revised estimate per project per FY. |
| `data/fund_releases.csv` | 417 | Fund release installments to projects. |
| `data/base_estimates.csv` | 213 | Base estimates (with revisions). |
| `data/estimate_items.csv` | 3,129 | Estimate line items. |
| `data/tenders.csv` | 193 | Tender notices. |
| `data/bids.csv` | 876 | Bids received. |
| `data/bid_items.csv` | 5,931 | Item rates quoted (L1 always; all bids for ~30% of tenders). |
| `data/committee_meetings.csv` | 380 | PLTC, Technical and TC-cum-EC meetings. |
| `data/committee_members.csv` | 1,807 | Members and signatures per meeting. |
| `data/committee_decisions.csv` | 449 | Recommendations per tender per committee. |
| `data/item_rate_comparisons.csv` | 1,955 | Technical committee item-by-item comparison. |
| `data/sanction_orders.csv` | 183 | Government sanction letters. |
| `data/agreements.csv` | 183 | Contract agreements. |
| `data/work_orders.csv` | 183 | Work orders. |
| `data/measurement_book.csv` | 13,394 | Measurement book entries. |
| `data/ra_bills.csv` | 1,504 | Running-account and final bills. |
| `data/ra_bill_items.csv` | 9,644 | Items billed per RA bill. |
| `data/bill_deductions.csv` | 6,296 | Statutory and other deductions per RA bill. |
| `data/invoices.csv` | 5,541 | Contractor invoices (RA and direct supply). |
| `data/payments.csv` | 5,564 | Treasury payments. |
| `data/variations.csv` | 253 | Variation orders. |
| `data/extensions_of_time.csv` | 107 | Extensions of time. |
| `data/material_recoveries.csv` | 11 | Dismantled-material credit recovery. |
| `data/progress_reports.csv` | 2,576 | Monthly progress reports per work. |
| `data/inspections.csv` | 662 | Quality inspections. |
| `labels/ground_truth.csv` | 515 |  |
| `labels/hard_negatives.csv` | 271 |  |
| `labels/anomaly_summary.csv` | 51 |  |
| `upload_samples/clean/contractors.csv` | 111 | Contractor register. |
| `upload_samples/dirty/contractors.csv` | 115 | Contractor register. |
| `upload_samples/clean/invoices.csv` | 300 | Contractor invoices (RA and direct supply). |
| `upload_samples/dirty/invoices.csv` | 304 | Contractor invoices (RA and direct supply). |
| `upload_samples/clean/payments.csv` | 300 | Treasury payments. |
| `upload_samples/dirty/payments.csv` | 304 | Treasury payments. |
| `upload_samples/clean/ra_bills.csv` | 300 | Running-account and final bills. |
| `upload_samples/dirty/ra_bills.csv` | 304 | Running-account and final bills. |
| `upload_samples/clean/fund_releases.csv` | 234 | Fund release installments to projects. |
| `upload_samples/dirty/fund_releases.csv` | 238 | Fund release installments to projects. |
| `upload_samples/dirty/expected_errors.csv` | 136 |  |

Also: `README.md`, `generate_dataset.py`.

## Data dictionary

### `data/departments.csv`
Six state departments.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `code` | string | Business code | HFW, HUD, RD, SME, WD, WR |
| `name` | string | Name | Health & Family Welfare, Housing & Urban Development, Rural Development, School & Mass Education, Water Resources, Works |

### `data/districts.csv`
Twelve invented districts.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `code` | string | Business code | AMG, DHG, HRP, KNP, MGR, NGP, PSG, RGV, RSV, SKD, SNP, VSD |
| `name` | string | Name | Ambikagarh, Dhanagiri, Hiranyapur, Kanakpur, Megharaj, Neelgiripur, Pushpagram, Rajsarovar, Ratnagiri Vale, Sonapatna, Suryakund, Vanshdhara |
| `region` | string | Region of the state | Central, Coastal, East, North, South, West |

### `data/offices.csv`
Engineering hierarchy EIC > CE/CCE > SE > EE > AE per department.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `department_id` | integer | Department (FK) |  |
| `parent_office_id` | integer | Parent office (FK to offices); blank for EIC | blank allowed |
| `level` | string | Office level in the engineering hierarchy | AE, CCE, CE, EE, EIC, SE |
| `name` | string | Name |  |
| `district_id` | integer | District (FK) |  |

### `data/officials.csv`
People in posts; a transfer ends one row and starts a second row for the same person.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `name` | string | Name |  |
| `designation` | string | Post held |  |
| `cadre` | string | Service cadre | Engineering, Finance, IAS, Law |
| `office_id` | integer | Office (FK) |  |
| `active_from` | date | First day in this post | 2016-01-04 to 2026-05-24 |
| `active_to` | date | Last day in this post; blank if still serving | 2024-08-08 to 2026-05-23; blank allowed |

### `data/schemes.csv`
Funding schemes.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `code` | string | Business code |  |
| `name` | string | Name |  |
| `department_id` | integer | Department (FK) |  |
| `funding_type` | string | Source of funds | Centrally Sponsored, Externally Aided, State Plan |
| `central_share_pct` | decimal(2) | Central government share of funding, % | 0 to 75 |

### `data/heads_of_account.csv`
Budget heads.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `code` | string | Business code |  |
| `description` | string | Description |  |
| `department_id` | integer | Department (FK) |  |

### `data/schedule_of_rates.csv`
SOR rates for 3 fiscal years; district_id blank = state-wide.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `item_code` | string | SOR item code |  |
| `description` | string | Description |  |
| `unit` | string | Unit of measurement | LS, MT, RMT, m², m³, nos |
| `category` | string | Category | civil, electrical, mechanical |
| `fiscal_year` | string | Indian fiscal year (Apr-Mar) | 2024-25, 2025-26, 2026-27 |
| `district_id` | integer | District (FK) | blank allowed |
| `rate` | decimal(2) | Rate per unit, INR | 253.9 to 2.61132e+06 |

### `data/material_price_index.csv`
Monthly price index for four materials.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `material` | string | Material | bitumen, cement, diesel, steel |
| `month` | string | Month (YYYY-MM) |  |
| `price` | decimal(2) | Price, INR | 86.25 to 66161.5 |

### `data/holidays.csv`
Listed public holidays (Sundays handled in logic).

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `date` | date | Holiday date | 2024-01-14 to 2027-12-25 |
| `name` | string | Name |  |

### `data/contractors.csv`
Contractor register.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `code` | string | Business code |  |
| `name` | string | Name |  |
| `type` | string | Type | PSU, Partnership, Proprietorship, Pvt Ltd |
| `registration_class` | string | Contractor registration class (A largest) | A, B, C, D |
| `gstin` | string | GST identification number (state code 99) |  |
| `pan` | string | Permanent account number |  |
| `bank_account` | integer | Bank account number | 1.08801e+10 to 9.66142e+14 |
| `ifsc` | string | Bank IFSC code |  |
| `address` | string | Registered address |  |
| `district_id` | integer | District (FK) |  |
| `registered_on` | date | Date of registration with the state | 2008-01-17 to 2026-10-10 |
| `is_approved` | boolean | On the approved contractor list | false, true |
| `is_blacklisted` | boolean | Currently blacklisted | false, true |
| `blacklisted_on` | date | Date of blacklisting | 2023-10-23 to 2026-05-12; blank allowed |

### `data/projects.csv`
Projects under schemes.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `code` | string | Business code |  |
| `name` | string | Name |  |
| `department_id` | integer | Department (FK) |  |
| `scheme_id` | integer | Scheme (FK) |  |
| `district_id` | integer | District (FK) |  |
| `cce_office_id` | integer | Chief Engineer / CCE office in charge (FK to offices) |  |
| `start_date` | date | Project start date | 2024-04-04 to 2025-09-16 |
| `planned_end_date` | date | Planned completion date | 2026-07-02 to 2029-02-16 |
| `status` | string | Current status | closed, ongoing |
| `sanctioned_amount` | decimal(2) | Administrative approval amount, INR | 1.4e+07 to 3.291e+08 |
| `admin_approval_no` | string | Administrative approval number |  |
| `admin_approval_date` | date | Administrative approval date | 2024-02-12 to 2025-08-18 |
| `closed_on` | date | Project closure date; blank if open | 2025-09-08 to 2026-02-19; blank allowed |

### `data/works.csv`
Works (packages) under projects.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `project_id` | integer | Project (FK) |  |
| `code` | string | Business code |  |
| `name` | string | Name |  |
| `work_type` | string | Type of work | civil, electrical, mechanical, supply |
| `estimated_cost` | decimal(2) | Basic cost of the latest base estimate, INR | 825274 to 1.53468e+08 |
| `executing_office_id` | integer | Executing EE division (FK to offices) |  |
| `status` | string | Current status | completed, in_progress, retender |

### `data/budget_allocations.csv`
Budget estimate / revised estimate per project per FY.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `department_id` | integer | Department (FK) |  |
| `project_id` | integer | Project (FK) |  |
| `head_of_account_id` | integer | Budget head (FK) |  |
| `fiscal_year` | string | Indian fiscal year (Apr-Mar) | 2024-25, 2025-26, 2026-27 |
| `budget_estimate` | decimal(2) | Budget estimate, INR | 700000 to 1.86083e+08 |
| `revised_estimate` | decimal(2) | Revised estimate, INR | 669000 to 1.84966e+08 |
| `approved_on` | date | Approval date | 2024-02-05 to 2026-03-02 |

### `data/fund_releases.csv`
Fund release installments to projects.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `project_id` | integer | Project (FK) |  |
| `release_no` | string | Release number |  |
| `sanction_order_ref` | string | Finance department release order reference |  |
| `amount` | decimal(2) | Amount, INR | 26000 to 1.00058e+08 |
| `release_date` | date | Release date | 2024-04-04 to 2026-11-09 |
| `released_by_official_id` | integer | Releasing official (FK) |  |
| `installment_no` | integer | Installment number | 1 to 11 |

### `data/base_estimates.csv`
Base estimates (with revisions).

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `prepared_by_office_id` | integer | Office that prepared the estimate (FK) |  |
| `prepared_by_official_id` | integer | Official who prepared the estimate (FK) |  |
| `prepared_on` | date | Estimate date | 2024-05-03 to 2026-04-22 |
| `total_basic_cost` | decimal(2) | Sum of item amounts (credit items subtracted), INR | 825274 to 1.53468e+08 |
| `sor_year` | string | SOR fiscal year used | 2024-25, 2025-26, 2026-27 |
| `revision_no` | integer | Estimate revision (0 = original) | 0 to 1 |

### `data/estimate_items.csv`
Estimate line items.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `estimate_id` | integer | Base estimate (FK) |  |
| `sl_no` | integer | Serial number in estimate | 1 to 22 |
| `sor_item_code` | string | SOR item code |  |
| `description` | string | Description |  |
| `unit` | string | Unit of measurement | LS, MT, RMT, m², m³, nos |
| `quantity` | decimal(3) | Quantity | 0.5 to 157966 |
| `rate` | decimal(2) | Rate per unit, INR | 269.1 to 2.48452e+06 |
| `is_credit_item` | boolean | Credit item (value subtracted, e.g. dismantled material) | false, true |
| `rate_basis` | string | How the rate was derived | As per SOR 2024-25, As per SOR 2025-26, As per SOR 2026-27, As per Works Dept. Analysis of Rate, As per supplier quotation, Derived as per Mech. Analysis of Rates, Rates decided by Deptt. |
| `amount` | decimal(2) | Amount, INR | 6901.68 to 6.75638e+07 |

### `data/tenders.csv`
Tender notices.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `tender_no` | string | Tender notice number |  |
| `mode` | string | Procurement / payment mode | LIMITED, NOMINATION, OPEN |
| `justification` | string | Justification for the mode | Administrative convenience, As per requirement, Emergency nature of work: failure of hoist machinery endangers barrage safety; PSU nominated with Government approval, Emergency nature of work: gates damaged in flood need restoration before monsoon; specialised PSU with proven capability, Emergency nature of work: power supply to pump house failed; specialised electrical PSU nominated with Government approval, Estimated value below the open-tender limit of Rs 50 lakh; limited tender among empanelled contractors; blank allowed |
| `notice_date` | date | Tender notice date | 2024-05-10 to 2026-05-22 |
| `bid_close_date` | date | Last date for bids | 2024-05-31 to 2026-06-08 |
| `bid_open_date` | date | Bid opening date | 2024-05-31 to 2026-06-08 |
| `estimated_value` | decimal(2) | Estimated basic value put to tender, INR | 825274 to 1.53468e+08 |
| `num_bids_received` | integer | Number of bids received | 1 to 8 |
| `status` | string | Current status | awarded, cancelled |

### `data/bids.csv`
Bids received.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `tender_id` | integer | Tender (FK) |  |
| `contractor_id` | integer | Contractor (FK) |  |
| `bid_date` | date | Bid submission date | 2024-05-16 to 2026-06-03 |
| `quoted_basic_amount` | decimal(2) | Quoted basic amount, INR | 849140 to 1.61117e+08 |
| `ohc_pct` | decimal(2) | Overhead % | 10 to 10 |
| `lc_pct` | decimal(2) | Labour cess % | 1 to 1 |
| `gst_pct` | decimal(2) | GST % | 18 to 18 |
| `quoted_grand_total` | decimal(2) | Quoted amount with OHC, LC and GST, INR | 1.1122e+06 to 2.1103e+08 |
| `rank` | integer | Rank among responsive bids (1 = L1) | 1 to 8; blank allowed |
| `is_responsive` | boolean | Bid found responsive | false, true |

### `data/bid_items.csv`
Item rates quoted (L1 always; all bids for ~30% of tenders).

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `bid_id` | integer | Bid (FK) |  |
| `estimate_item_id` | integer | Estimate line item (FK) |  |
| `quoted_rate` | decimal(2) | Quoted rate, INR | 242.33 to 2.40352e+06 |
| `amount` | decimal(2) | Amount, INR | 7072.88 to 6.88954e+07 |

### `data/committee_meetings.csv`
PLTC, Technical and TC-cum-EC meetings.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `committee_type` | string | Committee | PLTC, TC_CUM_EC, TECHNICAL |
| `meeting_date` | date | Meeting date | 2024-06-11 to 2026-08-05 |
| `meeting_time` | string | Meeting time (HH:MM) | 11:00, 11:30, 15:00, 16:00 |
| `venue` | string | Venue |  |
| `chair_official_id` | integer | Chair (FK to officials) |  |
| `minutes_ref` | string | Minutes reference |  |

### `data/committee_members.csv`
Members and signatures per meeting.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `meeting_id` | integer | Committee meeting (FK) |  |
| `official_id` | integer | Official (FK) |  |
| `role` | string | Role in the meeting | chair, member, member_secretary |
| `signed` | boolean | Minutes signed | false, true |
| `signed_on` | date | Signing date | 2024-06-11 to 2026-08-10; blank allowed |

### `data/committee_decisions.csv`
Recommendations per tender per committee.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `meeting_id` | integer | Committee meeting (FK) |  |
| `tender_id` | integer | Tender (FK) |  |
| `agenda_item_no` | string | Agenda item number | ITEM-01, ITEM-02, ITEM-03, ITEM-04 |
| `recommended_contractor_id` | integer | Recommended contractor (FK) |  |
| `recommended_basic_amount` | decimal(2) | Recommended basic amount, INR | 849140 to 1.41716e+08 |
| `recommended_grand_total` | decimal(2) | Recommended amount with OHC, LC, GST, INR | 1.1122e+06 to 1.85619e+08 |
| `completion_months` | integer | Completion period, months | 6 to 30 |
| `remarks` | string | Remarks | blank allowed |

### `data/item_rate_comparisons.csv`
Technical committee item-by-item comparison.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `decision_id` | integer | Technical committee decision (FK) |  |
| `estimate_item_id` | integer | Estimate line item (FK) |  |
| `offer_rate` | decimal(2) | L1 offered rate | 242.33 to 2.40352e+06 |
| `base_estimate_rate` | decimal(2) | Base estimate rate | 269.1 to 2.48452e+06 |
| `recommended_rate` | decimal(2) | Rate recommended by the committee | 242.33 to 2.40352e+06 |
| `recommended_source` | string | Which rate was recommended | base_estimate, offer |
| `remark` | string | Remark | As recommended by PLTC, Base estimate rate lower; base estimate rate recommended, Credit item: higher of offer and base estimate rate recommended, Offer rate lower; offer rate recommended |

### `data/sanction_orders.csv`
Government sanction letters.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `tender_id` | integer | Tender (FK) |  |
| `letter_no` | string | Government sanction letter number |  |
| `memo_no` | string | Memo number of the forwarded copy |  |
| `letter_date` | date | Letter date | 2024-08-16 to 2026-08-27 |
| `from_official_id` | integer | Signing finance official (FK) |  |
| `to_office_id` | integer | Addressee CCE office (FK) |  |
| `contractor_id` | integer | Contractor (FK) |  |
| `approved_basic_amount` | decimal(2) | Approved amount excluding OHC, LC, GST, INR | 849140 to 1.41716e+08 |
| `ohc_pct` | decimal(2) | Overhead % | 10 to 10 |
| `timely_completion_pct` | decimal(2) | Part of OHC tied to timely completion, % | 2 to 2 |
| `lc_pct` | decimal(2) | Labour cess % | 1 to 1 |
| `gst_pct` | decimal(2) | GST % | 18 to 18 |
| `ohc_amount` | decimal(2) | Overhead amount, INR | 84914 to 1.41716e+07 |
| `lc_amount` | decimal(2) | Labour cess amount, INR | 8491 to 1.41716e+06 |
| `gst_amount` | decimal(2) | GST amount, INR | 169658 to 2.83148e+07 |
| `grand_total` | decimal(2) | Grand total, INR | 1.1122e+06 to 1.85619e+08 |
| `amount_in_words` | string | Approved basic amount in words (Indian style) |  |
| `completion_months` | integer | Completion period, months | 6 to 30 |
| `ref_meeting_id` | integer | Final recommending meeting (FK) |  |

### `data/agreements.csv`
Contract agreements.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `sanction_order_id` | integer | Sanction order (FK) |  |
| `agreement_no` | string | Agreement number |  |
| `signed_on` | date | Signing date | 2024-08-19 to 2026-09-07 |
| `contract_value` | decimal(2) | Contract value (sanction grand total), INR | 1.1122e+06 to 1.85619e+08 |
| `stipulated_start` | date | Stipulated start | 2024-08-26 to 2026-09-14 |
| `stipulated_completion` | date | Stipulated completion | 2025-03-23 to 2028-11-01 |
| `security_deposit_pct` | decimal(2) | Security deposit % | 5 to 5 |
| `performance_guarantee_amount` | decimal(2) | Performance guarantee, INR | 33366 to 5.56858e+06 |

### `data/work_orders.csv`
Work orders.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `agreement_id` | integer | Agreement (FK) |  |
| `wo_no` | string | Work order number |  |
| `issued_on` | date | Issue date | 2024-08-27 to 2026-09-08 |
| `issued_by_official_id` | integer | Issuing EE (FK) |  |

### `data/measurement_book.csv`
Measurement book entries.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `mb_no` | string | Measurement book number |  |
| `page_no` | integer | Page number | 1 to 50 |
| `estimate_item_id` | integer | Estimate line item (FK) |  |
| `measured_on` | date | Measurement date | 2024-09-23 to 2026-11-20 |
| `measured_by_official_id` | integer | Measuring AE (FK) |  |
| `checked_by_official_id` | integer | Check-measuring EE (FK) |  |
| `quantity` | decimal(3) | Quantity | 0.001 to 24466.8 |

### `data/ra_bills.csv`
Running-account and final bills.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `agreement_id` | integer | Agreement (FK) |  |
| `bill_no` | string | Bill number (RA-n or FINAL) |  |
| `bill_date` | date | Bill date | 2024-10-14 to 2026-11-26 |
| `period_from` | date | Billing period start | 2024-09-06 to 2026-11-01 |
| `period_to` | date | Billing period end | 2024-09-30 to 2026-11-21 |
| `gross_amount` | decimal(2) | Gross amount, INR | -32101 to 3.53459e+07 |
| `cumulative_gross` | decimal(2) | Cumulative gross for the work, INR | -46724 to 1.49327e+08 |
| `total_deductions` | decimal(2) | Total deductions, INR | -3210 to 3.77977e+06 |
| `net_amount` | decimal(2) | Net amount (gross - deductions), INR | -28891 to 3.18113e+07 |
| `status` | string | Current status | paid, passed |

### `data/ra_bill_items.csv`
Items billed per RA bill.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `ra_bill_id` | integer | Running-account bill (FK); blank for direct supply |  |
| `estimate_item_id` | integer | Estimate line item (FK) |  |
| `qty_this_bill` | decimal(3) | Quantity in this bill | 0.001 to 24466.8 |
| `qty_cumulative` | decimal(3) | Cumulative quantity up to this bill | 0.001 to 89150.7 |
| `rate` | decimal(2) | Rate per unit, INR | 242.33 to 2.24895e+06 |
| `amount` | decimal(2) | Amount, INR | -951879 to 8.88121e+06 |

### `data/bill_deductions.csv`
Statutory and other deductions per RA bill.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `ra_bill_id` | integer | Running-account bill (FK); blank for direct supply |  |
| `type` | string | Type | ADVANCE_RECOVERY, GST_TDS, INCOME_TAX_TDS, LABOUR_CESS, MATERIAL_RECOVERY, PENALTY, SECURITY_DEPOSIT |
| `amount` | decimal(2) | Amount, INR | -1605 to 1.76729e+06 |

### `data/invoices.csv`
Contractor invoices (RA and direct supply).

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `invoice_no` | string | Contractor invoice number |  |
| `contractor_id` | integer | Contractor (FK) |  |
| `project_id` | integer | Project (FK) |  |
| `work_id` | integer | Work (FK) | blank allowed |
| `ra_bill_id` | integer | Running-account bill (FK); blank for direct supply | blank allowed |
| `invoice_date` | date | Invoice date | 2024-05-04 to 2026-11-30 |
| `taxable_amount` | decimal(2) | Taxable value, INR | -27204 to 2.99541e+07 |
| `gst_amount` | decimal(2) | GST amount, INR | -4897 to 5.39174e+06 |
| `total_amount` | decimal(2) | Invoice total, INR | -32101 to 3.53459e+07 |
| `description` | string | Description |  |
| `category` | string | Category | consultancy, equipment, labour, materials, services |

### `data/payments.csv`
Treasury payments.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `payment_ref` | string | UTR-like payment reference |  |
| `invoice_id` | integer | Invoice (FK) |  |
| `ra_bill_id` | integer | Running-account bill (FK); blank for direct supply | blank allowed |
| `contractor_id` | integer | Contractor (FK) |  |
| `project_id` | integer | Project (FK) |  |
| `gross_amount` | decimal(2) | Gross amount, INR | -32101 to 3.53459e+07 |
| `total_deductions` | decimal(2) | Total deductions, INR | -3210 to 3.77977e+06 |
| `net_amount` | decimal(2) | Net amount (gross - deductions), INR | -28891 to 3.18113e+07 |
| `payment_date` | date | Payment date | 2024-05-09 to 2026-11-30 |
| `mode` | string | Procurement / payment mode | NEFT, RTGS, cash, cheque |
| `approved_by_official_id` | integer | Approving official (FK) |  |
| `treasury_voucher_no` | string | Treasury voucher number |  |

### `data/variations.csv`
Variation orders.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `vo_no` | string | Variation order number | VO-01, VO-02, VO-03, VO-04, VO-05 |
| `type` | string | Type | extra_item, quantity_variation, substituted_item |
| `estimate_item_id` | integer | Estimate line item (FK) | blank allowed |
| `description` | string | Description |  |
| `qty_change` | decimal(3) | Quantity change | -1509.76 to 20996.5 |
| `amount_change` | decimal(2) | Basic amount change, INR | -1.06419e+07 to 1.28826e+07 |
| `pct_of_contract` | decimal(2) | Amount change as % of approved basic amount | -7.59 to 18.44 |
| `approved_by_official_id` | integer | Approving official (FK) |  |
| `approval_level` | string | Level that approved | CE, EE, GOVT, SE |
| `approved_on` | date | Approval date | 2024-10-21 to 2026-11-27 |
| `reason` | string | Reason | Additional quantity required as per approved drawing, Change in site conditions after detailed survey, Design modification approved by competent authority, Reduction in scope after joint inspection, Substitution due to non-availability of specified material |

### `data/extensions_of_time.csv`
Extensions of time.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `agreement_id` | integer | Agreement (FK) |  |
| `eot_no` | string | EOT number | EOT-01, EOT-02, EOT-03, EOT-04 |
| `requested_on` | date | Request date | 2025-05-28 to 2026-12-18 |
| `approved_on` | date | Approval date | 2025-06-23 to 2026-11-30 |
| `days_extended` | integer | Days extended | 15 to 97 |
| `reason` | string | Reason | contractor delay, design change, land acquisition, rain |
| `with_penalty` | boolean | Granted with penalty | false, true |

### `data/material_recoveries.csv`
Dismantled-material credit recovery.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `material` | string | Material | cast iron scrap, mixed scrap, mixed scrap (hilly/remote area) |
| `quantity_mt` | decimal(3) | Dismantled material expected to date, MT | 5.273 to 148.331 |
| `credit_rate` | decimal(2) | Credit rate per MT, INR | 26160.8 to 32975.6 |
| `expected_credit` | decimal(2) | Expected credit, INR | 137946 to 4.03374e+06 |
| `recovered_amount` | decimal(2) | Credit actually recovered, INR | 124298 to 4.03374e+06 |
| `recovered_on` | date | Last recovery date | 2025-03-10 to 2026-11-10 |

### `data/progress_reports.csv`
Monthly progress reports per work.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `project_id` | integer | Project (FK) |  |
| `work_id` | integer | Work (FK) |  |
| `report_date` | date | Report month-end | 2024-09-30 to 2026-11-30 |
| `physical_progress_pct` | decimal(2) | Physical progress % | 0 to 100 |
| `financial_progress_pct` | decimal(2) | Cumulative billed gross / contract value % | -0.58 to 123.7 |
| `reported_expenditure` | string | Expenditure reported by the division, INR |  |
| `remarks` | string | Remarks | Material mobilised; work in progress, Slow progress due to monsoon, Work completed, Work in progress, Work progressing as per schedule |

### `data/inspections.csv`
Quality inspections.

| Column | Type | Meaning | Allowed values / range |
|---|---|---|---|
| `id` | integer | Primary key |  |
| `work_id` | integer | Work (FK) |  |
| `inspected_on` | date | Inspection date | 2024-10-16 to 2026-11-30 |
| `inspector_official_id` | integer | Inspecting SE/EE (FK) |  |
| `quality_rating` | integer | Quality rating (1 poor - 5 excellent) | 1 to 5 |
| `observations` | string | Observations | Alignment and levels verified, Curing inadequate, Honeycombing observed in RCC; rectification advised, Material test reports pending, Painting thickness below specification at few locations, Quality of bricks below standard, Site safety measures adequate, Welding defects observed in joints; to be redone, Work as per approved drawings, Workmanship satisfactory |
| `defects_found` | integer | Number of defects recorded | 0 to 12 |

### `labels/ground_truth.csv`
| Column | Meaning |
|---|---|
| `entity_type` | data file the flagged record is in |
| `entity_id` | id of the flagged record |
| `anomaly_code` | planted irregularity code |
| `anomaly_family` | PROCUREMENT, BILLING, PAYMENT or BUDGET |
| `description` | plain-language reason |
| `related_entity_ids` | supporting records as `table:id;table:id` |
| `expected_band` | medium, high or critical |

### `labels/hard_negatives.csv`
`entity_type`, `entity_id`, `lookalike_of` (code it resembles), `why_legitimate`.

### `labels/anomaly_summary.csv`
`anomaly_code`, `family`, `count`, `example_ids` (up to 5 `table:id`).

### `upload_samples/`
Clean files use business codes instead of ids (`contractor_code`, `project_code`, `work_code`, `district_code`, `invoice_no`). Dirty files are the same rows with planted data-quality errors; `expected_errors.csv` has `file`, `row_number` (1 = first data row, 0 = header), `column`, `error_type` (MISSING_REQUIRED, IMPOSSIBLE_DATE, DATE_FORMAT_DD_MM_YYYY, DATE_FORMAT_DOTTED, NEGATIVE_AMOUNT, TEXT_AMOUNT, INVALID_GSTIN, INVALID_PAN, UNKNOWN_CONTRACTOR_CODE, STRAY_SPACES, DUPLICATE_ROW, ALT_HEADER), `bad_value`.

## How tables link

- `offices.department_id → departments.id`
- `offices.parent_office_id → offices.id`
- `offices.district_id → districts.id`
- `officials.office_id → offices.id`
- `schemes.department_id → departments.id`
- `heads_of_account.department_id → departments.id`
- `schedule_of_rates.district_id → districts.id`
- `contractors.district_id → districts.id`
- `projects.department_id → departments.id`
- `projects.scheme_id → schemes.id`
- `projects.district_id → districts.id`
- `projects.cce_office_id → offices.id`
- `works.project_id → projects.id`
- `works.executing_office_id → offices.id`
- `budget_allocations.department_id → departments.id`
- `budget_allocations.project_id → projects.id`
- `budget_allocations.head_of_account_id → heads_of_account.id`
- `fund_releases.project_id → projects.id`
- `fund_releases.released_by_official_id → officials.id`
- `base_estimates.work_id → works.id`
- `base_estimates.prepared_by_office_id → offices.id`
- `base_estimates.prepared_by_official_id → officials.id`
- `estimate_items.estimate_id → base_estimates.id`
- `tenders.work_id → works.id`
- `bids.tender_id → tenders.id`
- `bids.contractor_id → contractors.id`
- `bid_items.bid_id → bids.id`
- `bid_items.estimate_item_id → estimate_items.id`
- `committee_meetings.chair_official_id → officials.id`
- `committee_members.meeting_id → committee_meetings.id`
- `committee_members.official_id → officials.id`
- `committee_decisions.meeting_id → committee_meetings.id`
- `committee_decisions.tender_id → tenders.id`
- `committee_decisions.recommended_contractor_id → contractors.id`
- `item_rate_comparisons.decision_id → committee_decisions.id`
- `item_rate_comparisons.estimate_item_id → estimate_items.id`
- `sanction_orders.work_id → works.id`
- `sanction_orders.tender_id → tenders.id`
- `sanction_orders.from_official_id → officials.id`
- `sanction_orders.to_office_id → offices.id`
- `sanction_orders.contractor_id → contractors.id`
- `sanction_orders.ref_meeting_id → committee_meetings.id`
- `agreements.sanction_order_id → sanction_orders.id`
- `work_orders.agreement_id → agreements.id`
- `work_orders.issued_by_official_id → officials.id`
- `measurement_book.work_id → works.id`
- `measurement_book.estimate_item_id → estimate_items.id`
- `measurement_book.measured_by_official_id → officials.id`
- `measurement_book.checked_by_official_id → officials.id`
- `ra_bills.work_id → works.id`
- `ra_bills.agreement_id → agreements.id`
- `ra_bill_items.ra_bill_id → ra_bills.id`
- `ra_bill_items.estimate_item_id → estimate_items.id`
- `bill_deductions.ra_bill_id → ra_bills.id`
- `invoices.contractor_id → contractors.id`
- `invoices.project_id → projects.id`
- `invoices.work_id → works.id`
- `invoices.ra_bill_id → ra_bills.id`
- `payments.invoice_id → invoices.id`
- `payments.ra_bill_id → ra_bills.id`
- `payments.contractor_id → contractors.id`
- `payments.project_id → projects.id`
- `payments.approved_by_official_id → officials.id`
- `variations.work_id → works.id`
- `variations.estimate_item_id → estimate_items.id`
- `variations.approved_by_official_id → officials.id`
- `extensions_of_time.agreement_id → agreements.id`
- `material_recoveries.work_id → works.id`
- `progress_reports.project_id → projects.id`
- `progress_reports.work_id → works.id`
- `inspections.work_id → works.id`
- `inspections.inspector_official_id → officials.id`
- `labels/*.entity_type + entity_id → data/<entity_type>.csv id`
- `labels/ground_truth.related_entity_ids → "<table>:<id>" pairs separated by ";"`

## Money formula

```
base_amount        = Σ(item_qty × item_rate)   credit items subtracted; keeps paise
ohc_amount         = round_rupee(base_amount × 0.10)   (10% overhead, of which 2% for timely completion)
labour_cess_amount = round_rupee(base_amount × 0.01)
subtotal           = base_amount + ohc_amount + labour_cess_amount
gst_amount         = round_rupee(subtotal × 0.18)
grand_total        = round_rupee(subtotal + gst_amount)
```
`round_rupee` = round half up to the whole rupee.

Worked check (reproduced by the script): base 49767843.58 → OHC 4976784.00, LC 497678.00, subtotal 55242305.58, GST 9943615.00, grand total 65185921.00.

In words: "Rupees four crore ninety seven lakh sixty seven thousand eight hundred forty three and fifty eight paisa only".

RA bill gross amounts apply the same formula to the basic value billed in that bill.

## Irregularity codes

| Code | Family | Count | What it is |
|---|---|---:|---|
| `BILL_AFTER_COMPLETION_NO_EOT` | BILLING | 8 | Bill period after stipulated completion with no EOT |
| `BILL_CREDIT_NOT_RECOVERED` | BILLING | 5 | Under 50% of expected dismantled-material credit recovered |
| `BILL_CUMULATIVE_EXCEEDS_SANCTION` | BILLING | 6 | Billed basic value > approved basic + approved variations |
| `BILL_DUPLICATE_RA` | BILLING | 6 | Same items and quantities billed twice |
| `BILL_MB_MISMATCH` | BILLING | 12 | Billed qty more than measured qty for the period |
| `BILL_MISSING_DEDUCTION` | BILLING | 15 | Labour cess, income-tax TDS or GST-TDS missing or half |
| `BILL_QTY_EXCEEDS_ESTIMATE` | BILLING | 20 | Cumulative billed qty > estimate qty by >10% with no variation |
| `BILL_SAME_MEASURER_CHECKER` | BILLING | 10 | Same official measured and checked |
| `EOT_REPEATED_NO_PENALTY` | BILLING | 5 | 3+ EOTs citing contractor delay, none with penalty |
| `VAR_ABOVE_DELEGATION` | BILLING | 6 | Variation over 10% approved at EE/SE level |
| `VAR_REPEATED_SMALL` | BILLING | 4 | 4-5 variations on one work each just under the 5% SE limit |
| `BUD_IDLE_FUNDS` | BUDGET | 5 | Released > 6 months ago, < 10% spent |
| `BUD_PROGRESS_GAP` | BUDGET | 8 | Financial - physical progress >= 30 points |
| `BUD_RELEASE_EXCEEDS_SANCTION` | BUDGET | 4 | Releases > sanctioned amount |
| `BUD_REPORTED_MISMATCH` | BUDGET | 8 | Reported vs actual expenditure differ by >10% |
| `BUD_SPEND_EXCEEDS_RELEASE` | BUDGET | 6 | Payments > releases |
| `BUD_SPEND_EXCEEDS_SANCTION` | BUDGET | 4 | Payments > sanctioned amount |
| `BUD_YEAR_END_SURGE` | BUDGET | 2 | March 2026 spending > 2.5x the FY monthly average |
| `STAT_BENFORD_DEVIATION` | BUDGET | 1 | Payment leading digits skewed toward 4-6 |
| `DUP_AMOUNT_VENDOR_WINDOW` | PAYMENT | 20 | Same contractor, project and amount within 15 days, different number |
| `DUP_CROSS_PROJECT` | PAYMENT | 10 | Same contractor, amount and description billed to two projects |
| `DUP_EXACT_INVOICE` | PAYMENT | 25 | Same contractor, same invoice number after normalising |
| `DUP_FUZZY_INVOICE` | PAYMENT | 25 | Invoice number differs only in zero padding, amount within 1%, within 30 days |
| `DUP_MULTI_PAYMENT_INVOICE` | PAYMENT | 15 | Payments against one invoice exceed its amount |
| `DUP_PAYMENT_REF` | PAYMENT | 12 | Payment reference reused |
| `RULE_AFTER_PROJECT_CLOSE` | PAYMENT | 12 | Invoice and payment after project closure |
| `RULE_CASH_LARGE` | PAYMENT | 12 | Cash payment >= Rs 20,000 |
| `RULE_INVALID_IDS` | PAYMENT | 10 | GSTIN or PAN in an invalid format |
| `RULE_NEW_VENDOR_LARGE` | PAYMENT | 8 | Registered < 60 days before a first payment >= Rs 10 lakh |
| `RULE_PAYMENT_BEFORE_INVOICE` | PAYMENT | 15 | Payment dated before invoice |
| `RULE_ROUND_AMOUNT` | PAYMENT | 30 | Payment >= Rs 1 lakh and a multiple of Rs 10,000 |
| `RULE_SHARED_BANK` | PAYMENT | 6 | 2-3 contractors share bank account, PAN or address |
| `RULE_SPLIT_INVOICE` | PAYMENT | 8 | 3-4 invoices in 7 days, each 85-100% of the Rs 5 lakh approval limit |
| `RULE_UNAPPROVED_VENDOR` | PAYMENT | 12 | Paid to a contractor not on the approved list |
| `RULE_WEEKEND_HOLIDAY` | PAYMENT | 25 | Paid on a Sunday or listed holiday |
| `STAT_AMOUNT_OUTLIER` | PAYMENT | 25 | 6-14x the department-category median |
| `STAT_VENDOR_SPIKE` | PAYMENT | 15 | 3.3-4.5x the contractor's median invoice |
| `PROC_AWARD_ABOVE_ESTIMATE` | PROCUREMENT | 8 | Sanctioned basic amount 10-22% above the base estimate with no remark |
| `PROC_AWARD_TO_NON_BIDDER` | PROCUREMENT | 3 | Sanctioned contractor did not bid |
| `PROC_BID_ROTATION` | PROCUREMENT | 14 | Same 4 contractors bid together on 6-7 tenders, L1 rotates, bids within 1.5% |
| `PROC_BLACKLISTED_CONTRACTOR` | PROCUREMENT | 3 | Award after the contractor was blacklisted |
| `PROC_COMPUTATION_ERROR` | PROCUREMENT | 6 | Sanction OHC/LC/GST/total off by Rs 1,000 - Rs 5 lakh |
| `PROC_DATE_SEQUENCE` | PROCUREMENT | 5 | Sanction before TC-cum-EC meeting, or agreement before sanction |
| `PROC_ITEM_RATE_ABOVE_SOR` | PROCUREMENT | 16 | Awarded item rate 30-80% above the SOR rate |
| `PROC_MISSING_SIGNATURES` | PROCUREMENT | 4 | TC-cum-EC minutes not signed by JS Finance or JS Law |
| `PROC_NOMINATION_NO_JUSTIFICATION` | PROCUREMENT | 6 | Nomination above Rs 1 crore with blank or generic justification |
| `PROC_SHORT_BID_WINDOW` | PROCUREMENT | 6 | Open tender above Rs 2 crore with a bid window under 7 days |
| `PROC_SINGLE_BID_ACCEPTED` | PROCUREMENT | 6 | Open tender above Rs 1 crore awarded on one bid without retender |
| `PROC_TENDER_SPLITTING` | PROCUREMENT | 5 | One work split into 3-5 works just under the Rs 50 lakh limit, same contractor, within 30 days |
| `PROC_UNFAVOURABLE_RATE_CHOSEN` | PROCUREMENT | 10 | Technical committee picked the costlier rate (or lower credit rate) |
| `PROC_WORDS_MISMATCH` | PROCUREMENT | 3 | Amount in words differs from figures |

Total: 515 ground-truth rows. Group codes (tender splitting, bid rotation, split invoices, shared bank) have one row per group, with members in `related_entity_ids`. Hard negatives: 271 records that look like an irregularity but are legitimate and documented.

## Assumptions and limitations

- Distributions are synthetic and not calibrated on any real department; all thresholds (Rs 50 lakh open-tender limit, Rs 5 lakh approval limit, 10% variation delegation, 60-day new-vendor window, etc.) are illustrative.
- Secretariat posts (Additional Chief Secretary, FA-cum-Special/Additional Secretary, Joint Secretaries Finance and Law, the three EICs) are attached to each department's EIC office record, because offices only use the levels EIC/CE/CCE/SE/EE/AE.
- Delegation of variations: EE up to 2%, SE up to 5%, CE up to 10%, Government above 10% of approved basic amount.
- Payment approval: EE up to Rs 5 lakh, SE up to Rs 50 lakh, Chief Engineer / CCE above.
- Works below Rs 50 lakh are limited tenders and go through PLTC only; their awarded rates are the L1 offer rates. Larger works go PLTC → Technical → TC-cum-EC and the awarded rates are the item rates the Technical Committee recommends.
- Normal L1 item rates are SOR × 0.85-1.12 (the prompt suggested 0.92-1.12; the lower floor lets open-tender L1 bids land 3-12% below estimate). Estimate rates equal the SOR rate whatever the rate_basis label says, except planted PROC_ITEM_RATE_ABOVE_SOR items.
- Contract value = sanction grand total (with OHC, LC, GST). RA bill gross = money formula applied to the basic value of that bill; statutory deductions are taken on gross.
- The dismantled-material credit item is billed as a negative line in RA bills; `material_recoveries` compares it with the credit expected from dismantling done so far.
- BILL_CUMULATIVE_EXCEEDS_SANCTION compares billed basic value with approved basic amount plus approved variation amounts (both basic, without taxes).
- Committee meetings follow a schedule (PLTC weekly per CCE office; Technical and TC-cum-EC fortnightly per department), so one meeting can carry several agenda items.
- Holidays use fixed calendar dates every year (lunar festival dates are approximated). Payments are on Monday-Saturday; meetings and letters on Monday-Friday.
- BUD_YEAR_END_SURGE is defined on FY 2025-26, the only complete fiscal year with steady spending (FY 2024-25 is the ramp-up year, so March looks high against a low average; FY 2026-27 is incomplete). In the other departments March 2026 stays at or below 2.2x the FY average.
- Projects in the BUD_IDLE_FUNDS set had their tenders cancelled for retender, so funds released to them sit unused.
- Four projects in BUD_SPEND_EXCEEDS_SANCTION also carry BUD_SPEND_EXCEEDS_RELEASE because releases are capped at the sanction; both codes are labelled.
- A planted record can also look odd to a second rule (e.g. a large outlier invoice also looks like a contractor spike); ground truth lists the code that was planted.
- Upload samples use only records that are not in the ground truth and not linked to it.
- Name lists are hand-written; any likeness to a real person or firm is coincidental.

## Validation results

| # | Check | Result | Detail |
|---|---|---|---|
| 1 | Foreign keys resolve | PASS | 72 relationships checked; all resolve |
| 2 | Sanction money formula | PASS | worked check reproduces; 183 sanctions, 6 fail the formula, all and only PROC_COMPUTATION_ERROR rows (6) |
| 3 | Date order for clean records | PASS | 178 clean awarded works checked end to end; 0 out of order |
| 4 | Cumulative qty non-decreasing; net = gross - deductions | PASS | 0 decreasing cumulative rows; 0 net/deduction mismatches across RA bills and payments |
| 5 | Signing officials hold the designation on the date | PASS | 36450 signatures checked; all valid |
| 6 | GSTIN / PAN formats | PASS | 170 valid (format + checksum), 10 invalid = RULE_INVALID_IDS plants; all GSTINs start with state code 99 |
| 7 | Ground truth integrity | PASS | 515 labels over 51 codes; 0 dangling refs; every code has >= 3 examples except the two department-level codes the prompt sizes below 3 (BUD_YEAR_END_SURGE = 2 departments, STAT_BENFORD_DEVIATION = 1 department); other codes below 3: none; summary counts match: True |
| 8 | Hard negatives exist and are disjoint from ground truth | PASS | 271 hard negatives, overlap with ground truth: 0 |
| 9 | Determinism | PASS | see section "Determinism and runtime" below |
| 10 | Dirty files contain exactly the listed errors | PASS | 136 expected errors across 5 dirty files; cell-by-cell diff against clean: exact match |
| 11 | Runtime under 60 s | PASS | see section "Determinism and runtime" below |
| 12 | Banned words absent | PASS | no banned words in any CSV or the README |
| + | Extra: Technical committee picks the Government-favourable rate | PASS | 1955 item comparisons; 0 clean rows where recommended is worse than offer |

## How to regenerate

```
pip install numpy pandas
python generate_dataset.py            # writes ./fundsight_dataset/
python generate_dataset.py out_dir    # or a folder of your choice
```
Seed 42 gives byte-identical CSVs on every run.


## Determinism and runtime

- The script ran twice into separate folders with seed 42. SHA-256 hashes of all 51 CSV files, and the README, matched byte for byte.
- Each run took about 3-4 seconds of wall time on a 2-core cloud machine (limit: 60 s).

## Independent detector check

Separately from the script, simple rule detectors were run over the CSVs to check that clean data does not accidentally trigger planted rules. Rules covered: round amounts, Sunday/holiday payments, large cash, payment before invoice, unapproved and new vendors, payment after closure, reused payment refs, over-paid invoices, exact and same-amount duplicate invoices, split invoices, short bid windows, nominations without justification, single-bid awards, awards above estimate, variation delegation, repeated small variations, EOTs without penalty, missing deductions, billed vs measured quantities, quantities above estimate, and the four project-level budget rules. For every one of them, the detector's hits equalled the labelled records plus listed hard negatives, with no extra hits and no misses. Group codes were checked at the group level.

## Notes on sizes

- Some tables differ from the prompt's approximate sizes because they follow from the simulation rather than a fixed count: ra_bills ≈ 1,500 (prompt ~1,100), ra_bill_items ≈ 9,600, measurement_book ≈ 13,400, bill_deductions ≈ 6,300, extensions_of_time ≈ 110 (prompt ~180), progress_reports ≈ 2,600 (prompt ~4,000), bids ≈ 880 (prompt ~650).
- There are 271 hard negatives, about 0.4% of all transactional rows and about 3-5% of the records in the pools each lookalike rule screens: same invoice number from a different contractor, fixed-fee consultancy and other round amounts, small cash payments, variations within delegation or approved by Government, rain EOTs, repeat orders with different items, and emergency PSU nominations.
