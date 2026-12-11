"""Load the synthetic dataset (one CSV per table) into typed pandas frames."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

TABLES = [
    "agreements", "base_estimates", "bid_items", "bids", "bill_deductions", "budget_allocations",
    "committee_decisions", "committee_meetings", "committee_members", "contractors", "departments",
    "districts", "estimate_items", "extensions_of_time", "fund_releases", "heads_of_account", "holidays",
    "inspections", "invoices", "item_rate_comparisons", "material_price_index", "material_recoveries",
    "measurement_book", "offices", "officials", "payments", "progress_reports", "projects", "ra_bill_items",
    "ra_bills", "sanction_orders", "schedule_of_rates", "schemes", "tenders", "variations", "works",
    "work_orders",
]

DATE_COLUMNS = {
    "active_from", "active_to", "start_date", "planned_end_date", "admin_approval_date", "closed_on",
    "approved_on", "release_date", "prepared_on", "notice_date", "bid_close_date", "bid_open_date",
    "bid_date", "meeting_date", "signed_on", "letter_date", "stipulated_start", "stipulated_completion",
    "issued_on", "measured_on", "bill_date", "period_from", "period_to", "invoice_date", "payment_date",
    "requested_on", "recovered_on", "report_date", "inspected_on", "registered_on", "blacklisted_on", "date",
}
BOOL_COLUMNS = {"is_approved", "is_blacklisted", "is_credit_item", "is_responsive", "signed", "with_penalty"}


@dataclass
class Dataset:
    frames: dict[str, pd.DataFrame] = field(default_factory=dict)

    def __getattr__(self, name: str) -> pd.DataFrame:
        try:
            return self.frames[name]
        except KeyError as exc:
            raise AttributeError(name) from exc

    def record_count(self) -> int:
        return int(sum(len(f) for f in self.frames.values()))


def _to_bool(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def load_dataset(data_dir: str | Path) -> Dataset:
    data_dir = Path(data_dir)
    ds = Dataset()
    for t in TABLES:
        path = data_dir / f"{t}.csv"
        if not path.exists():
            ds.frames[t] = pd.DataFrame()
            continue
        df = pd.read_csv(path, dtype={"bank_account": "string", "pan": "string", "gstin": "string",
                                      "invoice_no": "string", "payment_ref": "string"}, keep_default_na=True)
        for c in df.columns:
            if c in DATE_COLUMNS:
                df[c] = pd.to_datetime(df[c], errors="coerce")
            elif c in BOOL_COLUMNS:
                df[c] = _to_bool(df[c])
        ds.frames[t] = df
    # convenience: reported_expenditure is a string column in the source
    if "reported_expenditure" in ds.progress_reports:
        ds.progress_reports["reported_expenditure"] = pd.to_numeric(
            ds.progress_reports["reported_expenditure"], errors="coerce")
    return ds
