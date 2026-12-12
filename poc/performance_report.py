import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from poc.engines import ANSWER_KEY_PATH, load_execution_router, load_zen_release_gate
from poc.gateway import handle_request, SIMULATED_MS
from poc.metrics import matches_decision, percentile

ROOT = Path(__file__).resolve().parents[1]
ROUTING_ANSWER_KEY = ROOT / "answer_key" / "routing_cases.json"
JOURNEY_ANSWER_KEY = ROOT / "answer_key" / "journey_cases.json"
EVAL_DIR = ROOT / "evaluation"

ASSISTANT_CONTEXT = {
    "domain": "assistant",
    "intent": "governed_turn",
    "regulatedDecision": True,
    "dataCompleteness": "complete",
    "channel": "chat",
}
SUITE_RULES = "assistant_via_router"

WARMUP = 10
PER_CASE_SAMPLES = 50


def _time_call(callable_, *args, **kwargs) -> tuple:
    started = time.perf_counter()
    result = callable_(*args, **kwargs)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return result, elapsed_ms


def _route_matches(actual: dict, expected: dict) -> bool:
    return (
        actual.get("executionMode") == expected["executionMode"]
        and actual.get("reasonCodes") == [expected["reasonCode"]]
        and (actual.get("apimOperation") or "") == (expected.get("apimOperation") or "")
    )


def _outcome_matches(actual: dict, expected: dict) -> bool:
    if "decision" not in expected:
        return True
    reason = expected.get("reasonCode")
    codes = actual.get("reasonCodes") or []
    if reason and codes != [reason]:
        return False
    return actual.get("decision") == expected["decision"]


def suite_routing(router) -> dict:
    answer_key = json.loads(ROUTING_ANSWER_KEY.read_text(encoding="utf-8"))
    rows = []
    for case in answer_key["cases"]:
        samples = []
        last = None
        for _ in range(WARMUP):
            router.evaluate(case["context"])
        for _ in range(PER_CASE_SAMPLES):
            last, ms = _time_call(router.evaluate, case["context"])
            samples.append(ms)
        passed = _route_matches(last, case["expected"])
        rows.append(
            {
                "id": case["id"],
                "context": case["context"],
                "expected": case["expected"],
                "actual": {
                    "executionMode": last["executionMode"],
                    "reasonCode": last["reasonCodes"][0],
                    "apimOperation": last.get("apimOperation") or "",
                },
                "pass": passed,
                "latencyMs": {
                    "min": round(min(samples), 4),
                    "p50": round(percentile(samples, 0.5), 4),
                    "p95": round(percentile(samples, 0.95), 4),
                    "max": round(max(samples), 4),
                },
            }
        )
    passed_count = sum(1 for row in rows if row["pass"])
    all_p95 = [row["latencyMs"]["p95"] for row in rows]
    return {
        "name": "golden_execution_routing",
        "description": "Router chooses Lane A AGENTIC, Lane B DETERMINISTIC, or Lane C APIM_DIRECT before a model or APIM call.",
        "ruleset": answer_key["ruleset"],
        "version": answer_key["version"],
        "cases": rows,
        "summary": {
            "passRate": round(passed_count / len(rows), 4),
            "passed": passed_count,
            "total": len(rows),
            "routerP95MaxMs": round(max(all_p95), 4),
            "routerP50MedianMs": round(statistics.median([row["latencyMs"]["p50"] for row in rows]), 4),
        },
    }


def suite_assistant(rules_engine) -> dict:
    answer_key = json.loads(ANSWER_KEY_PATH.read_text(encoding="utf-8"))
    router = load_execution_router()
    rows = []
    for case in answer_key["cases"]:
        router_samples, rules_samples, total_samples = [], [], []
        last_response = None
        for _ in range(WARMUP):
            handle_request(ASSISTANT_CONTEXT, case["facts"], router=router, decide=rules_engine.evaluate)
        for _ in range(PER_CASE_SAMPLES):
            started = time.perf_counter()
            last_response = handle_request(
                ASSISTANT_CONTEXT,
                case["facts"],
                router=router,
                decide=rules_engine.evaluate,
                simulated_ms={k: 0.0 for k in SIMULATED_MS},
            )
            total_ms = (time.perf_counter() - started) * 1000
            perf = last_response["performance"]
            router_samples.append(perf["routerMs"])
            rules_samples.append(perf["pathMeasuredMs"])
            total_samples.append(total_ms)

        outcome = last_response["outcome"]
        rules_pass = matches_decision(outcome, case["expected"])
        route_ok = last_response["route"]["executionMode"] == "DETERMINISTIC"
        rows.append(
            {
                "id": case["id"],
                "executionMode": last_response["route"]["executionMode"],
                "routeReason": last_response["route"]["reasonCodes"][0],
                "facts": case["facts"],
                "expected": case["expected"],
                "actual": {
                    "decision": outcome.get("decision"),
                    "reasonCodes": outcome.get("reasonCodes"),
                    "evidenceRequired": outcome.get("evidenceRequired"),
                },
                "pass": rules_pass and route_ok,
                "latencyMs": {
                    "routerP95": round(percentile(router_samples, 0.95), 4),
                    "rulesP95": round(percentile(rules_samples, 0.95), 4),
                    "totalP95": round(percentile(total_samples, 0.95), 4),
                    "totalP50": round(percentile(total_samples, 0.5), 4),
                },
            }
        )
    passed_count = sum(1 for row in rows if row["pass"])
    return {
        "name": SUITE_RULES,
        "description": "Lane B DETERMINISTIC, then ZEN assistant-turn rules (release gate).",
        "engine": "ZEN + release gate",
        "cases": rows,
        "summary": {
            "passRate": round(passed_count / len(rows), 4),
            "passed": passed_count,
            "total": len(rows),
            "totalP95MaxMs": round(max(row["latencyMs"]["totalP95"] for row in rows), 4),
            "rulesP95MaxMs": round(max(row["latencyMs"]["rulesP95"] for row in rows), 4),
        },
    }


def suite_journeys() -> dict:
    answer_key = json.loads(JOURNEY_ANSWER_KEY.read_text(encoding="utf-8"))
    sim_config = answer_key.get("simulatedLatencyMs") or {}
    simulated = {
        "AGENTIC": float(sim_config.get("AGENTIC", SIMULATED_MS["AGENTIC"])),
        "AGENTIC_RULES_FOLLOWUP": float(sim_config.get("AGENTIC_after_gather", SIMULATED_MS["AGENTIC_RULES_FOLLOWUP"])),
        "APIM_DIRECT": float(sim_config.get("APIM_DIRECT", SIMULATED_MS["APIM_DIRECT"])),
    }
    uw = load_zen_release_gate()
    router = load_execution_router()
    rows = []
    for case in answer_key["cases"]:
        samples = {"totalMeasured": [], "totalProjected": []}
        last = None
        facts = case.get("facts")
        for _ in range(WARMUP):
            handle_request(case["context"], facts, router=router, decide=uw.evaluate, simulated_ms=simulated)
        for _ in range(PER_CASE_SAMPLES):
            started = time.perf_counter()
            last = handle_request(
                case["context"],
                facts,
                router=router,
                decide=uw.evaluate,
                simulated_ms=simulated,
            )
            wall_ms = (time.perf_counter() - started) * 1000
            samples["totalMeasured"].append(last["performance"]["totalMeasuredMs"])
            samples["totalProjected"].append(last["performance"]["totalProjectedMs"])
            samples.setdefault("wall", []).append(wall_ms)

        route_pass = _route_matches(last["route"], case["expectedRoute"])
        outcome_pass = _outcome_matches(last["outcome"], case["expectedOutcome"])
        rows.append(
            {
                "id": case["id"],
                "notes": case.get("notes"),
                "context": case["context"],
                "executionMode": last["route"]["executionMode"],
                "routeReason": last["route"]["reasonCodes"][0],
                "apimOperation": last["route"].get("apimOperation") or "",
                "outcome": {
                    "decision": last["outcome"].get("decision"),
                    "reasonCodes": last["outcome"].get("reasonCodes"),
                },
                "pass": route_pass and outcome_pass,
                "latencyMs": {
                    "pathMeasuredP95": last["performance"]["pathMeasuredMs"],
                    "pathSimulatedMs": last["performance"]["pathSimulatedMs"],
                    "totalMeasuredP95": round(percentile(samples["totalMeasured"], 0.95), 4),
                    "totalProjectedP95": round(percentile(samples["totalProjected"], 0.95), 4),
                    "wallClockP95": round(percentile(samples["wall"], 0.95), 4),
                },
                "lastPerformance": last["performance"],
            }
        )
        # Recompute router p95 properly for journey rows
        router_samples = []
        for _ in range(PER_CASE_SAMPLES):
            _, ms = _time_call(router.evaluate, case["context"])
            router_samples.append(ms)
        rows[-1]["latencyMs"]["routerP95"] = round(percentile(router_samples, 0.95), 4)

    passed_count = sum(1 for row in rows if row["pass"])
    by_mode = {}
    for row in rows:
        mode = row["executionMode"]
        by_mode.setdefault(mode, []).append(row["latencyMs"]["totalProjectedP95"])
    mode_summary = {
        mode: {"cases": len(by_mode[mode]), "projectedP95MaxMs": round(max(by_mode[mode]), 2)}
        for mode in ("AGENTIC", "DETERMINISTIC", "APIM_DIRECT")
        if mode in by_mode
    }
    return {
        "name": "agentic_architecture_journeys",
        "description": "Router plus path, in lane order: Lane A agent, Lane B rules, or Lane C direct API through APIM.",
        "simulatedLatencyMs": simulated,
        "cases": rows,
        "summary": {
            "passRate": round(passed_count / len(rows), 4),
            "passed": passed_count,
            "total": len(rows),
            "byExecutionMode": mode_summary,
        },
    }


def build_performance_report() -> dict:
    router = load_execution_router()
    uw = load_zen_release_gate()
    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "architecture": {
            "pattern": "Agentic AI with golden-rules router",
            "paths": {
                "AGENTIC": "Lane A Agentic: assistant orchestrator (simulated overhead in POC)",
                "DETERMINISTIC": "Lane B Deterministic: versioned rules (ZEN, measured)",
                "APIM_DIRECT": "Lane C Direct API call through APIM (simulated latency in POC)",
            },
        },
        "methodology": {
            "warmupPerCase": WARMUP,
            "samplesPerCase": PER_CASE_SAMPLES,
            "assistantContext": ASSISTANT_CONTEXT,
            "note": "totalProjectedMs adds documented simulation for agent and APIM paths; rules and router are measured.",
        },
        "suites": [
            suite_routing(router),
            suite_assistant(uw),
            suite_journeys(),
        ],
    }


def _md_table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _selection_markdown(selection: dict) -> list:
    lines = [
        "## Tool selection",
        "",
        "Scorecard: ZEN as the runtime, GoRules BRMS for business-owned authoring and approvals. "
        "Strong fit scores 2, partial fit scores 1, weak fit scores 0.",
        "",
        selection["priority"],
        "",
        selection["recommendation"],
        "",
    ]
    headers = ["Criterion"] + [option["label"] for option in selection["options"]]
    rows = [
        [name] + [option["fits"][name] for option in selection["options"]]
        for name in selection["criteria"]
    ]
    rows.append(
        ["Score"] + [f"{option['score']}/{selection['maxScore']}" for option in selection["options"]]
    )
    rows.append(
        ["Rank"] + [str(option["rank"]) for option in selection["options"]]
    )
    lines.append(_md_table(headers, rows))
    lines.append("")
    lines.append("Evidence")
    lines.append("")
    for option in selection["options"]:
        lines.append(f"- **{option['label']}** ({option['licenceLabel']}, cost {option['costLabel']}): {option['evidence']}")
    lines.append("")
    return lines


def format_markdown(report: dict, selection: dict | None = None) -> str:
    lines = [
        "# Performance and evaluation report",
        "",
        f"Generated: `{report['generatedAt']}`",
        "",
        "## Architecture",
        "",
        report["architecture"]["pattern"],
        "",
        "| Path | Role |",
        "| --- | --- |",
    ]
    for path, role in report["architecture"]["paths"].items():
        lines.append(f"| **{path}** | {role} |")
    lines.extend(
        [
            "",
            f"Methodology: {report['methodology']['warmupPerCase']} warmup and "
            f"{report['methodology']['samplesPerCase']} timed samples per case. "
            f"{report['methodology']['note']}",
            "",
        ]
    )
    for suite in report["suites"]:
        lines.append(f"## {suite['name']}")
        lines.append("")
        lines.append(suite["description"])
        summary = suite["summary"]
        lines.append("")
        lines.append(
            f"**Summary:** {summary['passed']}/{summary['total']} passed "
            f"({summary['passRate'] * 100:.0f}% pass rate)."
        )
        if suite["name"] == "golden_execution_routing":
            lines.append(
                f"Router latency: median p50 **{summary['routerP50MedianMs']} ms**, "
                f"max p95 **{summary['routerP95MaxMs']} ms**."
            )
        elif suite["name"] == SUITE_RULES:
            lines.append(
                f"End-to-end (router + rules, no simulation): max p95 **{summary['totalP95MaxMs']} ms**, "
                f"rules-only max p95 **{summary['rulesP95MaxMs']} ms**."
            )
        elif "byExecutionMode" in summary:
            lines.append("")
            lines.append("Projected latency by execution mode (includes simulation where applicable):")
            for mode, stats in summary["byExecutionMode"].items():
                lines.append(f"- **{mode}**: {stats['cases']} case(s), max projected p95 **{stats['projectedP95MaxMs']} ms**")
        lines.append("")
        if suite["name"] == "golden_execution_routing":
            headers = ["Case", "Pass", "Mode", "Reason", "p50 ms", "p95 ms"]
            table = [
                [
                    row["id"],
                    "yes" if row["pass"] else "no",
                    row["actual"]["executionMode"],
                    row["actual"]["reasonCode"],
                    row["latencyMs"]["p50"],
                    row["latencyMs"]["p95"],
                ]
                for row in suite["cases"]
            ]
        elif suite["name"] == SUITE_RULES:
            headers = ["Case", "Pass", "Decision", "Reason", "Router p95", "Rules p95", "Total p95"]
            table = [
                [
                    row["id"],
                    "yes" if row["pass"] else "no",
                    row["actual"]["decision"],
                    row["actual"]["reasonCodes"][0] if row["actual"]["reasonCodes"] else "",
                    row["latencyMs"]["routerP95"],
                    row["latencyMs"]["rulesP95"],
                    row["latencyMs"]["totalP95"],
                ]
                for row in suite["cases"]
            ]
        else:
            headers = [
                "Case",
                "Pass",
                "Mode",
                "Decision",
                "Measured p95",
                "Projected p95",
                "Simulated path ms",
            ]
            table = [
                [
                    row["id"],
                    "yes" if row["pass"] else "no",
                    row["executionMode"],
                    row["outcome"]["decision"],
                    row["latencyMs"]["totalMeasuredP95"],
                    row["latencyMs"]["totalProjectedP95"],
                    row["latencyMs"]["pathSimulatedMs"],
                ]
                for row in suite["cases"]
            ]
        lines.append(_md_table(headers, table))
        lines.append("")
    if selection:
        lines.extend(_selection_markdown(selection))
    return "\n".join(lines)


def _selection_html(selection: dict, escape) -> str:
    parts = [
        "<h2>Tool selection</h2>",
        "<p>Scorecard: ZEN as the runtime, GoRules BRMS for business-owned authoring and approvals. "
        "Strong fit scores 2, partial fit scores 1, weak fit scores 0.</p>",
        f"<p>{escape(selection['priority'])}</p>",
        f"<p>{escape(selection['recommendation'])}</p>",
        "<table><thead><tr><th>Criterion</th>",
    ]
    for option in selection["options"]:
        parts.append(f"<th>{escape(option['label'])}</th>")
    parts.append("</tr></thead><tbody>")
    for name in selection["criteria"]:
        parts.append("<tr><td>" + escape(name) + "</td>")
        for option in selection["options"]:
            fit = option["fits"][name]
            css = "pass" if fit == "strong" else ""
            if fit == "weak":
                css = "fail"
            parts.append(f'<td class="{css}">{escape(fit)}</td>' if css else f"<td>{escape(fit)}</td>")
        parts.append("</tr>")
    parts.append("<tr><td>Score</td>")
    for option in selection["options"]:
        parts.append(f"<td>{option['score']}/{selection['maxScore']}</td>")
    parts.append("</tr><tr><td>Rank</td>")
    for option in selection["options"]:
        parts.append(f"<td>{option['rank']}</td>")
    parts.append("</tr></tbody></table><ul>")
    for option in selection["options"]:
        parts.append(
            f"<li><strong>{escape(option['label'])}</strong> "
            f"({escape(option['licenceLabel'])}, cost {escape(option['costLabel'])}): "
            f"{escape(option['evidence'])}</li>"
        )
    parts.append("</ul>")
    return "".join(parts)


def format_html(report: dict, selection: dict | None = None) -> str:
    import html as html_lib

    def cell(value, ok: bool | None = None) -> str:
        text = html_lib.escape(str(value))
        if ok is True:
            return f'<td class="pass">{text}</td>'
        if ok is False:
            return f'<td class="fail">{text}</td>'
        return f"<td>{text}</td>"

    parts = [
        "<!DOCTYPE html><html><head><meta charset='utf-8'>",
        "<title>RuleEngine performance report</title>",
        "<style>body{font-family:Segoe UI,sans-serif;margin:2rem;max-width:1200px}",
        "table{border-collapse:collapse;width:100%;margin:1rem 0 2rem;font-size:13px}",
        "th,td{border:1px solid #ccc;padding:6px 8px;text-align:left}",
        "th{background:#fef2f2}h1{color:#b91c1c}h2{margin-top:2rem}",
        ".pass{color:#15803d;font-weight:600}.fail{color:#b91c1c;font-weight:600}",
        ".meta{color:#444;font-size:14px}</style></head><body>",
        "<h1>Performance and evaluation report</h1>",
        f"<p class='meta'>Generated: {html_lib.escape(report['generatedAt'])}</p>",
        f"<p><strong>{html_lib.escape(report['architecture']['pattern'])}</strong></p>",
        "<ul>",
    ]
    for path, role in report["architecture"]["paths"].items():
        parts.append(f"<li><strong>{html_lib.escape(path)}</strong>: {html_lib.escape(role)}</li>")
    parts.append("</ul>")

    for suite in report["suites"]:
        parts.append(f"<h2>{html_lib.escape(suite['name'])}</h2>")
        parts.append(f"<p>{html_lib.escape(suite['description'])}</p>")
        summary = suite["summary"]
        parts.append(
            f"<p><strong>{summary['passed']}/{summary['total']}</strong> passed "
            f"({summary['passRate'] * 100:.0f}% pass rate).</p>"
        )
        parts.append("<table><thead><tr>")
        if suite["name"] == "golden_execution_routing":
            headers = ["Case", "Pass", "Mode", "Reason", "p50 ms", "p95 ms"]
            parts.append("".join(f"<th>{html_lib.escape(h)}</th>" for h in headers))
            parts.append("</tr></thead><tbody>")
            for row in suite["cases"]:
                parts.append(
                    "<tr>"
                    + cell(row["id"])
                    + cell("yes" if row["pass"] else "no", row["pass"])
                    + cell(row["actual"]["executionMode"])
                    + cell(row["actual"]["reasonCode"])
                    + cell(row["latencyMs"]["p50"])
                    + cell(row["latencyMs"]["p95"])
                    + "</tr>"
                )
        elif suite["name"] == SUITE_RULES:
            headers = ["Case", "Pass", "Decision", "Reason", "Router p95", "Rules p95", "Total p95"]
            parts.append("".join(f"<th>{html_lib.escape(h)}</th>" for h in headers))
            parts.append("</tr></thead><tbody>")
            for row in suite["cases"]:
                reason = row["actual"]["reasonCodes"][0] if row["actual"]["reasonCodes"] else ""
                parts.append(
                    "<tr>"
                    + cell(row["id"])
                    + cell("yes" if row["pass"] else "no", row["pass"])
                    + cell(row["actual"]["decision"])
                    + cell(reason)
                    + cell(row["latencyMs"]["routerP95"])
                    + cell(row["latencyMs"]["rulesP95"])
                    + cell(row["latencyMs"]["totalP95"])
                    + "</tr>"
                )
        else:
            headers = ["Case", "Pass", "Mode", "Decision", "Measured p95", "Projected p95", "Sim ms"]
            parts.append("".join(f"<th>{html_lib.escape(h)}</th>" for h in headers))
            parts.append("</tr></thead><tbody>")
            for row in suite["cases"]:
                parts.append(
                    "<tr>"
                    + cell(row["id"])
                    + cell("yes" if row["pass"] else "no", row["pass"])
                    + cell(row["executionMode"])
                    + cell(row["outcome"]["decision"])
                    + cell(row["latencyMs"]["totalMeasuredP95"])
                    + cell(row["latencyMs"]["totalProjectedP95"])
                    + cell(row["latencyMs"]["pathSimulatedMs"])
                    + "</tr>"
                )
        parts.append("</tbody></table>")

    if selection:
        parts.append(_selection_html(selection, html_lib.escape))
    parts.append("</body></html>")
    return "".join(parts)


def write_performance_artifacts(report: dict | None = None, selection: dict | None = None) -> dict:
    report = report or build_performance_report()
    if selection is None:
        saved = EVAL_DIR / "report.json"
        if saved.exists():
            selection = json.loads(saved.read_text(encoding="utf-8")).get("selection")
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    json_path = EVAL_DIR / "performance_report.json"
    md_path = EVAL_DIR / "performance_report.md"
    html_path = EVAL_DIR / "performance_report.html"
    payload = dict(report)
    if selection:
        payload["selection"] = selection
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(format_markdown(report, selection) + "\n", encoding="utf-8")
    html_path.write_text(format_html(report, selection), encoding="utf-8")
    return {"json": json_path, "markdown": md_path, "html": html_path, "report": report}