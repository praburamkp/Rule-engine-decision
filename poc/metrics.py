import math


def percentile(values, pct: float) -> float:
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def matches_underwriting(actual: dict, expected: dict) -> bool:
    return (
        actual.get("decision") == expected["decision"]
        and actual.get("reasonCodes") == [expected["reasonCode"]]
        and actual.get("evidenceRequired") == expected["evidenceRequired"]
        and actual.get("ruleSetVersion") == "1.3.0"
    )