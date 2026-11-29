"""Performance and impact evaluation module for ASHA Talk (synthetic data only).
Computes operational metrics from SQLite analytics_events and runs the labelled
multilingual benchmark dataset without confusing transcript parsing with live mic accuracy."""
import csv
import datetime as dt
import io
import json
import os
import statistics
import time

import db
import visit_parser as vp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BENCHMARK = (
    os.path.join(ROOT, "tests", "benchmark_50.json")
    if os.path.exists(os.path.join(ROOT, "tests", "benchmark_50.json"))
    else os.path.join(ROOT, "data", "benchmark_50.json")
)

PILOT_TARGETS = [
    {"metric": "Documentation time reduction", "target": ">= 50% vs manual register", "status": "Proposed pilot target (handwriting baseline not measured)"},
    {"metric": "Same-day visit documentation", "target": ">= 90%", "status": "Measured on synthetic demo visits"},
    {"metric": "Key-field extraction accuracy", "target": ">= 90% on labelled transcripts", "status": "Measured via benchmark dataset"},
    {"metric": "Referral decisions recorded for RED cases", "target": "100% of urgent cases", "status": "Measured on synthetic demo visits"},
    {"metric": "Overdue follow-up reduction", "target": "Measurable reduction over pilot", "status": "Proposed pilot target (longitudinal field data required)"},
]


def record_event(event_type, input_mode=None, duration_ms=None, clarifications=0, corrections=0, failures=0, latency_ms=None, language=None):
    with db._lock, db.conn() as c:
        c.execute(
            """INSERT INTO analytics_events(event_type, input_mode, duration_ms, clarifications, corrections, failures, latency_ms, language, created_at)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (event_type, input_mode, duration_ms, int(clarifications or 0), int(corrections or 0), int(failures or 0), latency_ms, language, db._now()),
        )


def summary():
    with db.conn() as c:
        events = [dict(r) for r in c.execute("SELECT * FROM analytics_events ORDER BY id DESC LIMIT 500")]
        visits = [dict(r) for r in c.execute("SELECT id, source, risk, created_at FROM visits")]
        refs = [dict(r) for r in c.execute("SELECT id, status FROM referrals")]
        ref_dec = c.execute("SELECT COUNT(*) FROM referral_decisions").fetchone()[0]
        tasks_done = c.execute("SELECT COUNT(*) FROM tasks WHERE status='done'").fetchone()[0]
        tasks_total = c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        synced = c.execute("SELECT COUNT(*) FROM sync_metadata").fetchone()[0]

    durations = [e["duration_ms"] for e in events if e.get("duration_ms") is not None and e["duration_ms"] > 0]
    latencies = [e["latency_ms"] for e in events if e.get("latency_ms") is not None and e["latency_ms"] >= 0]
    completed_events = [e for e in events if e["event_type"] == "visit_saved"]
    voice_cnt = sum(1 for e in completed_events if e.get("input_mode") == "voice")
    manual_cnt = sum(1 for e in completed_events if e.get("input_mode") == "manual")
    total_saved_ev = len(completed_events)

    return {
        "note": "All metrics below are computed from synthetic demonstration events and test runs — not real-world clinical outcomes.",
        "operational": {
            "total_visits_in_db": len(visits),
            "tracked_completions": total_saved_ev,
            "voice_completion_rate": round(voice_cnt / total_saved_ev, 3) if total_saved_ev else None,
            "manual_completion_rate": round(manual_cnt / total_saved_ev, 3) if total_saved_ev else None,
            "avg_documentation_ms": round(statistics.mean(durations), 1) if durations else None,
            "median_documentation_ms": round(statistics.median(durations), 1) if durations else None,
            "avg_response_latency_ms": round(statistics.mean(latencies), 1) if latencies else None,
            "total_clarifications": sum(e.get("clarifications") or 0 for e in events),
            "total_corrections": sum(e.get("corrections") or 0 for e in events),
            "recognition_failures": sum(e.get("failures") or 0 for e in events),
            "offline_synced_count": synced,
            "referral_records": len(refs),
            "referral_decisions_logged": ref_dec,
            "completed_followups": tasks_done,
            "total_followups": tasks_total,
        },
        "pilot_targets": PILOT_TARGETS,
    }


def run_benchmark(dataset_path=None):
    path = dataset_path or DEFAULT_BENCHMARK
    if not os.path.isfile(path):
        return {"error": "benchmark dataset not found"}
    with open(path, encoding="utf-8") as f:
        cases = json.load(f)

    by_split = {}
    t0 = time.perf_counter()
    for case in cases:
        split = case.get("split", "dev")
        sp = by_split.setdefault(split, {"total": 0, "name_ok": 0, "month_ok": 0, "bp_ok": 0, "sym_ok": 0, "neg_ok": 0, "all_ok": 0})
        sp["total"] += 1
        rec = vp.parse_visit(case["text"])
        exp = case["expected"]

        n_ok = (rec.get("name") or "").lower() == (exp.get("name") or "").lower()
        m_ok = rec.get("pregnancy_month") == exp.get("pregnancy_month")
        b_ok = (rec.get("bp_systolic") == exp.get("bp_systolic") and rec.get("bp_diastolic") == exp.get("bp_diastolic") and bool(rec.get("bp_not_taken")) == bool(exp.get("bp_not_taken", False)))
        s_ok = set(rec.get("symptoms") or []) == set(exp.get("symptoms") or [])
        neg_ok = True
        if "negated_symptoms" in exp:
            neg_ok = set(rec.get("negated_symptoms") or []) == set(exp.get("negated_symptoms") or [])

        if n_ok: sp["name_ok"] += 1
        if m_ok: sp["month_ok"] += 1
        if b_ok: sp["bp_ok"] += 1
        if s_ok: sp["sym_ok"] += 1
        if neg_ok: sp["neg_ok"] += 1
        if n_ok and m_ok and b_ok and s_ok and neg_ok:
            sp["all_ok"] += 1

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    report_splits = {}
    for split, sp in by_split.items():
        tot = sp["total"] or 1
        report_splits[split] = {
            "total": sp["total"],
            "name_accuracy": round(sp["name_ok"] / tot, 3),
            "month_accuracy": round(sp["month_ok"] / tot, 3),
            "bp_accuracy": round(sp["bp_ok"] / tot, 3),
            "symptom_accuracy": round(sp["sym_ok"] / tot, 3),
            "negation_accuracy": round(sp["neg_ok"] / tot, 3),
            "exact_record_accuracy": round(sp["all_ok"] / tot, 3),
        }

    return {
        "note": "Text-transcript parser accuracy (NOT live microphone word error rate).",
        "total_cases": len(cases),
        "parser_runtime_ms": elapsed_ms,
        "splits": report_splits,
    }


def export_report(fmt="json", dataset_path=None):
    data = {"generated_at": db._now(), "impact": summary(), "benchmark": run_benchmark(dataset_path)}
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["category", "metric", "value"])
        for k, v in data["impact"]["operational"].items():
            w.writerow(["operational", k, v])
        for split, metrics in data["benchmark"].get("splits", {}).items():
            for k, v in metrics.items():
                w.writerow(["benchmark_" + split, k, v])
        return buf.getvalue(), "text/csv"
    return json.dumps(data, ensure_ascii=False, indent=2), "application/json"
