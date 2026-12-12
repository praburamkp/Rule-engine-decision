import hashlib
import json
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
YAML_PATH = ROOT / "rules" / "assistant_performance.yaml"
ROUTER_PATH = ROOT / "rules" / "execution_router.yaml"
JDM_PATH = ROOT / "rules" / "assistant_performance.jdm.json"
DRL_PATH = ROOT / "rules" / "assistant_performance.drl"
YAML_RELEASE = ROOT / "rules" / "releases" / "yaml.json"
ZEN_RELEASE = ROOT / "rules" / "releases" / "zen.json"
ANSWER_KEY_PATH = ROOT / "answer_key" / "cases.json"

_ZEN = None


class ApprovalError(Exception):
    """Raised when a ruleset has no matching approved release."""


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _zen_runtime():
    global _ZEN
    if _ZEN is None:
        import zen

        _ZEN = zen.ZenEngine()
    return _ZEN


def _clause_matches(actual, spec) -> bool:
    if not isinstance(spec, dict):
        return actual == spec
    checks = {
        "lt": lambda left, right: left < right,
        "gt": lambda left, right: left > right,
        "lte": lambda left, right: left <= right,
        "gte": lambda left, right: left >= right,
        "eq": lambda left, right: left == right,
        "notIn": lambda left, right: left not in right,
    }
    for operator, expected in spec.items():
        if operator not in checks:
            raise ValueError(f"unknown operator: {operator}")
        if not checks[operator](actual, expected):
            return False
    return True


def _route_result(outcome: dict, version: str) -> dict:
    return {
        "executionMode": outcome["executionMode"],
        "reasonCodes": [outcome["reasonCode"]],
        "apimOperation": outcome.get("apimOperation") or "",
        "ruleSetVersion": version,
        "traceId": str(uuid.uuid4()),
    }


def _tool_result(decision, reason_code, evidence, version) -> dict:
    return {
        "decision": decision,
        "reasonCodes": [reason_code],
        "evidenceRequired": list(evidence),
        "ruleSetVersion": version,
        "traceId": str(uuid.uuid4()),
    }


class YamlRules:
    id = "yaml"
    label = "YAML rules service"
    artifact = "yaml"

    def __init__(self, document: dict):
        if document.get("hitPolicy") != "first":
            raise ValueError("YAML ruleset only implements first-hit policy")
        self.version = str(document["version"])
        self._rules = document["rules"]

    @classmethod
    def from_bytes(cls, payload: bytes) -> "YamlRules":
        return cls(yaml.safe_load(payload))

    @classmethod
    def from_file(cls, path: Path) -> "YamlRules":
        return cls.from_bytes(path.read_bytes())

    def evaluate(self, facts: dict) -> dict:
        for rule in self._rules:
            when = rule.get("when") or {}
            if all(field in facts and _clause_matches(facts[field], spec) for field, spec in when.items()):
                outcome = rule["then"]
                return _tool_result(
                    outcome["decision"],
                    outcome["reasonCode"],
                    outcome.get("evidenceRequired") or [],
                    self.version,
                )
        raise RuntimeError("no YAML rule matched")


class YamlRoutingRules(YamlRules):
    """Golden rules that route to Lane A AGENTIC, Lane B DETERMINISTIC, or Lane C APIM_DIRECT."""

    def evaluate(self, context: dict) -> dict:
        for rule in self._rules:
            when = rule.get("when") or {}
            if all(field in context and _clause_matches(context[field], spec) for field, spec in when.items()):
                return _route_result(rule["then"], self.version)
        raise RuntimeError("no routing rule matched")


class ZenRules:
    id = "zen"
    label = "ZEN Engine alone"
    artifact = "jdm"

    def __init__(self, document: dict):
        self.version = str(document["x-version"])
        self._decision = _zen_runtime().create_decision(json.dumps(document))

    @classmethod
    def from_bytes(cls, payload: bytes) -> "ZenRules":
        return cls(json.loads(payload))

    @classmethod
    def from_file(cls, path: Path) -> "ZenRules":
        return cls.from_bytes(path.read_bytes())

    def evaluate(self, facts: dict) -> dict:
        result = self._decision.evaluate(facts)["result"]
        evidence = result.get("evidence") or ""
        return _tool_result(
            result["decision"],
            result["reasonCode"],
            [evidence] if evidence else [],
            self.version,
        )


class ReleaseGate:
    def __init__(self, inner, release: dict, artifact_sha256: str, engine_id: str, label: str):
        if release.get("sha256") != artifact_sha256:
            raise ApprovalError("artifact hash is not the approved release")
        if release.get("version") != inner.version:
            raise ApprovalError("release version does not match the ruleset")
        if release.get("ruleset") != "assistant-performance":
            raise ApprovalError("release ruleset mismatch")
        if not release.get("approver") or not release.get("approvedAt"):
            raise ApprovalError("approver and approvedAt are required")
        self.inner = inner
        self.version = release["version"]
        self.approver = release["approver"]
        self.id = engine_id
        self.label = label
        self.artifact = inner.artifact

    def evaluate(self, facts: dict) -> dict:
        result = self.inner.evaluate(facts)
        result["approvedBy"] = self.approver
        result["ruleSetVersion"] = self.version
        return result


def load_release(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_execution_router() -> YamlRoutingRules:
    return YamlRoutingRules.from_file(ROUTER_PATH)


def load_zen_release_gate() -> ReleaseGate:
    """Fail-closed tool runtime: ZEN executes only an approved JDM hash."""
    return ReleaseGate(
        ZenRules.from_file(JDM_PATH),
        load_release(ZEN_RELEASE),
        file_sha256(JDM_PATH),
        engine_id="zen_gate",
        label="ZEN + release gate",
    )
