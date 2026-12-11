"""The Signal type every detector returns, plus small shared helpers."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

FAMILIES = {
    "DUP": "PAYMENT", "RULE": "PAYMENT", "STAT": "PAYMENT", "ML": "PAYMENT",
    "BUD": "BUDGET", "PROC": "PROCUREMENT", "BILL": "BILLING", "EOT": "BILLING", "VAR": "BILLING",
}


@dataclass
class Signal:
    """One reason a record may need review. Detectors never decide; they only describe."""

    entity_type: str            # table name, e.g. "invoices", "payments", "works"
    entity_id: int
    rule_code: str              # e.g. "DUP_EXACT_INVOICE"
    title: str                  # short human title
    description: str            # one plain-language sentence with the actual numbers
    severity: float = 1.0       # 0..1 strength of this signal
    evidence: dict[str, Any] = field(default_factory=dict)  # values, thresholds, related ids

    @property
    def family(self) -> str:
        if self.rule_code == "STAT_BENFORD_DEVIATION" or self.rule_code.startswith("BUD"):
            return "BUDGET"
        return FAMILIES.get(self.rule_code.split("_")[0], "OTHER")


def inr(x: float) -> str:
    """Indian digit grouping: 1234567.8 -> '₹12,34,567.80' (whole rupees when there are no paise)."""
    neg = x < 0
    x = abs(float(x))
    whole = int(x)
    paise = round((x - whole) * 100)
    if paise == 100:
        whole, paise = whole + 1, 0
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d{2})+$)", r"\1,", head)
        s = head + "," + tail
    out = "₹" + s + (f".{paise:02d}" if paise else "")
    return "-" + out if neg else out


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def related(*pairs: tuple[str, Any]) -> list[str]:
    """Evidence links in the dataset's 'table:id' form."""
    out = []
    for table, ids in pairs:
        if ids is None:
            continue
        if isinstance(ids, (list, tuple, set, pd.Series)):
            out += [f"{table}:{int(i)}" for i in ids if pd.notna(i)]
        elif pd.notna(ids):
            out.append(f"{table}:{int(ids)}")
    return out


def d(x) -> str:
    """Date as DD-MM-YYYY for descriptions."""
    return pd.Timestamp(x).strftime("%d-%m-%Y") if pd.notna(x) else "—"
