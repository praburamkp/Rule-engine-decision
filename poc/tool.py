"""Tools the orchestrator may call after the golden execution router."""

from poc.engines import load_zen_release_gate


def evaluate_assistant_turn(facts: dict) -> dict:
    """Return a versioned decision for an assistant turn.

    Used by the chat app and by performance management when the router
    selects the deterministic line. The release gate refuses to run when
    the JDM file hash has no approval.
    """
    return load_zen_release_gate().evaluate(facts)
