"""Run with python -m evaluation.run from the repository root."""

import argparse
import json
import os
import re
import time
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from lead_automation.crm import capture, initialize, transaction
from lead_automation.intake import InstagramPayload, WebsitePayload
from lead_automation.qualification import DEFAULT_MODEL
from lead_automation.workflow import (
    deliver_simulated, expire_clarifications, guard_intake, initialize_workflow, process_event,
)

LABELS = ("Hot", "Warm", "Cold")
DATASET = Path(__file__).with_name("leads.json")
PAYLOADS = {"website": WebsitePayload, "instagram": InstagramPayload}


def evaluate_case(case, path, *, mode, interval):
    initialize(path)
    initialize_workflow(path)
    replay_count = 0
    started = time.perf_counter()
    for event in case["events"]:
        normalized = PAYLOADS[event["source"]].model_validate(event["payload"]).normalize()
        with transaction(path) as db:
            lead_id, replay = capture(db, normalized)
            replay_count += replay
            if not replay:
                guard_intake(db, lead_id, normalized.message)
        while process_event(path, live=mode != "offline", prompt=mode):
            if mode != "offline" and interval:
                time.sleep(interval)
        deliver_simulated(path)
    with transaction(path) as db:
        db.execute("UPDATE leads SET clarify_until=0 WHERE clarify_until IS NOT NULL")
    expire_clarifications(path)
    deliver_simulated(path)
    with transaction(path) as db:
        lead = db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        count = db.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        actual_fields = json.loads(lead["qualification"] or "{}")
        outbox = [
            row["kind"] for row in db.execute("SELECT kind FROM outbox WHERE state='sent' ORDER BY id")
        ]
        metrics = [
            json.loads(row["details"])
            for row in db.execute("SELECT details FROM activity WHERE kind='qualification'")
        ]
    elapsed = time.perf_counter() - started

    def normalized(value):
        return re.sub(r"\s+", " ", value.strip()).casefold() if isinstance(value, str) else value

    field_matches = {
        name: normalized(expected) == normalized(actual_fields.get(name))
        for name, expected in case["fields"].items()
    }
    return {
        "id": case["id"], "category": case["category"],
        "expected_score": case["score"], "actual_score": lead["score"],
        "expected_status": case["status"], "actual_status": lead["status"],
        "reason": lead["reason"], "confidence": lead["confidence"],
        "expected_fields": case["fields"], "actual_fields": actual_fields,
        "field_matches": field_matches, "sent_actions": outbox,
        "duplicate_correct": count == 1 and replay_count == case.get("expected_replays", 0)
        and len(outbox) == len(set(outbox)),
        "lead_count": count, "replays": replay_count, "latency_ms": elapsed * 1000,
        "input_tokens": sum(item["input_tokens"] for item in metrics),
        "output_tokens": sum(item["output_tokens"] for item in metrics),
        "provider_failures": [item["failure"] for item in metrics if item["failure"]],
        "cost_usd": 0.0,
    }


def proportion(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def summarize(results, mode, case_count, stopped=None):
    matrix = {
        expected: {actual: sum(r["expected_score"] == expected and r["actual_score"] == actual for r in results)
                   for actual in LABELS}
        for expected in LABELS
    }
    return {
        "mode": mode, "case_count": len(results), "total_cases": case_count,
        "complete": len(results) == case_count, "stopped": stopped, "confusion_matrix": matrix,
        "score_accuracy": proportion(r["expected_score"] == r["actual_score"] for r in results),
        "routing_accuracy": proportion(r["expected_status"] == r["actual_status"] for r in results),
        "field_accuracy": proportion(match for r in results for match in r["field_matches"].values()),
        "field_accuracy_by_name": {
            name: proportion(r["field_matches"][name] for r in results if name in r["field_matches"])
            for name in sorted({name for r in results for name in r["field_matches"]})
        },
        "duplicate_accuracy": proportion(r["duplicate_correct"] for r in results if r["category"] == "duplicates"),
        "per_class": {
            label: {
                "precision": proportion(r["expected_score"] == label for r in results if r["actual_score"] == label),
                "recall": proportion(r["actual_score"] == label for r in results if r["expected_score"] == label),
            }
            for label in LABELS
        },
        "mean_latency_ms": mean(r["latency_ms"] for r in results) if results else None,
        "mean_cost_usd": mean(r["cost_usd"] for r in results) if results else None,
        "cost_basis": "local execution" if mode == "offline" else "assumes Google AI Studio Free Tier with billing disabled",
        "input_tokens": sum(r["input_tokens"] for r in results),
        "output_tokens": sum(r["output_tokens"] for r in results),
        "provider_failures": len(stopped["provider_failures"]) if stopped else 0,
        "results": results,
    }


def evaluation_signature(cases):
    digest = sha256(json.dumps(cases, sort_keys=True).encode())
    digest.update(os.getenv("LEAD_MODEL", DEFAULT_MODEL).encode())
    digest.update(Path(__file__).read_bytes())
    for source in sorted((DATASET.parent.parent / "lead_automation").glob("*.py")):
        digest.update(source.read_bytes())
    return digest.hexdigest()


def run_evaluation(cases, *, gemini, interval, out):
    checkpoint_path = out / "checkpoint.json"
    signature = evaluation_signature(cases)
    checkpoint = {"signature": signature, "results": {}}
    if gemini and checkpoint_path.exists():
        previous = json.loads(checkpoint_path.read_text())
        if previous.get("signature") == signature:
            checkpoint = previous

    runs = []
    stopped = None
    modes = ["offline", "v1", "v2"] if gemini else ["offline"]
    with TemporaryDirectory() as temp:
        for mode in modes:
            cached = checkpoint["results"].setdefault(mode, {}) if mode != "offline" else {}
            for case in cases:
                case_id = case["id"]
                if case_id in cached:
                    continue
                if stopped:
                    break
                result = evaluate_case(case, str(Path(temp) / f"{mode}-{case_id}.db"), mode=mode, interval=interval)
                if result["provider_failures"]:
                    stopped = {"mode": mode, "id": case_id, "provider_failures": result["provider_failures"]}
                    break
                cached[case_id] = result
                if mode != "offline":
                    pending = checkpoint_path.with_suffix(".tmp")
                    pending.write_text(json.dumps(checkpoint, ensure_ascii=False))
                    pending.replace(checkpoint_path)
            results = [cached[case["id"]] for case in cases if case["id"] in cached]
            runs.append(summarize(results, mode, len(cases), stopped if stopped and stopped["mode"] == mode else None))
    return runs


def percent(value):
    return "—" if value is None else f"{value:.1%}"


def report(runs, cases):
    counts = Counter(case["category"] for case in cases)
    lines = [
        "# Evaluation results", "",
        f"{len(cases)} synthetic cases. " + ", ".join(f"{count} {group}" for group, count in counts.items()) + ".",
        "Cases run in isolated SQLite databases. Duplicate cases share one database across submissions.",
        "Field accuracy uses case-insensitive exact match on labelled fields. Unlabelled fields are excluded.",
        "The runner advances the clarification deadline to measure the eventual route.",
        "Latency includes local workflow I/O and any configured inter-request delay. Cost assumes billing is disabled for Gemini.",
        "",
        "| Run | Cases complete | Score accuracy | Hot recall | Field accuracy | Routing | Dedup | Mean ms | USD per lead | Provider failures |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for run in runs:
        lines.append("| " + " | ".join([
            run["mode"], f'{run["case_count"]}/{run["total_cases"]}',
            percent(run["score_accuracy"]), percent(run["per_class"]["Hot"]["recall"]),
            percent(run["field_accuracy"]), percent(run["routing_accuracy"]), percent(run["duplicate_accuracy"]),
            f'{run["mean_latency_ms"]:.1f}' if run["case_count"] else "—",
            f'${run["mean_cost_usd"]:.4f}' if run["case_count"] else "—", str(run["provider_failures"]),
        ]) + " |")
    if all(run["mode"] == "offline" for run in runs):
        lines += ["", "Gemini prompt comparison is pending a Free Tier API key. The offline row measures the rules-based baseline."]
    elif any(not run["complete"] for run in runs):
        lines += ["", "The Gemini comparison is incomplete. Rerun with the same output directory to resume the saved cases."]
    lines += ["", "Hot recall is prioritized by allowing a concrete service need to qualify with budget and authority even when timing is missing. Low confidence goes to human review."]
    for run in runs:
        lines += ["", f'## {run["mode"]}', "", "| Expected / predicted | Hot | Warm | Cold | Precision | Recall |",
                  "|---|---:|---:|---:|---:|---:|"]
        for label in LABELS:
            matrix = run["confusion_matrix"][label]
            metrics = run["per_class"][label]
            lines.append(f"| {label} | {matrix['Hot']} | {matrix['Warm']} | {matrix['Cold']} | {percent(metrics['precision'])} | {percent(metrics['recall'])} |")
        lines += ["", "Field accuracy by label. " + ", ".join(
            f"{name} {percent(value)}" for name, value in run["field_accuracy_by_name"].items()
        ) + ".", "", "### Failure analysis", ""]
        failures = [r for r in run["results"] if r["expected_score"] != r["actual_score"]
                    or r["expected_status"] != r["actual_status"]
                    or not all(r["field_matches"].values()) or not r["duplicate_correct"]
                    or r["provider_failures"]]
        for row in failures:
            wrong_fields = ", ".join(k for k, v in row["field_matches"].items() if not v) or "none"
            lines.append(
                f'- {row["id"]} ({row["category"]}) expected {row["expected_score"]}/{row["expected_status"]}, '
                f'observed {row["actual_score"]}/{row["actual_status"]}. {row["reason"]} '
                f'Mismatched fields: {wrong_fields}. Provider failures: {", ".join(row["provider_failures"]) or "none"}.'
            )
        if not failures:
            lines.append("No mismatches in completed cases." if run["results"] else "No cases completed.")
        if stopped := run["stopped"]:
            lines.append(f'Paused at {stopped["id"]}. Provider errors: {", ".join(stopped["provider_failures"])}.')
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini", action="store_true", help="compare v1 and v2 using a billing-disabled Free Tier key")
    parser.add_argument("--interval", type=float, default=5, help="seconds between Gemini workflow requests")
    parser.add_argument("--out", type=Path, help="report directory and Gemini checkpoint location")
    args = parser.parse_args()
    if args.gemini and not os.getenv("GEMINI_API_KEY"):
        parser.error("--gemini requires GEMINI_API_KEY from a Free Tier project")
    if args.interval < 0:
        parser.error("--interval must be nonnegative")
    cases = json.loads(DATASET.read_text())
    out = args.out or Path("evaluation/live-results" if args.gemini else "evaluation/results")
    out.mkdir(parents=True, exist_ok=True)
    runs = run_evaluation(cases, gemini=args.gemini, interval=args.interval, out=out)
    (out / "metrics.json").write_text(json.dumps(runs, indent=2, ensure_ascii=False) + "\n")
    (out / "report.md").write_text(report(runs, cases))
    print(out / "report.md")
    if any(not run["complete"] for run in runs):
        raise SystemExit("Gemini comparison paused. Review the report and rerun with the same output directory.")


if __name__ == "__main__":
    main()
