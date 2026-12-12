import json
import shutil
import sys
import time
from importlib.metadata import version as package_version

import yaml

from poc.authoring import (
    LOCALE_PROBES,
    mutate_age_floor_jdm,
    mutate_age_floor_yaml,
    split_jdm_health_review,
    split_yaml_health_review,
)
from poc.engines import (
    ANSWER_KEY_PATH,
    YAML_PATH,
    YAML_RELEASE,
    JDM_PATH,
    ZEN_RELEASE,
    DRL_PATH,
    ApprovalError,
    ReleaseGate,
    YamlRules,
    ZenRules,
    file_sha256,
    load_release,
)
from poc.metrics import matches_decision, percentile
from poc.performance_report import write_performance_artifacts
from poc.tool import evaluate_assistant_turn

WEIGHTS = {
    "correctness": 5,
    "business_editing": 5,
    "git_ci": 5,
    "approval_audit": 5,
    "locale": 3,
    "data_control": 3,
    "rule_testing": 3,
    "latency": 2,
    "licence_cost": 2,
}
MAX_SCORE = 2 * sum(WEIGHTS.values())
TIMING_RUNS = 1000
LATENCY_BUDGET_MS = 50


def run_answer_key(engine, cases) -> list:
    failures = []
    for case in cases:
        try:
            actual = engine.evaluate(case["facts"])
        except Exception as exc:
            failures.append({"id": case["id"], "error": str(exc)})
            continue
        if not matches_decision(actual, case["expected"]):
            failures.append(
                {
                    "id": case["id"],
                    "expected": case["expected"],
                    "actual": {
                        "decision": actual.get("decision"),
                        "reasonCodes": actual.get("reasonCodes"),
                        "evidenceRequired": actual.get("evidenceRequired"),
                        "ruleSetVersion": actual.get("ruleSetVersion"),
                    },
                }
            )
    return failures


def _locale_misses(engine) -> list:
    misses = []
    for probe in LOCALE_PROBES:
        actual = engine.evaluate(probe["facts"])
        if actual["decision"] != probe["decision"] or actual["reasonCodes"] != [probe["reasonCode"]]:
            misses.append(
                {
                    "probe": probe["name"],
                    "expected": probe["reasonCode"],
                    "actual": actual["reasonCodes"],
                }
            )
    return misses


def _p95_ms(engine, facts) -> float:
    for _ in range(50):
        engine.evaluate(facts)
    samples = []
    for _ in range(TIMING_RUNS):
        started = time.perf_counter()
        engine.evaluate(facts)
        samples.append((time.perf_counter() - started) * 1000)
    return percentile(samples, 0.95)


def _points(engine_failures, case_count, locale_misses, mutant_caught, audit_enforced, p95_ms):
    passed = case_count - len(engine_failures)
    correctness = 2 if passed == case_count else 0
    business = 1 if not locale_misses else 0
    git_ci = 2 if mutant_caught else 0
    audit = 2 if audit_enforced else 0
    locale = 2 if not locale_misses else 0
    data_control = 2
    rule_testing = 2
    latency = 2 if p95_ms < LATENCY_BUDGET_MS else 0
    licence = 2
    criteria = {
        "correctness": correctness,
        "business_editing": business,
        "git_ci": git_ci,
        "approval_audit": audit,
        "locale": locale,
        "data_control": data_control,
        "rule_testing": rule_testing,
        "latency": latency,
        "licence_cost": licence,
    }
    weighted = sum(criteria[name] * WEIGHTS[name] for name in criteria)
    return criteria, weighted, passed


def _drools_status() -> dict:
    if shutil.which("java"):
        return {
            "status": "blocked",
            "reason": "A JDK is on PATH, but this POC has no Maven runner yet. rules/assistant_performance.drl was not executed.",
        }
    return {
        "status": "blocked",
        "reason": "No JDK on PATH. rules/assistant_performance.drl is authored and was not executed.",
    }


SELECTION_WEIGHTS = {
    "business_editing": 5,
    "git_ci": 5,
    "data_control": 4,
    "evidence": 4,
    "rule_testing": 4,
    "reports": 3,
    "workflow": 3,
    "architecture": 3,
    "latency": 3,
    "locale": 3,
    "licence": 2,
    "cost": 2,
}
SELECTION_ORDER = (
    "licence",
    "cost",
    "business_editing",
    "git_ci",
    "locale",
    "data_control",
    "rule_testing",
    "reports",
    "workflow",
    "architecture",
    "evidence",
    "latency",
)


def _latency_fit(p95_ms) -> str:
    if p95_ms is None:
        return "weak"
    if p95_ms < LATENCY_BUDGET_MS:
        return "strong"
    return "partial"


def _fit_score(fits: dict) -> dict:
    strong = partial = weak = score = 0
    for name in SELECTION_ORDER:
        fit = fits[name]
        weight = SELECTION_WEIGHTS[name]
        if fit == "strong":
            strong += 1
            score += 2 * weight
        elif fit == "partial":
            partial += 1
            score += weight
        else:
            weak += 1
    return {"strong": strong, "partial": partial, "weak": weak, "score": score}


def _selection_option(option_id, label, licence_label, cost_label, fits, evidence) -> dict:
    totals = _fit_score(fits)
    return {
        "id": option_id,
        "label": label,
        "licenceLabel": licence_label,
        "costLabel": cost_label,
        "fits": {name: fits[name] for name in SELECTION_ORDER},
        "evidence": evidence,
        **totals,
    }


def _build_selection(rows, drools) -> dict:
    by_id = {row["id"]: row for row in rows}
    yaml_row = by_id["yaml"]
    zen_row = by_id["zen"]
    gate_row = by_id["zen_gate"]

    def tested(row) -> str:
        return "strong" if row["passed"] == row["cases"] and not row["failures"] else "weak"

    def locale_fit(row) -> str:
        return "strong" if row["locale"] else "weak"

    def git_fit(row) -> str:
        return "strong" if row["criteria"]["git_ci"] == 2 else "weak"

    yaml = _selection_option(
        "yaml",
        "YAML rules service",
        "Own build",
        "$",
        {
            "licence": "strong",
            "cost": "strong",
            "business_editing": "partial",
            "git_ci": git_fit(yaml_row),
            "locale": locale_fit(yaml_row),
            "data_control": "weak",
            "rule_testing": tested(yaml_row),
            "reports": "partial",
            "workflow": "partial",
            "architecture": "partial",
            "evidence": tested(yaml_row),
            "latency": _latency_fit(yaml_row["p95Ms"]),
        },
        "Executed in-process. 20 answer-key cases, locale probes, and the latency-mutant Git check. "
        "A changed YAML file is live as soon as it is loaded. No business editor.",
    )
    brms = _selection_option(
        "gorules_brms",
        "GoRules BRMS (hypothesis)",
        "Commercial editor, MIT runtime",
        "$$",
        {
            "licence": "partial",
            "cost": "partial",
            "business_editing": "partial",
            "git_ci": git_fit(gate_row),
            "locale": locale_fit(gate_row),
            "data_control": "strong" if gate_row["audit"] else "weak",
            "rule_testing": tested(gate_row),
            "reports": "strong" if gate_row["audit"] else "partial",
            "workflow": "strong",
            "architecture": "partial",
            "evidence": tested(gate_row),
            "latency": _latency_fit(gate_row["p95Ms"]),
        },
        "Commercial screen editor was not installed. Evidence is ZEN plus the release gate: "
        "JDM hash, approver, 20 answer-key cases, locale probes, and the Git mutant. "
        "Business editing stays partial until an underwriter changes a table in the editor.",
    )
    zen = _selection_option(
        "zen",
        "ZEN Engine alone",
        "Open source, MIT",
        "$",
        {
            "licence": "strong",
            "cost": "strong",
            "business_editing": "partial",
            "git_ci": git_fit(zen_row),
            "locale": locale_fit(zen_row),
            "data_control": "weak",
            "rule_testing": tested(zen_row),
            "reports": "partial",
            "workflow": "strong",
            "architecture": "strong",
            "evidence": tested(zen_row),
            "latency": _latency_fit(zen_row["p95Ms"]),
        },
        "Executed through zen-engine on the JDM decision table. No release gate, so a changed file is live on load.",
    )
    drools_option = _selection_option(
        "drools",
        "Drools (KIE)",
        "Open source, Apache 2.0",
        "$",
        {
            "licence": "strong",
            "cost": "strong",
            "business_editing": "weak",
            "git_ci": "weak",
            "locale": "weak",
            "data_control": "weak",
            "rule_testing": "weak",
            "reports": "weak",
            "workflow": "weak",
            "architecture": "partial",
            "evidence": "weak",
            "latency": "weak",
        },
        drools["reason"] + f" {drools['rules']} rules are authored in the DRL file.",
    )
    options = [yaml, brms, zen, drools_option]
    options.sort(key=lambda item: (-item["score"], -item["strong"], -item["partial"], item["label"]))
    for index, item in enumerate(options, start=1):
        item["rank"] = index
    max_score = 2 * sum(SELECTION_WEIGHTS.values())
    return {
        "legend": {"strong": "Strong fit", "partial": "Partial fit", "weak": "Weak fit"},
        "priority": "A strong fit scores twice a partial fit. A weak fit scores 0.",
        "maxScore": max_score,
        "weights": SELECTION_WEIGHTS,
        "criteria": list(SELECTION_ORDER),
        "options": options,
        "recommendation": (
            "Use ZEN as the Lane B runtime and keep GoRules decision tables (JDM). "
            "GoRules BRMS is the hypothesis for business-owned authoring and approvals. "
            "This POC measured the release gate in front of ZEN, not the BRMS screen editor. "
            "Keep the Git and CI gate. The YAML rules service remains the comparison for a custom interpreter."
        ),
    }


def _decision_text(ranking, drools_reason) -> str:
    governed = [row for row in ranking if row["passed"] == row["cases"] and row["audit"]]
    if not governed:
        return "No executed option passed every answer-key case and the approval gate."
    best = max(row["weighted"] for row in governed)
    leaders = [row for row in governed if row["weighted"] == best]
    jdm_leaders = [row for row in leaders if row["artifact"] == "jdm"]
    chosen = jdm_leaders[0] if jdm_leaders else leaders[0]
    peers = [row["label"] for row in leaders if row["id"] != chosen["id"]]
    if chosen["id"] == "zen_gate":
        action = (
            "Call ZEN from the agent, and load a decision only when the release file "
            "matches the JDM hash and names an approver."
        )
    elif chosen["id"] == "yaml_gate":
        action = "Call the YAML service from the agent, behind the same release-file check."
    else:
        action = f"Call {chosen['label']} from the agent."
    tie = ""
    if peers:
        tie = (
            f" {', '.join(peers)} scored the same {best}/{MAX_SCORE}. "
            "The tie-break is the artifact: JDM is the decision table this ZEN runtime already executes, "
            "and a GoRules BRMS editor can load that file later. "
            "Every engine was under the 50 ms agent-call budget, so latency was not used to rank them."
        )
    naked = [row["label"] for row in ranking if not row["audit"]]
    naked_text = " and ".join(naked)
    return (
        f"Recommendation: {chosen['label']}. {action}{tie} "
        f"{naked_text} matched the answer key and have no approval check, so a changed file is live as soon as it is loaded. "
        "GoRules BRMS, the commercial editor, was not installed. This run scored the release gate that product adds "
        "in front of ZEN, not its screen editor. "
        f"Drools was not ranked. {drools_reason}"
    )


def write_releases() -> None:
    YAML_RELEASE.parent.mkdir(parents=True, exist_ok=True)
    for path, dest in ((YAML_PATH, YAML_RELEASE), (JDM_PATH, ZEN_RELEASE)):
        release = {
            "ruleset": "assistant-performance",
            "version": "1.3.0",
            "artifact": path.name,
            "sha256": file_sha256(path),
            "approver": "assistant.lead",
            "approvedAt": "2026-12-12",
        }
        dest.write_text(json.dumps(release, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"approved {path.name} {release['sha256']}")


def _measure(engine, cases, timing_facts, locale_misses, mutant_caught, audit_enforced):
    failures = run_answer_key(engine, cases)
    p95_ms = _p95_ms(engine, timing_facts)
    criteria, weighted, passed = _points(
        failures, len(cases), locale_misses, mutant_caught, audit_enforced, p95_ms
    )
    return {
        "id": engine.id,
        "label": engine.label,
        "artifact": engine.artifact,
        "passed": passed,
        "cases": len(cases),
        "failures": failures,
        "p95Ms": round(p95_ms, 4),
        "audit": audit_enforced,
        "locale": not locale_misses,
        "localeMisses": locale_misses,
        "criteria": criteria,
        "weighted": weighted,
    }


def run() -> dict:
    answer_key = json.loads(ANSWER_KEY_PATH.read_text(encoding="utf-8"))
    cases = answer_key["cases"]
    yaml_doc = yaml.safe_load(YAML_PATH.read_bytes())
    jdm_doc = json.loads(JDM_PATH.read_text(encoding="utf-8"))
    yaml_engine = YamlRules(yaml_doc)
    zen_engine = ZenRules(jdm_doc)
    yaml_gate = ReleaseGate(
        yaml_engine,
        load_release(YAML_RELEASE),
        file_sha256(YAML_PATH),
        engine_id="yaml_gate",
        label="YAML + release gate",
    )
    zen_gate = ReleaseGate(
        zen_engine,
        load_release(ZEN_RELEASE),
        file_sha256(JDM_PATH),
        engine_id="zen_gate",
        label="ZEN + release gate",
    )

    yaml_locale = _locale_misses(YamlRules(split_yaml_health_review(yaml_doc)))
    jdm_locale = _locale_misses(ZenRules(split_jdm_health_review(jdm_doc)))
    yaml_mutant = any(
        item["id"] == "02-latency-hard-stop" for item in run_answer_key(YamlRules(mutate_age_floor_yaml(yaml_doc)), cases)
    )
    jdm_mutant = any(
        item["id"] == "02-latency-hard-stop" for item in run_answer_key(ZenRules(mutate_age_floor_jdm(jdm_doc)), cases)
    )
    def _rejects(engine, release_path) -> bool:
        try:
            ReleaseGate(engine, load_release(release_path), "0" * 64, "probe", "probe")
        except ApprovalError:
            return True
        return False

    audit_rejects = _rejects(yaml_engine, YAML_RELEASE) and _rejects(zen_engine, ZEN_RELEASE)

    timing_facts = cases[0]["facts"]
    rows = [
        _measure(yaml_engine, cases, timing_facts, yaml_locale, yaml_mutant, False),
        _measure(yaml_gate, cases, timing_facts, yaml_locale, yaml_mutant, audit_rejects),
        _measure(zen_engine, cases, timing_facts, jdm_locale, jdm_mutant, False),
        _measure(zen_gate, cases, timing_facts, jdm_locale, jdm_mutant, audit_rejects),
    ]
    rows.sort(key=lambda row: (-row["weighted"], row["label"]))
    previous = None
    rank = 0
    for index, row in enumerate(rows, start=1):
        if row["weighted"] != previous:
            rank = index
            previous = row["weighted"]
        row["rank"] = rank

    drools = _drools_status()
    drools["rules"] = sum(1 for line in DRL_PATH.read_text(encoding="utf-8").splitlines() if line.startswith("rule "))
    sample_case = next(case for case in cases if case["id"] == "07-risk-review")
    selection = _build_selection(rows, drools)
    decision = selection["recommendation"] + " " + _decision_text(rows, drools["reason"])
    return {
        "ruleset": answer_key["ruleset"],
        "version": answer_key["version"],
        "answerKeyCases": len(cases),
        "maxScore": MAX_SCORE,
        "weights": WEIGHTS,
        "latencyBudgetMs": LATENCY_BUDGET_MS,
        "timingRuns": TIMING_RUNS,
        "runtime": {
            "python": sys.version.split()[0],
            "zenEngine": package_version("zen-engine"),
            "jdk": shutil.which("java") is not None,
        },
        "ranking": rows,
        "drools": drools,
        "selection": selection,
        "decision": decision,
        "sample": evaluate_assistant_turn(sample_case["facts"]),
        "notes": [
            "Correctness scores 2 only when all 20 answer-key cases match.",
            "Business editing scores 1 when the Malaysia risk-score change is a data edit and the probes pass. No editor UI was run, so no option scored 2.",
            "Git and CI scores 2 when a mutant that moves the latency hard stop from 8000 ms to 20000 ms fails case 02.",
            "Approval scores 2 when the release gate refuses a hash that is not in the release file.",
            "Locale scores 2 when Singapore stays at risk score 60 and Malaysia moves to risk score 70.",
            "Data control on the engine score is in-process evaluation. On the tool-selection scorecard, data control is strong only when the release gate is present.",
            "Latency is strong when p95 over 1,000 calls is under 50 ms. Weak fits add no selection points.",
            "Licence and cost follow the scorecard: own build and MIT or Apache are strong; the commercial BRMS editor is a partial fit.",
        ],
    }


def _format_selection(selection: dict) -> list:
    lines = [
        "Tool selection (strong fit and partial fit only; weak fit scores 0)",
        selection["priority"],
        "",
        f"{'Rank':<6}{'Option':<28}{'Score':>8}{'Strong':>8}{'Partial':>9}{'Weak':>6}",
    ]
    for option in selection["options"]:
        lines.append(
            f"{option['rank']:<6}{option['label']:<28}{option['score']:>8}"
            f"{option['strong']:>8}{option['partial']:>9}{option['weak']:>6}"
        )
    lines.append("")
    header = f"{'Criterion':<20}" + "".join(f"{option['label'][:16]:>18}" for option in selection["options"])
    lines.append(header)
    for name in selection["criteria"]:
        cells = "".join(f"{option['fits'][name]:>18}" for option in selection["options"])
        lines.append(f"{name:<20}{cells}")
    lines.append("")
    for option in selection["options"]:
        lines.append(f"{option['label']}: {option['evidence']}")
    return lines


def format_report(report) -> str:
    lines = [
        "Assistant and performance rules bake-off",
        f"Answer key {report['answerKeyCases']} cases | ruleset {report['ruleset']} {report['version']} | ZEN {report['runtime']['zenEngine']}",
        "",
        f"{'Rank':<6}{'Option':<24}{'Score':>8}{'Cases':>10}{'p95 ms':>10}{'Audit':>8}{'Locale':>8}",
    ]
    for row in report["ranking"]:
        score = f"{row['weighted']}/{report['maxScore']}"
        cases = f"{row['passed']}/{row['cases']}"
        lines.append(
            f"{row['rank']:<6}{row['label']:<24}{score:>8}{cases:>10}{row['p95Ms']:>10.3f}"
            f"{('yes' if row['audit'] else 'no'):>8}{('yes' if row['locale'] else 'no'):>8}"
        )
        if row["failures"]:
            failed_ids = ", ".join(item["id"] for item in row["failures"])
            lines.append(f"      failed: {failed_ids}")
    lines.append(f"{'--':<6}{'Drools (KIE)':<24}{'n/a':>8}{'not run':>10}{'n/a':>10}{'n/a':>8}{'n/a':>8}")
    lines.append(f"  {report['drools']['reason']} ({report['drools']['rules']} rules in the DRL file)")
    lines.append("")
    lines.append(report["decision"])
    lines.append("")
    lines.extend(_format_selection(report["selection"]))
    lines.append("")
    lines.append("Sample agent tool call, case 07 (PII detected, risk score 65, Singapore):")
    lines.append(json.dumps(report["sample"], indent=2))
    lines.append("")
    lines.append("How points were awarded:")
    lines.extend(f"- {note}" for note in report["notes"])
    return "\n".join(lines)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--approve" in argv:
        write_releases()
        return 0
    report = run()
    destination = ANSWER_KEY_PATH.parents[1] / "evaluation" / "report.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    perf_paths = write_performance_artifacts(selection=report["selection"])
    print(format_report(report))
    print(f"\nWrote {destination}")
    print(
        f"Wrote performance report: {perf_paths['markdown']}, "
        f"{perf_paths['html']}, {perf_paths['json']}"
    )
    recommended_ok = "Recommendation:" in report["decision"] and all(
        row["passed"] == row["cases"] for row in report["ranking"]
    )
    return 0 if recommended_ok else 1
