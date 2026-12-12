"""Agentic architecture entry: golden router then deterministic rules, agent, or APIM."""

import time
from typing import Callable

from poc.engines import load_execution_router
from poc.tool import underwrite_term_life

# POC placeholders for paths that are not executed in-process. Replace with real APIM and agent spans.
SIMULATED_MS = {
    "APIM_DIRECT": 45.0,
    "AGENTIC": 120.0,
    "AGENTIC_RULES_FOLLOWUP": 25.0,
}


def _stub_apim(operation: str, context: dict) -> dict:
    if operation == "policy-servicing-v1":
        return {
            "decision": "OK",
            "reasonCodes": ["APIM_POLICY_STATUS"],
            "payload": {"policyNumber": context.get("policyNumber"), "status": "IN_FORCE"},
        }
    if operation == "product-pricing-v2":
        return {
            "decision": "OK",
            "reasonCodes": ["APIM_QUOTE"],
            "payload": {"productCode": context.get("productCode"), "premiumMonthly": 88.5},
        }
    return {"decision": "OK", "reasonCodes": ["APIM_GENERIC"], "payload": {}}


def handle_request(
    context: dict,
    facts: dict | None = None,
    *,
    router=None,
    underwrite: Callable[[dict], dict] | None = None,
    simulated_ms: dict | None = None,
) -> dict:
    """Run golden routing and the selected execution path. Returns timings in milliseconds."""
    router = router or load_execution_router()
    underwrite = underwrite or underwrite_term_life
    simulated = simulated_ms or SIMULATED_MS

    started = time.perf_counter()
    route = router.evaluate(context)
    router_ms = (time.perf_counter() - started) * 1000

    mode = route["executionMode"]
    path_ms = 0.0
    simulated_ms_value = 0.0
    outcome = {}

    if mode == "DETERMINISTIC":
        if facts is None:
            raise ValueError("DETERMINISTIC underwriting requires applicant facts")
        path_started = time.perf_counter()
        outcome = underwrite(facts)
        path_ms = (time.perf_counter() - path_started) * 1000
    elif mode == "APIM_DIRECT":
        simulated_ms_value = simulated["APIM_DIRECT"]
        outcome = _stub_apim(route.get("apimOperation") or "", context)
    elif mode == "AGENTIC":
        simulated_ms_value = simulated["AGENTIC"]
        if facts is not None and context.get("regulatedDecision") and context.get("domain") == "underwriting":
            rules_started = time.perf_counter()
            outcome = underwrite(facts)
            path_ms = (time.perf_counter() - rules_started) * 1000
            simulated_ms_value += simulated["AGENTIC_RULES_FOLLOWUP"]
        else:
            outcome = {
                "decision": "PENDING",
                "reasonCodes": [route["reasonCodes"][0]],
                "agentPlan": "orchestrate_tools_and_explain",
            }
    else:
        raise ValueError(f"unknown execution mode: {mode}")

    total_measured_ms = router_ms + path_ms
    total_projected_ms = total_measured_ms + simulated_ms_value

    return {
        "route": route,
        "outcome": outcome,
        "performance": {
            "routerMs": round(router_ms, 4),
            "pathMeasuredMs": round(path_ms, 4),
            "pathSimulatedMs": round(simulated_ms_value, 4),
            "totalMeasuredMs": round(total_measured_ms, 4),
            "totalProjectedMs": round(total_projected_ms, 4),
        },
    }