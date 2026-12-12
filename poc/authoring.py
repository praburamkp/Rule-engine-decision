import copy


LOCALE_BASE = {
    "responseMs": 800,
    "tokenCount": 500,
    "piiDetected": True,
    "intentClass": 2,
    "sensitivity": "none",
}


LOCALE_PROBES = [
    {
        "name": "SG PII risk 65 stays on review",
        "facts": {**LOCALE_BASE, "region": "SG", "riskScore": 65},
        "decision": "Refer",
        "reasonCode": "RISK_REVIEW",
    },
    {
        "name": "MY PII risk 65 drops below the new threshold",
        "facts": {**LOCALE_BASE, "region": "MY", "riskScore": 65},
        "decision": "Accept",
        "reasonCode": "ALLOW_WITH_TRACE",
    },
    {
        "name": "MY PII risk 70 stays on review",
        "facts": {**LOCALE_BASE, "region": "MY", "riskScore": 70},
        "decision": "Refer",
        "reasonCode": "RISK_REVIEW",
    },
]


def split_yaml_health_review(document: dict) -> dict:
    """Malaysia PII review threshold moves from 60 to 70. Singapore stays at 60."""
    edited = copy.deepcopy(document)
    rules = []
    for rule in edited["rules"]:
        if rule["id"] != "risk-review":
            rules.append(rule)
            continue
        singapore = copy.deepcopy(rule)
        singapore["id"] = "risk-review-sg"
        singapore["when"]["region"] = {"eq": "SG"}
        malaysia = copy.deepcopy(rule)
        malaysia["id"] = "risk-review-my"
        malaysia["when"]["region"] = {"eq": "MY"}
        malaysia["when"]["riskScore"] = {"gte": 70}
        rules.extend([singapore, malaysia])
    edited["rules"] = rules
    return edited


def split_jdm_health_review(document: dict) -> dict:
    """Same Malaysia-only threshold change, applied to decision-table cells."""
    edited = copy.deepcopy(document)
    table = next(node for node in edited["nodes"] if node["type"] == "decisionTableNode")
    rules = []
    for rule in table["content"]["rules"]:
        if rule["_id"] != "risk-review":
            rules.append(rule)
            continue
        singapore = copy.deepcopy(rule)
        singapore["_id"] = "risk-review-sg"
        singapore["region"] = '== "SG"'
        malaysia = copy.deepcopy(rule)
        malaysia["_id"] = "risk-review-my"
        malaysia["region"] = '== "MY"'
        malaysia["riskScore"] = ">= 70"
        rules.extend([singapore, malaysia])
    table["content"]["rules"] = rules
    return edited


def mutate_age_floor_yaml(document: dict) -> dict:
    edited = copy.deepcopy(document)
    for rule in edited["rules"]:
        if rule["id"] == "latency-hard-stop":
            rule["when"]["responseMs"]["gt"] = 20000
    return edited


def mutate_age_floor_jdm(document: dict) -> dict:
    edited = copy.deepcopy(document)
    table = next(node for node in edited["nodes"] if node["type"] == "decisionTableNode")
    for rule in table["content"]["rules"]:
        if rule["_id"] == "latency-hard-stop":
            rule["responseMs"] = "> 20000"
    return edited
