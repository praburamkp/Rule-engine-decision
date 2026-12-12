# Assistant and performance rules bake-off

Illustrative decision for an **AI assistant chat** and **AI performance management** flow. The component view has three execution lines. Every request hits **golden rules** first (`rules/execution_router.yaml`) to choose one:

| Lane | Path | When | What runs |
|---|---|---|---|
| **A** | **AGENTIC** | Partial context, a performance anomaly, or an escalation | Orchestrator (simulated) plus optional rules |
| **B** | **DETERMINISTIC** | Governed assistant turn or in-budget performance check with complete data | ZEN assistant rules (`evaluate_assistant_turn`) |
| **C** | **APIM_DIRECT** | Knowledge lookup, or a performance metrics read | Direct API call through APIM (simulated latency in the POC) |

```text
Request → execution router → Lane A agent | Lane B rules | Lane C APIM
```

Latency and risk thresholds are sample values for the bake-off: 2.5 s target and 8 s hard stop. They are not a production manual.

## Which tool to choose

The proof of concept compared four rules options the way the scorecard does: **strong fit scores twice a partial fit, and a weak fit scores 0**.

| Rank | Option | Score | What the run showed |
|---|---|---|---|
| 1 | **GoRules BRMS (hypothesis)** | **70/82** | ZEN plus a release gate: hash, approver, 20/20 cases. The commercial screen editor was not installed, so business editing stays a partial fit. |
| 2 | ZEN Engine alone | 66/82 | Same decisions and a strong architecture fit. A changed file goes live as soon as it is loaded. |
| 3 | YAML rules service | 60/82 | Same decisions, fastest of the four. It is a custom interpreter with no approval check. |
| 4 | Drools (KIE) | 11/82 | Ten rules are written. They were not executed, because no JDK was on the machine. |

**Decision: GoRules BRMS (hypothesis), rank 1, 70/82.** That option is the ZEN runtime on Lane B, the GoRules decision tables (JDM), and the Git and CI release gate. The commercial screen editor was not installed, so licence, cost, business editing, and architecture stay partial, and those partials are already in the 70. ZEN Engine alone stays rank 2. The YAML rules service stays rank 3. Drools stays rank 4 until it is executed.

Evidence from this run: router **8/8**, assistant decisions **20/20**, journeys **5/5**. A Singapore risk score of 65 with personal data refers for review; moving the Malaysia review line from 60 to 70 changes only the Malaysia case. A Git mutant that relaxes the 8 s hard stop to 20 s fails the expected case. The release gate refuses a file whose hash is not approved.

Latency did not separate the engines that ran. Over 1,000 calls, p95 was **0.79 ms** for ZEN with the gate, **2.14 ms** for ZEN alone, and **under 0.05 ms** for both YAML options. The budget was 50 ms. Drools has no latency figure because it did not run. On the journeys, Lane B is the measured path (about 3 ms). Lane A adds about 145 ms of simulated agent time, and Lane C adds 45 ms of simulated API time.

The management write-up is **`docs/rules-engine-selection.docx`**. The same scorecard, with reports, workflow, architecture, evidence, and latency, is in **`evaluation/performance_report.html`**.

| Artifact | Role |
|---|---|
| `rules/execution_router.yaml` | Golden routing rules |
| `rules/assistant_performance.jdm.json` | Assistant-turn rules (ZEN) |
| `answer_key/routing_cases.json` | 8 router answer-key cases |
| `answer_key/cases.json` | 20 assistant-turn answer-key cases |
| `answer_key/journey_cases.json` | 5 end-to-end journeys |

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
