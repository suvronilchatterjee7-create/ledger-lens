"""Plain-English explanations. Template mode is the default and needs no network; an optional LLM mode
rewrites the same structured reasons and falls back to the template on any failure."""
from __future__ import annotations

import json
import os
import re
import urllib.request

from .data import Dataset
from .signals import inr

DISCLAIMER = "These are risk indicators for human review, not proof of wrongdoing."
BANNED = re.compile(r"\b(fraud\w*|corrupt\w*|scam\w*|guilty)\b", re.I)
SINGULAR = {
    "invoices": "invoice", "payments": "payment", "contractors": "contractor", "projects": "project", "works": "work",
    "tenders": "tender", "sanction_orders": "sanction order", "agreements": "agreement", "ra_bills": "running-account bill",
    "ra_bill_items": "bill item", "measurement_book": "measurement entry", "estimate_items": "estimate item",
    "item_rate_comparisons": "item-rate comparison", "committee_decisions": "committee decision", "variations": "variation",
    "material_recoveries": "material recovery", "progress_reports": "progress report", "departments": "department",
}


def entity_label(ds: Dataset, etype: str, eid: int) -> str:
    """Human label for a record, e.g. 'invoice BILL-2026-00189 (₹1,20,663.05)'."""
    noun = SINGULAR.get(etype, etype.rstrip("s"))
    try:
        df = ds.frames[etype]
        r = df[df["id"] == eid].iloc[0]
    except (KeyError, IndexError):
        return f"{noun} {eid}"
    if etype == "invoices":
        return f"{noun} {r['invoice_no']} for {inr(r['total_amount'])}"
    if etype == "payments":
        return f"{noun} {r['payment_ref']} of {inr(r['gross_amount'])}"
    if etype == "ra_bills":
        return f"{noun} {r['bill_no']} of work {r['work_id']} ({inr(r['gross_amount'])})"
    for col in ("code", "tender_no", "letter_no", "agreement_no", "vo_no", "name"):
        if col in df.columns and isinstance(r.get(col), str):
            return f"{noun} {r[col]}"
    return f"{noun} {eid}"


def template_explanation(label: str, flag: dict) -> str:
    reasons = flag["reasons"][:3]
    parts = []
    for i, r in enumerate(reasons, 1):
        text = r["description"].rstrip(".")
        parts.append(f"({i}) {text[0].lower() + text[1:]} ({round(r['contribution'] * 100)}%)")
    head = f"This {label} scored {flag['risk_score']}/100 ({flag['risk_band'].capitalize()})."
    body = " Main reasons: " + "; ".join(parts) + "." if parts else ""
    return clean(f"{head}{body} {DISCLAIMER}")


def clean(text: str) -> str:
    """Language rule: never use words that imply a finding of wrongdoing."""
    return BANNED.sub("possible irregularity", text)


def llm_explanation(label: str, flag: dict) -> str | None:
    """Optional: rewrite the structured reasons with a local Ollama model. Only the reasons are sent."""
    url = os.environ.get("OLLAMA_URL")
    if not url:
        return None
    payload = {
        "model": os.environ.get("OLLAMA_MODEL", "qwen2.5:7b"), "stream": False,
        "system": ("You explain audit risk indicators in plain English for a government reviewer. Use only the facts "
                   "given. Never say fraud, corrupt, scam or guilty. Two or three sentences."),
        "prompt": json.dumps({"record": label, "score": flag["risk_score"], "band": flag["risk_band"],
                              "reasons": [{k: r[k] for k in ("title", "description", "contribution")} for r in flag["reasons"][:4]]}),
    }
    try:
        req = urllib.request.Request(url.rstrip("/") + "/api/generate", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            text = json.loads(resp.read()).get("response", "").strip()
        return clean(text.rstrip() + " " + DISCLAIMER) if text else None
    except Exception:
        return None


def explain(ds: Dataset, flag: dict, mode: str = "template") -> str:
    label = entity_label(ds, flag["entity_type"], flag["entity_id"])
    if mode == "llm":
        text = llm_explanation(label, flag)
        if text:
            return text
    return template_explanation(label, flag)
