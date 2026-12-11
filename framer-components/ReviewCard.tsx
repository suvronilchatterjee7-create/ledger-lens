import * as React from "react"
import { useEffect, useMemo, useRef, useState } from "react"
import { addPropertyControls, ControlType } from "framer"

// Interactive review card: assign a flag to an official, add notes, escalate and close it.
// Every action is written to the activity log. All people and records are fictional.

type Status = "open" | "in_review" | "escalated" | "closed_valid" | "closed_false_positive"
type Official = { name: string; post: string }
type LogItem = { time: string; who: string; text: string }

const STATUS: Record<Status, { label: string; fg: string; bg: string }> = {
    open: { label: "Open", fg: "#B4513A", bg: "#F6E6DF" },
    in_review: { label: "In review", fg: "#6F7320", bg: "#EEF0D3" },
    escalated: { label: "Escalated", fg: "#8F2F22", bg: "#F3DCD6" },
    closed_valid: { label: "Closed · valid concern", fg: "#0D4B37", bg: "#DCEFE6" },
    closed_false_positive: { label: "Closed · false positive", fg: "#2F8069", bg: "#E1F3EE" },
}
const DEFAULT_OFFICIALS = [
    "Smt. Ananya Mishra|District Audit Officer, Khordha",
    "Shri Bikash Pradhan|Executive Engineer, Rural Works Division",
    "Dr. Sasmita Behera|Joint Secretary (Finance)",
    "Shri Rakesh Sahoo|Block Development Officer, Balipatna",
    "Smt. Priyanka Nayak|Vigilance Officer, Rural Development",
    "Shri Debashis Panda|Deputy Director, Local Fund Audit",
]
const REASONS: [string, string][] = [
    ["+38", "Same vendor and amount, 3 days apart"],
    ["+22", "Invoice text 94% similar"],
    ["+18", "Just under the ₹5 lakh limit"],
    ["+14", "Outlier for this vendor (Isolation Forest)"],
]
const COMPARE: [string, string, string, boolean][] = [
    ["Vendor", "V-1042", "V-1042", true],
    ["Amount", "₹4,98,500", "₹4,98,500", true],
    ["Date", "06 Dec", "03 Dec", false],
    ["Bank a/c", "•• 4410", "•• 4410", true],
]
const initials = (n: string) => n.replace(/^(Smt\.|Shri|Dr\.)\s*/, "").split(/\s+/).map((w) => w[0]).slice(0, 2).join("")
const now = () => { const d = new Date(); return d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false }) }
const START_LOG: LogItem[] = [{ time: "10:12", who: "Ledger Lens engine", text: "Flag raised: score 92, four reasons recorded." }]

interface Props { officials: string[]; reviewer: string; accent: string; deep: string; style?: React.CSSProperties }

/**
 * @framerSupportedLayoutWidth fixed
 * @framerSupportedLayoutHeight auto
 */
export default function ReviewCard(props: Props) {
    const { officials = DEFAULT_OFFICIALS, reviewer = "S. Das (Reviewer)", accent = "#C2C73B", deep = "#0D4B37", style } = props
    const people: Official[] = useMemo(() => (officials && officials.length ? officials : DEFAULT_OFFICIALS).map((s) => { const [name, post] = s.split("|"); return { name: (name || "").trim(), post: (post || "").trim() } }), [officials])
    const [status, setStatus] = useState<Status>("open")
    const [assignee, setAssignee] = useState<Official | null>(null)
    const [panel, setPanel] = useState<"" | "assign" | "note" | "close">("")
    const [query, setQuery] = useState("")
    const [note, setNote] = useState("")
    const [closeKind, setCloseKind] = useState<"closed_valid" | "closed_false_positive">("closed_valid")
    const [log, setLog] = useState<LogItem[]>(START_LOG)
    const [toast, setToast] = useState("")
    const tRef = useRef<number | null>(null)
    useEffect(() => () => { if (tRef.current) clearTimeout(tRef.current) }, [])

    const ink = "#1A2117", muted = "#5B6555", line = "#E3E8D7", surface = "#F6F8EF"
    const font = "Inter, system-ui, sans-serif", mono = "'Geist Mono', ui-monospace, monospace"
    const closed = status === "closed_valid" || status === "closed_false_positive"
    const say = (m: string) => { setToast(m); if (tRef.current) clearTimeout(tRef.current); tRef.current = window.setTimeout(() => setToast(""), 2600) }
    const push = (text: string, who = reviewer) => setLog((l) => [{ time: now(), who, text }, ...l])

    const assign = (p: Official) => {
        setAssignee(p); setPanel(""); setQuery("")
        if (status === "open") setStatus("in_review")
        push(`Assigned to ${p.name}, ${p.post}.${status === "open" ? " Status: Open → In review." : ""}`)
        say(`Assigned to ${p.name}`)
    }
    const saveNote = () => {
        if (note.trim().length < 3) { say("Write a short note first"); return }
        push(`Note: “${note.trim()}”`); setNote(""); setPanel(""); say("Note added to the log")
    }
    const escalate = () => {
        if (status !== "in_review") { say(status === "open" ? "Assign the flag before escalating it" : "Only a flag in review can be escalated"); return }
        setStatus("escalated"); push("Escalated to the vigilance cell. Status: In review → Escalated."); say("Flag escalated")
    }
    const close = () => {
        if (!assignee) { say("Assign the flag before closing it"); return }
        if (note.trim().length < 10) { say("A closing note of at least 10 characters is required"); return }
        setStatus(closeKind); push(`Closed as ${closeKind === "closed_valid" ? "a valid concern" : "a false positive"}. Note: “${note.trim()}”`)
        setNote(""); setPanel(""); say("Flag closed and logged")
    }
    const reopen = () => { setStatus(assignee ? "in_review" : "open"); push("Reopened for further review."); say("Flag reopened") }
    const reset = () => { setStatus("open"); setAssignee(null); setPanel(""); setNote(""); setLog(START_LOG); say("Demo reset") }

    const pill = (primary: boolean, disabled = false): React.CSSProperties => ({ display: "inline-flex", alignItems: "center", gap: 8, border: primary ? "none" : `1px solid ${line}`, background: primary ? accent : "#fff", color: ink, borderRadius: 999, padding: "12px 20px", fontFamily: font, fontSize: 15, fontWeight: 600, cursor: disabled ? "not-allowed" : "pointer", opacity: disabled ? 0.45 : 1, transition: "transform .15s, box-shadow .15s" })
    const lift = { onMouseEnter: (e: React.MouseEvent<HTMLButtonElement>) => { e.currentTarget.style.transform = "translateY(-2px)"; e.currentTarget.style.boxShadow = "0 6px 16px rgba(26,33,23,.08)" }, onMouseLeave: (e: React.MouseEvent<HTMLButtonElement>) => { e.currentTarget.style.transform = "none"; e.currentTarget.style.boxShadow = "none" } }
    const filtered = people.filter((p) => (p.name + " " + p.post).toLowerCase().includes(query.toLowerCase()))
    const st = STATUS[status]
    const R = 40, C = 2 * Math.PI * R

    return (
        <div style={{ ...style, fontFamily: font, color: ink, background: surface, border: `1px solid ${line}`, borderRadius: 22, padding: 26, display: "flex", flexDirection: "column", gap: 18, position: "relative", boxSizing: "border-box" }}>
            {/* header */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 10 }}>
                <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontFamily: mono, fontSize: 17, fontWeight: 500 }}>INV-2026-04417</span>
                    <span style={{ fontSize: 13, color: muted }}>V-1042 · Rural Development · ₹4,98,500</span>
                </div>
                <span style={{ fontSize: 13, fontWeight: 600, padding: "6px 12px", borderRadius: 999, background: st.bg, color: st.fg, whiteSpace: "nowrap", transition: "all .3s" }}>{st.label}</span>
            </div>

            {/* score + reasons */}
            <div style={{ display: "flex", gap: 22, alignItems: "flex-start" }}>
                <svg width="104" height="104" viewBox="0 0 104 104" style={{ flex: "none" }}>
                    <circle cx="52" cy="52" r={R} fill="none" stroke={line} strokeWidth="8" />
                    <circle cx="52" cy="52" r={R} fill="none" stroke="#B4513A" strokeWidth="8" strokeLinecap="round" strokeDasharray={`${(C * 0.92).toFixed(1)} ${C.toFixed(1)}`} transform="rotate(-90 52 52)" />
                    <text x="52" y="60" textAnchor="middle" fontFamily="Instrument Serif, serif" fontSize="34" fill={ink}>92</text>
                </svg>
                <div style={{ display: "flex", flexDirection: "column", gap: 8, flex: 1, minWidth: 0 }}>
                    {REASONS.map(([p, t]) => (
                        <div key={t} style={{ display: "flex", gap: 10, padding: "8px 12px", borderRadius: 10, background: "#fff", border: `1px solid ${line}`, fontSize: 13 }}>
                            <span style={{ fontFamily: mono, color: "#B4513A", width: 30, flex: "none" }}>{p}</span><span>{t}</span>
                        </div>
                    ))}
                </div>
            </div>

            {/* compare */}
            <div style={{ background: "#fff", border: `1px solid ${line}`, borderRadius: 14, overflow: "hidden" }}>
                {[["Field", "This invoice", "Earlier invoice", null] as [string, string, string, boolean | null], ...COMPARE].map(([f, a, b, m], i) => (
                    <div key={f} style={{ display: "flex", gap: 10, padding: "9px 14px", borderBottom: i === COMPARE.length ? "none" : `1px solid ${line}`, fontSize: 12, fontWeight: m === null ? 600 : 400 }}>
                        <span style={{ width: 92, color: muted }}>{f}</span>
                        <span style={{ flex: 1, fontFamily: m === null ? font : mono }}>{a}</span>
                        <span style={{ flex: 1, fontFamily: m === null ? font : mono }}>{b}</span>
                        <span style={{ width: 52, textAlign: "right", fontWeight: 500, color: m ? ink : "#9AA391" }}>{m === null ? "" : m ? "Match" : "Differs"}</span>
                    </div>
                ))}
            </div>

            {/* assignee */}
            <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "10px 14px", borderRadius: 14, background: "#fff", border: `1px solid ${line}` }}>
                <span style={{ width: 36, height: 36, borderRadius: 999, background: assignee ? deep : surface, color: assignee ? "#fff" : muted, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 13, fontWeight: 600, flex: "none" }}>{assignee ? initials(assignee.name) : "?"}</span>
                <span style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
                    <span style={{ fontSize: 14, fontWeight: 600 }}>{assignee ? assignee.name : "Not assigned yet"}</span>
                    <span style={{ fontSize: 12, color: muted }}>{assignee ? assignee.post : "Assign this flag to an official to start the review"}</span>
                </span>
            </div>

            {/* actions */}
            {!closed ? (
                <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                    <button style={pill(false)} {...lift} onClick={() => setPanel(panel === "assign" ? "" : "assign")}>{assignee ? "Reassign" : "Assign"}</button>
                    <button style={pill(false)} {...lift} onClick={() => setPanel(panel === "note" ? "" : "note")}>Add note</button>
                    <button style={pill(false, status !== "in_review")} {...lift} onClick={escalate}>Escalate</button>
                    <button style={pill(true)} {...lift} onClick={() => setPanel(panel === "close" ? "" : "close")}>Close as reviewed</button>
                </div>
            ) : (
                <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                    <button style={pill(false)} {...lift} onClick={reopen}>Reopen</button>
                    <button style={pill(false)} {...lift} onClick={reset}>Reset demo</button>
                </div>
            )}

            {panel === "assign" && (
                <div style={{ background: "#fff", border: `1px solid ${line}`, borderRadius: 16, padding: 12, display: "flex", flexDirection: "column", gap: 8, boxShadow: "0 12px 32px rgba(26,33,23,.08)" }}>
                    <input autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search officials or posts" style={{ fontFamily: font, fontSize: 14, border: `1px solid ${line}`, borderRadius: 10, padding: "9px 12px", outline: "none" }} />
                    <div style={{ display: "flex", flexDirection: "column", gap: 2, maxHeight: 250, overflowY: "auto" }}>
                        {filtered.map((p) => (
                            <button key={p.name} onClick={() => assign(p)} style={{ all: "unset", cursor: "pointer", display: "flex", alignItems: "center", gap: 12, padding: "8px 10px", borderRadius: 10, background: assignee && assignee.name === p.name ? surface : "transparent" }}
                                onMouseEnter={(e) => (e.currentTarget.style.background = surface)} onMouseLeave={(e) => (e.currentTarget.style.background = assignee && assignee.name === p.name ? surface : "transparent")}>
                                <span style={{ width: 32, height: 32, borderRadius: 999, background: "#E1F3EE", color: deep, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 12, fontWeight: 600, flex: "none" }}>{initials(p.name)}</span>
                                <span style={{ display: "flex", flexDirection: "column" }}><span style={{ fontSize: 14, fontWeight: 600 }}>{p.name}</span><span style={{ fontSize: 12, color: muted }}>{p.post}</span></span>
                            </button>
                        ))}
                        {filtered.length === 0 && <span style={{ fontSize: 13, color: muted, padding: 8 }}>No official matches “{query}”.</span>}
                    </div>
                    <span style={{ fontSize: 11, color: "#9AA391", padding: "0 4px" }}>Names and posts are fictional, for demonstration.</span>
                </div>
            )}
            {(panel === "note" || panel === "close") && (
                <div style={{ background: "#fff", border: `1px solid ${line}`, borderRadius: 16, padding: 14, display: "flex", flexDirection: "column", gap: 10 }}>
                    {panel === "close" && (
                        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                            {(["closed_valid", "closed_false_positive"] as const).map((k) => (
                                <button key={k} onClick={() => setCloseKind(k)} style={{ ...pill(false), padding: "8px 14px", fontSize: 13, background: closeKind === k ? STATUS[k].bg : "#fff", color: closeKind === k ? STATUS[k].fg : ink, borderColor: closeKind === k ? STATUS[k].fg : line }}>{k === "closed_valid" ? "Valid concern" : "False positive"}</button>
                            ))}
                        </div>
                    )}
                    <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} placeholder={panel === "close" ? "Closing note (required), e.g. Duplicate confirmed with the block office; recovery initiated." : "e.g. Requested both delivery challans and the measurement book."} style={{ fontFamily: font, fontSize: 14, border: `1px solid ${line}`, borderRadius: 10, padding: "10px 12px", resize: "vertical", outline: "none" }} />
                    <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
                        <button style={{ ...pill(false), padding: "9px 16px", fontSize: 14 }} onClick={() => setPanel("")}>Cancel</button>
                        <button style={{ ...pill(false), padding: "9px 16px", fontSize: 14, background: deep, color: "#fff", border: "none" }} onClick={panel === "close" ? close : saveNote}>{panel === "close" ? "Close flag" : "Save note"}</button>
                    </div>
                </div>
            )}

            {/* activity log */}
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <span style={{ fontSize: 13, fontWeight: 600 }}>Activity log</span>
                <div style={{ display: "flex", flexDirection: "column", gap: 0, maxHeight: 190, overflowY: "auto" }}>
                    {log.map((l, i) => (
                        <div key={log.length - i} style={{ display: "flex", gap: 12, padding: "8px 0", borderTop: i ? `1px solid ${line}` : "none", fontSize: 13 }}>
                            <span style={{ fontFamily: mono, fontSize: 12, color: "#9AA391", width: 40, flex: "none" }}>{l.time}</span>
                            <span style={{ display: "flex", flexDirection: "column", gap: 1 }}><span style={{ fontWeight: 500 }}>{l.who}</span><span style={{ color: muted }}>{l.text}</span></span>
                        </div>
                    ))}
                </div>
            </div>

            {toast && <div style={{ position: "absolute", left: "50%", bottom: -18, transform: "translateX(-50%)", background: ink, color: "#fff", fontSize: 13, padding: "9px 16px", borderRadius: 999, whiteSpace: "nowrap", boxShadow: "0 8px 20px rgba(0,0,0,.15)" }}>{toast}</div>}
        </div>
    )
}

addPropertyControls(ReviewCard, {
    officials: { type: ControlType.Array, title: "Officials", control: { type: ControlType.String, placeholder: "Name|Post" }, defaultValue: DEFAULT_OFFICIALS },
    reviewer: { type: ControlType.String, title: "Reviewer", defaultValue: "S. Das (Reviewer)" },
    accent: { type: ControlType.Color, title: "Accent", defaultValue: "#C2C73B" },
    deep: { type: ControlType.Color, title: "Deep green", defaultValue: "#0D4B37" },
})
