"""Tools the orchestrator may call after the golden execution router."""

from poc.engines import load_zen_release_gate


def underwrite_term_life(facts: dict) -> dict:
    """Return a versioned underwriting decision for term life new business.

    The release gate refuses to run when the JDM file hash has no approval.
    """
    return load_zen_release_gate().evaluate(facts)
