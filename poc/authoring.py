import copy


LOCALE_BASE = {
    "age": 45,
    "sumAssured": 400000,
    "smoker": True,
    "occupationClass": 2,
    "disclosure": "none",
}

LOCALE_PROBES = [
    {
        "name": "SG smoker BMI 31 stays on review",
        "facts": {**LOCALE_BASE, "country": "SG", "bmi": 31},
        "decision": "Refer",
        "reasonCode": "HEALTH_REVIEW",
    },
    {
        "name": "MY smoker BMI 31 drops below the new threshold",
        "facts": {**LOCALE_BASE, "country": "MY", "bmi": 31},
        "decision": "Accept",
        "reasonCode": "STP_WITH_EVIDENCE",
    },
    {
        "name": "MY smoker BMI 32 stays on review",
        "facts": {**LOCALE_BASE, "country": "MY", "bmi": 32},
        "decision": "Refer",
        "reasonCode": "HEALTH_REVIEW",
    },
]


def split_yaml_health_review(document: dict) -> dict:
    """Malaysia smoker BMI refer threshold moves from 30 to 32. Singapore stays at 30."""
    edited = copy.deepcopy(document)
    rules = []
    for rule in edited["rules"]:
        if rule["id"] != "health-review":
            rules.append(rule)
            continue
        singapore = copy.deepcopy(rule)
        singapore["id"] = "health-review-sg"
        singapore["when"]["country"] = {"eq": "SG"}
        malaysia = copy.deepcopy(rule)
        malaysia["id"] = "health-review-my"
        malaysia["when"]["country"] = {"eq": "MY"}
        malaysia["when"]["bmi"] = {"gte": 32}
        rules.extend([singapore, malaysia])
    edited["rules"] = rules
    return edited


def split_jdm_health_review(document: dict) -> dict:
    """Same Malaysia-only threshold change, applied to decision-table cells."""
    edited = copy.deepcopy(document)
    table = next(node for node in edited["nodes"] if node["type"] == "decisionTableNode")
    rules = []
    for rule in table["content"]["rules"]:
        if rule["_id"] != "health-review":
            rules.append(rule)
            continue
        singapore = copy.deepcopy(rule)
        singapore["_id"] = "health-review-sg"
        singapore["country"] = '== "SG"'
        malaysia = copy.deepcopy(rule)
        malaysia["_id"] = "health-review-my"
        malaysia["country"] = '== "MY"'
        malaysia["bmi"] = ">= 32"
        rules.extend([singapore, malaysia])
    table["content"]["rules"] = rules
    return edited


def mutate_age_floor_yaml(document: dict) -> dict:
    edited = copy.deepcopy(document)
    for rule in edited["rules"]:
        if rule["id"] == "age-under-18":
            rule["when"]["age"]["lt"] = 10
    return edited


def mutate_age_floor_jdm(document: dict) -> dict:
    edited = copy.deepcopy(document)
    table = next(node for node in edited["nodes"] if node["type"] == "decisionTableNode")
    for rule in table["content"]["rules"]:
        if rule["_id"] == "age-under-18":
            rule["age"] = "< 10"
    return edited
