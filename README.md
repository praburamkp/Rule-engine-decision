# Term life rules bake-off

Illustrative new-business decision for an insurance **agentic architecture**. Every request hits **golden rules** first (`rules/execution_router.yaml`) to choose:

| Path | When | What runs |
|---|---|---|
| **APIM_DIRECT** | Read-only servicing, partner quote | Simulated APIM latency in POC |
| **DETERMINISTIC** | Regulated decision with complete data | ZEN term-life rules (`underwrite_term_life`) |
| **AGENTIC** | Partial data, fraud, complaints | Orchestrator (simulated) plus optional rules |

```text
Request → execution router → APIM | ZEN rules | Agent (+ tools)
```

Underwriting thresholds are sample values for the bake-off, not a real manual.

| Artifact | Role |
|---|---|
| `rules/execution_router.yaml` | Golden routing rules |
| `rules/uw_term_life.jdm.json` | Regulated underwriting (ZEN) |
| `oracle/routing_cases.json` | 8 router oracle cases |
| `oracle/cases.json` | 20 underwriting oracle cases |
| `oracle/journey_cases.json` | 5 end-to-end journeys |

```powershell
python -m pip install -r requirements.txt
python -m poc --approve
python -m poc
python -m poc --performance
```

- `python -m poc` — engine ranking plus writes `evaluation/report.json` and **performance reports**
- `python -m poc --performance` — only `evaluation/performance_report.md`, `.html`, `.json` (per-case latency tables)

Open **`evaluation/performance_report.html`** in a browser to review every test case, pass/fail, and p50/p95 timings.

Open **`docs/architecture-workflow.html`** for the call sequence: which Python function runs, which rule file it reads, and which path is a stub. The flowchart is **`docs/flowchart.svg`**.
