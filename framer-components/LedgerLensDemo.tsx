import * as React from "react"
import { useEffect, useMemo, useRef, useState } from "react"
import { addPropertyControls, ControlType } from "framer"

// Ledger Lens demo: runs a small version of the detection engine in the browser on synthetic data.
// Every result is a risk indicator for human review, never proof of wrongdoing.

type Row = { invoice_no: string; vendor: string; project: string; category: string; invoice_date: string; amount: number; payment_date: string }
type Band = "low" | "medium" | "high" | "critical"
type Reason = { code: string; title: string; text: string; points: number; share: number }
type Flag = { idx: number; row: Row; score: number; band: Band; reasons: Reason[]; explanation: string }
type Rejected = { line: number; errors: string[] }
type Validation = { label: string; total: number; valid: number; rejected: Rejected[] }

const LIMIT = 500000
const W: Record<string, number> = {
    DUP_EXACT_INVOICE: 40, DUP_FUZZY_INVOICE: 35, DUP_AMOUNT_VENDOR_WINDOW: 30, RULE_SPLIT_INVOICE: 30,
    RULE_PAYMENT_BEFORE_INVOICE: 30, RULE_WEEKEND: 15, RULE_ROUND_AMOUNT: 10, STAT_AMOUNT_OUTLIER: 20, STAT_VENDOR_SPIKE: 15,
}
const TITLES: Record<string, string> = {
    DUP_EXACT_INVOICE: "Exact duplicate invoice", DUP_FUZZY_INVOICE: "Near-identical invoice", DUP_AMOUNT_VENDOR_WINDOW: "Same amount, same vendor",
    RULE_SPLIT_INVOICE: "Split under approval limit", RULE_PAYMENT_BEFORE_INVOICE: "Paid before invoice date", RULE_WEEKEND: "Sunday payment",
    RULE_ROUND_AMOUNT: "Round amount", STAT_AMOUNT_OUTLIER: "Unusual amount for category", STAT_VENDOR_SPIKE: "Spike for this vendor",
}
const STEPS = ["Validating records", "Screening duplicates", "Applying rule checks", "Running statistics", "Scoring and explaining"]

const r = (invoice_no: string, vendor: string, project: string, category: string, invoice_date: string, amount: number, payment_date: string): Row => ({ invoice_no, vendor, project, category, invoice_date, amount, payment_date })
const SAMPLE: Row[] = [
    r("INV-2026-04411", "Kalinga Infra Works", "PMGSY-KH-112", "materials", "2026-12-03", 497900, "2026-12-05"),
    r("INV-2026-04402", "Kalinga Infra Works", "PMGSY-KH-112", "materials", "2026-12-04", 489500, "2026-12-08"),
    r("INV-2026-04417", "Kalinga Infra Works", "PMGSY-KH-112", "materials", "2026-12-06", 498500, "2026-12-07"),
    r("INV 2026 04417", "Kalinga Infra Works", "PMGSY-KH-112", "materials", "2026-12-09", 498500, "2026-12-10"),
    r("NR/1187", "Nilgiri Roadways", "PWD-CT-031", "works", "2026-11-24", 489000, "2026-11-28"),
    r("NR/1188", "Nilgiri Roadways", "PWD-CT-031", "works", "2026-11-25", 476500, "2026-11-29"),
    r("NR/1190", "Nilgiri Roadways", "PWD-CT-031", "works", "2026-11-27", 492000, "2026-11-30"),
    r("MM-301", "Mahanadi Medsupply", "HLT-PR-207", "medicines", "2026-10-02", 128000, "2026-10-09"),
    r("MM-309", "Mahanadi Medsupply", "HLT-PR-207", "medicines", "2026-10-16", 135000, "2026-10-22"),
    r("MM-318", "Mahanadi Medsupply", "HLT-PR-207", "medicines", "2026-10-30", 131000, "2026-11-05"),
    r("MM-326", "Mahanadi Medsupply", "HLT-PR-207", "medicines", "2026-11-13", 142000, "2026-11-19"),
    r("MM-334", "Mahanadi Medsupply", "HLT-PR-207", "medicines", "2026-11-27", 126000, "2026-12-03"),
    r("MM-341", "Mahanadi Medsupply", "HLT-PR-207", "medicines", "2026-12-04", 1240000, "2026-12-09"),
    r("KLA-71", "Konark Learning Aids", "EDU-BL-044", "supplies", "2026-11-10", 254800, "2026-11-16"),
    r("KLA-77", "Konark Learning Aids", "EDU-BL-044", "supplies", "2026-12-08", 286400, "2026-12-04"),
    r("HE-2203", "Hirakud Earthmovers", "WR-SB-019", "equipment", "2026-11-12", 268750, "2026-11-17"),
    r("HE-2209", "Hirakud Earthmovers", "WR-SB-019", "equipment", "2026-12-01", 300000, "2026-12-06"),
]
const HEADER = "invoice_no,vendor,project,category,invoice_date,amount,payment_date"
const MESSY_CSV = [
    HEADER,
    "KLA-80,Konark Learning Aids,EDU-BL-044,supplies,02-12-2026,198000,05-12-2026",
    "KLA-81,,EDU-BL-044,supplies,03-12-2026,74000,06-12-2026",
    "HE-2215,Hirakud Earthmovers,WR-SB-019,equipment,31-13-2026,152000,02-12-2026",
    "MM-350,Mahanadi Medsupply,HLT-PR-207,medicines,04-12-2026,-45000,08-12-2026",
    "NR/1201,Nilgiri Roadways,PWD-CT-031,works,05-12-2026,abc,09-12-2026",
    "KLA-80,Konark Learning Aids,EDU-BL-044,supplies,02-12-2026,198000,05-12-2026",
    "INV-2026-04430,Kalinga Infra Works,PMGSY-KH-112,materials,07-12-2026,312000,09-12-2026",
].join("\n")
const ALIASES: Record<keyof Row, string[]> = {
    invoice_no: ["invoice_no", "invoice no", "inv no", "invoice number", "invoice"],
    vendor: ["vendor", "vendor name", "supplier"],
    project: ["project", "project code", "project_code"],
    category: ["category", "head", "type"],
    invoice_date: ["invoice_date", "invoice date", "date"],
    amount: ["amount", "invoice amount", "value", "amount (inr)"],
    payment_date: ["payment_date", "payment date", "paid on", "paid_on"],
}

// ---------- helpers ----------
const inr = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN")
const dayMs = 86400000
const toTime = (iso: string) => new Date(iso + "T00:00:00Z").getTime()
const daysBetween = (a: string, b: string) => Math.round(Math.abs(toTime(a) - toTime(b)) / dayMs)
const ddmmyyyy = (iso: string) => { const [y, m, d] = iso.split("-"); return `${d}-${m}-${y}` }
const norm = (s: string) => s.toUpperCase().replace(/[\s\/\-_.]/g, "").replace(/(\D)0+(\d)/g, "$1$2")
const median = (xs: number[]) => { const s = [...xs].sort((a, b) => a - b); const m = Math.floor(s.length / 2); return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2 }
function similarity(a: string, b: string): number {
    if (a === b) return 1
    const m = a.length, n = b.length
    if (!m || !n) return 0
    let prev = Array.from({ length: n + 1 }, (_, j) => j)
    for (let i = 1; i <= m; i++) {
        const cur = [i]
        for (let j = 1; j <= n; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1))
        prev = cur
    }
    return 1 - prev[n] / Math.max(m, n)
}
function parseDate(v: string): string | null {
    const s = v.trim()
    let y: number, m: number, d: number
    let mt = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/)
    if (mt) { y = +mt[1]; m = +mt[2]; d = +mt[3] } else {
        mt = s.match(/^(\d{1,2})[-\/](\d{1,2})[-\/](\d{4})$/)
        if (!mt) return null
        d = +mt[1]; m = +mt[2]; y = +mt[3]
    }
    const t = new Date(Date.UTC(y, m - 1, d))
    if (t.getUTCFullYear() !== y || t.getUTCMonth() !== m - 1 || t.getUTCDate() !== d) return null
    return `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`
}
function splitCsvLine(line: string): string[] {
    const out: string[] = []; let cur = "", q = false
    for (let i = 0; i < line.length; i++) {
        const ch = line[i]
        if (q) { if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++ } else if (ch === '"') q = false; else cur += ch }
        else if (ch === '"') q = true
        else if (ch === ",") { out.push(cur); cur = "" }
        else cur += ch
    }
    out.push(cur)
    return out.map((c) => c.trim())
}
function ingest(text: string, label: string): { rows: Row[]; validation: Validation } {
    const lines = text.split(/\r?\n/).filter((l) => l.trim() !== "")
    const rejected: Rejected[] = []
    if (lines.length < 2) return { rows: [], validation: { label, total: 0, valid: 0, rejected: [{ line: 1, errors: ["File has no data rows"] }] } }
    const head = splitCsvLine(lines[0]).map((h) => h.toLowerCase())
    const col: Partial<Record<keyof Row, number>> = {}
    const missing: string[] = []
    ;(Object.keys(ALIASES) as (keyof Row)[]).forEach((k) => {
        const i = head.findIndex((h) => ALIASES[k].includes(h))
        if (i >= 0) col[k] = i; else missing.push(k)
    })
    if (missing.length) return { rows: [], validation: { label, total: lines.length - 1, valid: 0, rejected: [{ line: 1, errors: ["Missing columns: " + missing.join(", ")] }] } }
    const rows: Row[] = []
    const seen = new Set<string>()
    lines.slice(1).forEach((line, i) => {
        const c = splitCsvLine(line), errors: string[] = []
        const get = (k: keyof Row) => (c[col[k] as number] ?? "").trim()
        for (const k of ["invoice_no", "vendor", "project", "invoice_date", "amount", "payment_date"] as (keyof Row)[]) if (!get(k)) errors.push(`${k.replace("_", " ")} is empty`)
        const amount = Number(get("amount").replace(/[₹,\s]/g, ""))
        if (get("amount") && (!isFinite(amount) || isNaN(amount))) errors.push(`amount “${get("amount")}” is not a number`)
        else if (get("amount") && amount <= 0) errors.push(`amount ${get("amount")} must be positive`)
        const idate = get("invoice_date") ? parseDate(get("invoice_date")) : null
        const pdate = get("payment_date") ? parseDate(get("payment_date")) : null
        if (get("invoice_date") && !idate) errors.push(`invoice date “${get("invoice_date")}” is not a real date`)
        if (get("payment_date") && !pdate) errors.push(`payment date “${get("payment_date")}” is not a real date`)
        const key = line.trim().toLowerCase()
        if (seen.has(key)) errors.push("exact copy of an earlier row in this file")
        seen.add(key)
        if (errors.length) { rejected.push({ line: i + 2, errors }); return }
        rows.push({ invoice_no: get("invoice_no"), vendor: get("vendor"), project: get("project"), category: get("category") || "general", invoice_date: idate as string, amount, payment_date: pdate as string })
    })
    return { rows, validation: { label, total: lines.length - 1, valid: rows.length, rejected } }
}

// ---------- the engine ----------
function runEngine(rows: Row[]): Flag[] {
    const signals: Record<number, Record<string, { severity: number; text: string }>> = {}
    const add = (i: number, code: string, severity: number, text: string) => {
        signals[i] = signals[i] || {}
        if (!signals[i][code] || signals[i][code].severity < severity) signals[i][code] = { severity, text }
    }
    rows.forEach((a, i) => {
        rows.forEach((b, j) => {
            if (i === j || a.vendor !== b.vendor) return
            const na = norm(a.invoice_no), nb = norm(b.invoice_no)
            if (na === nb) add(i, "DUP_EXACT_INVOICE", 1, `Same vendor and invoice number as ${b.invoice_no} (${ddmmyyyy(b.invoice_date)}) once spaces, dashes and leading zeros are ignored.`)
            else {
                const sim = similarity(na, nb)
                const amt = Math.abs(a.amount - b.amount) / Math.max(a.amount, b.amount)
                const gap = daysBetween(a.invoice_date, b.invoice_date)
                if (sim >= 0.9 && amt <= 0.01 && gap <= 30) add(i, "DUP_FUZZY_INVOICE", 0.8, `Invoice number is ${Math.round(sim * 100)}% similar to ${b.invoice_no}, amount within 1%, ${gap} days apart.`)
                if (a.project === b.project && a.amount === b.amount && gap <= 15) add(i, "DUP_AMOUNT_VENDOR_WINDOW", 0.6, `Same project and same amount (${inr(a.amount)}) as ${b.invoice_no}, ${gap} days apart.`)
            }
        })
        // split invoices just under the approval limit
        const near = (x: Row) => x.amount >= 0.85 * LIMIT && x.amount < LIMIT
        if (near(a)) {
            const group = rows.filter((x) => x.vendor === a.vendor && x.project === a.project && near(x))
            const ta = toTime(a.invoice_date)
            for (const s of group) {
                const ts = toTime(s.invoice_date)
                if (ts > ta || ta - ts > 6 * dayMs) continue
                const inWin = group.filter((x) => { const t = toTime(x.invoice_date); return t >= ts && t <= ts + 6 * dayMs })
                if (inWin.length >= 3) { add(i, "RULE_SPLIT_INVOICE", 0.8, `One of ${inWin.length} invoices from this vendor to ${a.project} within 7 days, each just under the ₹5,00,000 approval limit.`); break }
            }
        }
        if (toTime(a.payment_date) < toTime(a.invoice_date)) add(i, "RULE_PAYMENT_BEFORE_INVOICE", 0.8, `Paid on ${ddmmyyyy(a.payment_date)}, ${daysBetween(a.payment_date, a.invoice_date)} days before the invoice date ${ddmmyyyy(a.invoice_date)}.`)
        if (new Date(toTime(a.payment_date)).getUTCDay() === 0) add(i, "RULE_WEEKEND", 0.3, `Payment made on a Sunday (${ddmmyyyy(a.payment_date)}).`)
        if (a.amount >= 100000 && a.amount % 10000 === 0) add(i, "RULE_ROUND_AMOUNT", 0.3, `Round amount of ${inr(a.amount)}.`)
    })
    // statistics: robust z-score within category, and spikes against the vendor's own history
    const cats = Array.from(new Set(rows.map((x) => x.category)))
    for (const cat of cats) {
        const idx = rows.map((x, i) => (x.category === cat ? i : -1)).filter((i) => i >= 0)
        if (idx.length < 5) continue
        const vals = idx.map((i) => rows[i].amount), med = median(vals)
        const mad = median(vals.map((v) => Math.abs(v - med))) * 1.4826 || 1
        for (const i of idx) {
            const z = (rows[i].amount - med) / mad
            if (Math.abs(z) >= 3.5) add(i, "STAT_AMOUNT_OUTLIER", Math.min(1, Math.abs(z) / 7), `Amount is ${(rows[i].amount / med).toFixed(1)}× the median for “${cat}” (robust z = ${z.toFixed(1)}).`)
        }
    }
    rows.forEach((a, i) => {
        const prior = rows.filter((x, j) => j !== i && x.vendor === a.vendor && toTime(x.invoice_date) < toTime(a.invoice_date))
        if (prior.length < 5) return
        const med = median(prior.map((x) => x.amount))
        if (a.amount > 3 * med) add(i, "STAT_VENDOR_SPIKE", 0.7, `Amount is ${(a.amount / med).toFixed(1)}× this vendor’s usual invoice (median ${inr(med)}).`)
    })
    // scoring
    const flags: Flag[] = []
    Object.entries(signals).forEach(([k, sig]) => {
        const i = Number(k), row = rows[i]
        const parts = Object.entries(sig).map(([code, s]) => ({ code, text: s.text, points: W[code] * s.severity }))
        const raw = parts.reduce((t, p) => t + p.points, 0)
        const score = Math.round(100 * (1 - Math.exp(-raw / 60)))
        if (score < 30) return
        const band: Band = score >= 80 ? "critical" : score >= 60 ? "high" : "medium"
        const reasons: Reason[] = parts.sort((a, b) => b.points - a.points).map((p) => ({ code: p.code, title: TITLES[p.code], text: p.text, points: p.points, share: Math.round((p.points / raw) * 100) }))
        const main = reasons.slice(0, 3).map((x, n) => `(${n + 1}) ${x.text.charAt(0).toLowerCase() + x.text.slice(1).replace(/\.$/, "")} (${x.share}%)`).join("; ")
        const explanation = `Invoice ${row.invoice_no} for ${inr(row.amount)} from ${row.vendor} (synthetic) scored ${score}/100 (${band}). Main reasons: ${main}. These are risk indicators for human review, not proof of wrongdoing.`
        flags.push({ idx: i, row, score, band, reasons, explanation })
    })
    return flags.sort((a, b) => b.score - a.score)
}

// ---------- UI ----------
interface Props {
    accent: string; ink: string; muted: string; surface: string; line: string; deep: string
    style?: React.CSSProperties
}

/**
 * @framerSupportedLayoutWidth fixed
 * @framerSupportedLayoutHeight auto
 */
export default function LedgerLensDemo(props: Props) {
    const { accent = "#C2C73B", ink = "#1A2117", muted = "#5B6555", surface = "#F6F8EF", line = "#E3E8D7", deep = "#0D4B37", style } = props
    const BAND: Record<Band, [string, string]> = { critical: ["#8F2F22", "#F3DCD6"], high: ["#B4513A", "#F6E6DF"], medium: ["#6F7320", "#EEF0D3"], low: ["#2F8069", "#E1F3EE"] }
    const [rows, setRows] = useState<Row[]>(SAMPLE)
    const [validation, setValidation] = useState<Validation>({ label: "Synthetic sample", total: SAMPLE.length, valid: SAMPLE.length, rejected: [] })
    const [flags, setFlags] = useState<Flag[] | null>(null)
    const [step, setStep] = useState(-1)
    const [open, setOpen] = useState<number | null>(null)
    const [showForm, setShowForm] = useState(false)
    const [form, setForm] = useState({ invoice_no: "", vendor: "Hirakud Earthmovers", amount: "", invoice_date: "2026-12-10", payment_date: "2026-12-11" })
    const [notice, setNotice] = useState("")
    const timers = useRef<number[]>([])
    const fileRef = useRef<HTMLInputElement>(null)
    useEffect(() => () => timers.current.forEach((t) => clearTimeout(t)), [])

    const vendors = useMemo(() => Array.from(new Set(rows.map((x) => x.vendor))), [rows])
    const flaggedIdx = useMemo(() => new Map((flags || []).map((f) => [f.idx, f])), [flags])

    const reset = (next: Row[], v: Validation) => { setRows(next); setValidation(v); setFlags(null); setOpen(null); setStep(-1) }
    const loadSample = () => { reset(SAMPLE, { label: "Synthetic sample", total: SAMPLE.length, valid: SAMPLE.length, rejected: [] }); setNotice("") }
    const loadText = (text: string, label: string) => { const out = ingest(text, label); reset(out.rows, out.validation); setNotice(out.rows.length ? "" : "No valid rows to check.") }
    const onFile = (e: React.ChangeEvent<HTMLInputElement>) => {
        const f = e.target.files && e.target.files[0]
        if (!f) return
        if (f.size > 2_000_000) { setNotice("Please use a CSV under 2 MB for the demo."); return }
        const rd = new FileReader()
        rd.onload = () => loadText(String(rd.result || ""), f.name)
        rd.readAsText(f)
        e.target.value = ""
    }
    const run = () => {
        timers.current.forEach((t) => clearTimeout(t)); timers.current = []
        setFlags(null); setOpen(null)
        STEPS.forEach((_, n) => timers.current.push(window.setTimeout(() => setStep(n), n * 320)))
        timers.current.push(window.setTimeout(() => { const f = runEngine(rows); setFlags(f); setStep(STEPS.length); setOpen(f.length ? f[0].idx : null) }, STEPS.length * 320 + 150))
    }
    const addInvoice = () => {
        const amount = Number(form.amount.replace(/[₹,\s]/g, ""))
        const idate = parseDate(form.invoice_date), pdate = parseDate(form.payment_date)
        if (!form.invoice_no.trim() || !(amount > 0) || !idate || !pdate) { setNotice("Fill in an invoice number, a positive amount and both dates."); return }
        const like = rows.find((x) => x.vendor === form.vendor)
        const row: Row = { invoice_no: form.invoice_no.trim(), vendor: form.vendor, project: like ? like.project : "DEMO-001", category: like ? like.category : "general", invoice_date: idate, amount, payment_date: pdate }
        setRows([...rows, row]); setValidation({ ...validation, total: validation.total + 1, valid: validation.valid + 1 })
        setFlags(null); setStep(-1); setNotice(`Added ${row.invoice_no}. Press “Run checks” to see if it gets flagged.`)
    }
    const fillDuplicate = () => setForm({ invoice_no: "HE 2203", vendor: "Hirakud Earthmovers", amount: "2,68,750", invoice_date: "2026-12-10", payment_date: "2026-12-11" })
    const exportCsv = () => {
        if (!flags) return
        const esc = (s: string) => `"${s.replace(/"/g, '""')}"`
        const body = flags.map((f) => [f.row.invoice_no, f.row.vendor, f.row.project, f.row.amount, f.score, f.band, f.reasons.map((x) => x.title).join("; ")].map((v) => esc(String(v))).join(","))
        const blob = new Blob([["invoice_no,vendor,project,amount,risk_score,band,reasons", ...body].join("\n")], { type: "text/csv" })
        const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "ledger-lens-flags.csv"; a.click(); URL.revokeObjectURL(a.href)
    }

    // styles
    const font = "Inter, system-ui, sans-serif", serif = "'Instrument Serif', Georgia, serif", mono = "'Geist Mono', ui-monospace, monospace"
    const card: React.CSSProperties = { background: "#fff", border: `1px solid ${line}`, borderRadius: 20, padding: 22, minWidth: 0, display: "flex", flexDirection: "column", gap: 14 }
    const pill = (primary: boolean): React.CSSProperties => ({ border: primary ? "none" : `1px solid ${line}`, background: primary ? accent : "#fff", color: ink, borderRadius: 999, padding: "10px 18px", fontFamily: font, fontSize: 14, fontWeight: 600, cursor: "pointer", whiteSpace: "nowrap" })
    const label: React.CSSProperties = { fontFamily: font, fontSize: 13, fontWeight: 500, color: muted }
    const input: React.CSSProperties = { fontFamily: font, fontSize: 14, color: ink, border: `1px solid ${line}`, borderRadius: 10, padding: "9px 11px", background: "#fff", width: "100%", boxSizing: "border-box" }
    const th: React.CSSProperties = { textAlign: "left", fontWeight: 500, color: muted, fontSize: 12, padding: "8px 8px", borderBottom: `1px solid ${line}`, position: "sticky", top: 0, background: "#fff" }
    const td: React.CSSProperties = { padding: "8px 8px", borderBottom: `1px solid ${line}`, fontSize: 13, color: ink, whiteSpace: "nowrap" }
    const counts = flags ? { crit: flags.filter((f) => f.band === "critical").length, high: flags.filter((f) => f.band === "high").length, med: flags.filter((f) => f.band === "medium").length } : null

    return (
        <div style={{ ...style, fontFamily: font, color: ink, display: "flex", flexDirection: "column", gap: 16 }}>
            {/* top bar */}
            <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center", justifyContent: "space-between", background: surface, border: `1px solid ${line}`, borderRadius: 20, padding: "14px 16px" }}>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                    <button style={pill(false)} onClick={loadSample}>Load synthetic invoices</button>
                    <button style={pill(false)} onClick={() => loadText(MESSY_CSV, "messy_upload.csv")}>Load a messy file</button>
                    <button style={pill(false)} onClick={() => fileRef.current && fileRef.current.click()}>Upload CSV</button>
                    <input ref={fileRef} type="file" accept=".csv,text/csv" onChange={onFile} style={{ display: "none" }} />
                    <button style={pill(false)} onClick={() => setShowForm(!showForm)}>{showForm ? "Hide test invoice" : "Add a test invoice"}</button>
                </div>
                <button style={{ ...pill(true), padding: "12px 26px", fontSize: 15 }} onClick={run} disabled={rows.length === 0}>Run checks</button>
            </div>

            {showForm && (
                <div style={{ ...card, flexDirection: "row", flexWrap: "wrap", alignItems: "flex-end", gap: 12 }}>
                    {([["Invoice no", "invoice_no", "e.g. HE 2203"], ["Amount (₹)", "amount", "e.g. 2,68,750"], ["Invoice date", "invoice_date", "YYYY-MM-DD"], ["Payment date", "payment_date", "YYYY-MM-DD"]] as const).map(([l, k, ph]) => (
                        <label key={k} style={{ display: "flex", flexDirection: "column", gap: 6, flex: "1 1 150px" }}>
                            <span style={label}>{l}</span>
                            <input style={input} value={(form as any)[k]} placeholder={ph} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
                        </label>
                    ))}
                    <label style={{ display: "flex", flexDirection: "column", gap: 6, flex: "1 1 190px" }}>
                        <span style={label}>Vendor</span>
                        <select style={input} value={form.vendor} onChange={(e) => setForm({ ...form, vendor: e.target.value })}>
                            {vendors.map((v) => <option key={v}>{v}</option>)}
                        </select>
                    </label>
                    <div style={{ display: "flex", gap: 8 }}>
                        <button style={pill(false)} onClick={fillDuplicate}>Fill a likely duplicate</button>
                        <button style={{ ...pill(false), background: deep, color: "#fff", border: "none" }} onClick={addInvoice}>Add to records</button>
                    </div>
                </div>
            )}
            {notice && <div style={{ fontSize: 14, color: muted, padding: "0 4px" }}>{notice}</div>}

            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(440px, 1fr))", gap: 16, alignItems: "start" }}>
                {/* records */}
                <div style={card}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 8 }}>
                        <span style={{ fontSize: 16, fontWeight: 600 }}>Records</span>
                        <span style={{ fontFamily: mono, fontSize: 12, color: muted }}>{validation.label}</span>
                    </div>
                    <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                        <span style={{ fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 999, background: "#E1F3EE", color: "#2F8069" }}>{validation.valid} valid</span>
                        <span style={{ fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 999, background: validation.rejected.length ? "#F6E6DF" : surface, color: validation.rejected.length ? "#B4513A" : muted }}>{validation.rejected.length} rejected</span>
                    </div>
                    {validation.rejected.length > 0 && (
                        <div style={{ background: "#FBF3F0", border: "1px solid #F1D9D1", borderRadius: 12, padding: "10px 12px", display: "flex", flexDirection: "column", gap: 6 }}>
                            {validation.rejected.map((rj) => (
                                <div key={rj.line} style={{ fontSize: 13, color: "#7E3A2A" }}><span style={{ fontFamily: mono }}>Row {rj.line}</span> · {rj.errors.join("; ")}</div>
                            ))}
                        </div>
                    )}
                    <div style={{ maxHeight: 420, overflow: "auto", borderRadius: 12, border: `1px solid ${line}` }}>
                        <table style={{ width: "100%", borderCollapse: "collapse" }}>
                            <thead><tr><th style={th}>Invoice</th><th style={th}>Vendor</th><th style={th}>Date</th><th style={{ ...th, textAlign: "right" }}>Amount</th><th style={th}>Paid</th></tr></thead>
                            <tbody>
                                {rows.map((x, i) => {
                                    const f = flaggedIdx.get(i)
                                    return (
                                        <tr key={i} onClick={() => f && setOpen(i)} style={{ background: f ? BAND[f.band][1] : "transparent", cursor: f ? "pointer" : "default" }}>
                                            <td style={{ ...td, fontFamily: mono, fontSize: 12 }}>{x.invoice_no}</td>
                                            <td style={{ ...td, whiteSpace: "normal", minWidth: 120 }}>{x.vendor}</td>
                                            <td style={{ ...td, fontFamily: mono, fontSize: 12 }}>{ddmmyyyy(x.invoice_date)}</td>
                                            <td style={{ ...td, fontFamily: mono, fontSize: 12, textAlign: "right" }}>{inr(x.amount)}</td>
                                            <td style={{ ...td, fontFamily: mono, fontSize: 12 }}>{ddmmyyyy(x.payment_date)}</td>
                                        </tr>
                                    )
                                })}
                            </tbody>
                        </table>
                    </div>
                    <span style={{ fontSize: 12, color: muted }}>All vendors and invoices are synthetic. Nothing leaves your browser.</span>
                </div>

                {/* results */}
                <div style={card}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                        <span style={{ fontSize: 16, fontWeight: 600 }}>Flags for review</span>
                        {flags && flags.length > 0 && <button style={{ ...pill(false), padding: "6px 12px", fontSize: 12 }} onClick={exportCsv}>Export CSV</button>}
                    </div>
                    {step >= 0 && step < STEPS.length && (
                        <div style={{ display: "flex", flexDirection: "column", gap: 8, padding: "8px 0" }}>
                            {STEPS.map((s, n) => (
                                <div key={s} style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 14, color: n <= step ? ink : "#A8B0A0", transition: "color .3s" }}>
                                    <span style={{ width: 10, height: 10, borderRadius: 99, background: n < step ? "#6DC1AB" : n === step ? accent : line, transition: "background .3s" }} />{s}
                                </div>
                            ))}
                        </div>
                    )}
                    {step === -1 && (
                        <div style={{ padding: "28px 8px", textAlign: "center", color: muted, fontSize: 15, lineHeight: 1.5 }}>
                            <div style={{ fontFamily: serif, fontSize: 30, color: ink, marginBottom: 8 }}>Ready when you are.</div>
                            Press <b style={{ color: ink }}>Run checks</b> to screen {rows.length} records for duplicates, split bills, timing issues and unusual amounts.
                        </div>
                    )}
                    {flags && (
                        <>
                            <div style={{ display: "flex", gap: 18, alignItems: "flex-end", flexWrap: "wrap" }}>
                                <div><div style={{ fontFamily: serif, fontSize: 44, lineHeight: 1 }}>{flags.length}</div><div style={label}>of {rows.length} records flagged</div></div>
                                {counts && (
                                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap", paddingBottom: 4 }}>
                                        {counts.crit > 0 && <span style={{ fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 99, background: BAND.critical[1], color: BAND.critical[0] }}>{counts.crit} critical</span>}
                                        <span style={{ fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 99, background: BAND.high[1], color: BAND.high[0] }}>{counts.high} high</span>
                                        <span style={{ fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 99, background: BAND.medium[1], color: BAND.medium[0] }}>{counts.med} medium</span>
                                    </div>
                                )}
                            </div>
                            {flags.length === 0 && <div style={{ fontSize: 14, color: muted }}>No record scored 30 or more. Weak signals alone never raise a flag.</div>}
                            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                                {flags.map((f) => {
                                    const [fg, bg] = BAND[f.band], isOpen = open === f.idx
                                    return (
                                        <div key={f.idx} style={{ border: `1px solid ${isOpen ? fg : line}`, borderRadius: 14, overflow: "hidden", transition: "border-color .2s" }}>
                                            <button onClick={() => setOpen(isOpen ? null : f.idx)} style={{ all: "unset", boxSizing: "border-box", width: "100%", display: "flex", gap: 12, alignItems: "center", padding: "10px 12px", cursor: "pointer", background: isOpen ? bg : "#fff" }}>
                                                <span style={{ minWidth: 44, height: 44, borderRadius: 12, background: bg, color: fg, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", border: isOpen ? `1px solid ${fg}` : "none" }}>
                                                    <span style={{ fontFamily: mono, fontWeight: 600, fontSize: 16, lineHeight: 1 }}>{f.score}</span>
                                                    <span style={{ fontSize: 9, fontWeight: 700, textTransform: "uppercase", letterSpacing: ".04em" }}>{f.band}</span>
                                                </span>
                                                <span style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0, flex: 1 }}>
                                                    <span style={{ fontFamily: mono, fontSize: 13, fontWeight: 500 }}>{f.row.invoice_no} · {inr(f.row.amount)}</span>
                                                    <span style={{ fontSize: 13, color: muted, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{f.row.vendor} · {f.reasons[0].title}</span>
                                                </span>
                                                <span style={{ fontSize: 18, color: muted, transform: isOpen ? "rotate(90deg)" : "none", transition: "transform .2s" }}>›</span>
                                            </button>
                                            {isOpen && (
                                                <div style={{ padding: "12px 14px 14px", display: "flex", flexDirection: "column", gap: 10, background: "#fff" }}>
                                                    {f.reasons.map((x) => (
                                                        <div key={x.code} style={{ display: "flex", flexDirection: "column", gap: 5 }}>
                                                            <div style={{ display: "flex", justifyContent: "space-between", gap: 8, fontSize: 13 }}><b style={{ fontWeight: 600 }}>{x.title}</b><span style={{ fontFamily: mono, color: muted }}>{x.share}%</span></div>
                                                            <div style={{ height: 6, borderRadius: 99, background: surface }}><div style={{ width: `${x.share}%`, height: 6, borderRadius: 99, background: fg, transition: "width .5s" }} /></div>
                                                            <div style={{ fontSize: 13, color: muted, lineHeight: 1.45 }}>{x.text}</div>
                                                        </div>
                                                    ))}
                                                    <div style={{ marginTop: 4, padding: "12px 14px", borderRadius: 12, background: surface, fontSize: 13.5, lineHeight: 1.55, color: ink }}>{f.explanation}</div>
                                                </div>
                                            )}
                                        </div>
                                    )
                                })}
                            </div>
                            <span style={{ fontSize: 12, color: muted }}>Score = 100 × (1 − e^(−Σ weight × strength ÷ 60)). Flags start at 30. A flag is a reason to check, never proof.</span>
                        </>
                    )}
                </div>
            </div>
        </div>
    )
}

addPropertyControls(LedgerLensDemo, {
    accent: { type: ControlType.Color, title: "Accent", defaultValue: "#C2C73B" },
    ink: { type: ControlType.Color, title: "Ink", defaultValue: "#1A2117" },
    muted: { type: ControlType.Color, title: "Muted", defaultValue: "#5B6555" },
    surface: { type: ControlType.Color, title: "Surface", defaultValue: "#F6F8EF" },
    line: { type: ControlType.Color, title: "Line", defaultValue: "#E3E8D7" },
    deep: { type: ControlType.Color, title: "Deep green", defaultValue: "#0D4B37" },
})
