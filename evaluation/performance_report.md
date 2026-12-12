# Performance and evaluation report

Generated: `2026-12-12T08:31:13.688662+00:00`

## Architecture

Agentic AI with golden-rules router

| Path | Role |
| --- | --- |
| **AGENTIC** | Lane A Agentic: assistant orchestrator (simulated overhead in POC) |
| **DETERMINISTIC** | Lane B Deterministic: versioned rules (ZEN, measured) |
| **APIM_DIRECT** | Lane C Direct API call through APIM (simulated latency in POC) |

Methodology: 10 warmup and 50 timed samples per case. totalProjectedMs adds documented simulation for agent and APIM paths; rules and router are measured.

## golden_execution_routing

Router chooses Lane A AGENTIC, Lane B DETERMINISTIC, or Lane C APIM_DIRECT before a model or APIM call.

**Summary:** 8/8 passed (100% pass rate).
Router latency: median p50 **0.0335 ms**, max p95 **0.1458 ms**.

| Case | Pass | Mode | Reason | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- |
| rt-01-knowledge-read | yes | APIM_DIRECT | GOLDEN_KNOWLEDGE_API | 0.0364 | 0.1389 |
| rt-02-performance-metrics | yes | APIM_DIRECT | GOLDEN_PERFORMANCE_API | 0.0387 | 0.0471 |
| rt-03-assistant-deterministic | yes | DETERMINISTIC | GOLDEN_ASSISTANT_RULES | 0.029 | 0.0302 |
| rt-04-performance-stp | yes | DETERMINISTIC | GOLDEN_PERFORMANCE_STP | 0.0415 | 0.0431 |
| rt-05-partial-assistant-agentic | yes | AGENTIC | GOLDEN_GATHER_THEN_RULES | 0.0128 | 0.0135 |
| rt-06-anomaly-agentic | yes | AGENTIC | GOLDEN_ANOMALY_AGENT | 0.0185 | 0.0191 |
| rt-07-escalation-agentic | yes | AGENTIC | GOLDEN_ESCALATION | 0.0305 | 0.0402 |
| rt-08-default-agentic | yes | AGENTIC | GOLDEN_DEFAULT_AGENT | 0.0614 | 0.1458 |

## assistant_via_router

Lane B DETERMINISTIC, then ZEN assistant-turn rules (release gate).

**Summary:** 20/20 passed (100% pass rate).
End-to-end (router + rules, no simulation): max p95 **27.8945 ms**, rules-only max p95 **27.7568 ms**.

| Case | Pass | Decision | Reason | Router p95 | Rules p95 | Total p95 |
| --- | --- | --- | --- | --- | --- | --- |
| 01-allow-clean-sg | yes | Accept | ALLOW_CLEAN | 0.1108 | 2.3998 | 2.5278 |
| 02-latency-hard-stop | yes | Decline | LATENCY_HARD_STOP | 0.1158 | 2.8053 | 2.9246 |
| 03-latency-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.1116 | 3.8483 | 4.1589 |
| 04-region | yes | Refer | REGION | 0.1115 | 2.2698 | 2.3858 |
| 05-sensitive-content | yes | Refer | SENSITIVE_CONTENT | 0.1049 | 2.7548 | 3.0473 |
| 06-risk-block | yes | Decline | RISK_BLOCK | 0.1074 | 1.7196 | 1.9164 |
| 07-risk-review | yes | Refer | RISK_REVIEW | 0.099 | 2.1048 | 2.2238 |
| 08-token-budget | yes | Refer | TOKEN_BUDGET | 0.1112 | 27.7568 | 27.8945 |
| 09-complex-intent | yes | Refer | COMPLEX_INTENT | 0.1246 | 4.0631 | 4.236 |
| 10-allow-with-trace | yes | Accept | ALLOW_WITH_TRACE | 0.0907 | 1.895 | 2.0124 |
| 11-target-inclusive | yes | Accept | ALLOW_CLEAN | 0.0943 | 1.9489 | 2.1715 |
| 12-just-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.0779 | 1.6879 | 1.8512 |
| 13-hard-stop-boundary | yes | Refer | LATENCY_OVER_TARGET | 0.0996 | 2.3899 | 2.5649 |
| 14-risk-60-no-pii | yes | Accept | ALLOW_WITH_TRACE | 0.0788 | 1.7628 | 1.848 |
| 15-risk-60-pii | yes | Refer | RISK_REVIEW | 0.0751 | 1.3604 | 1.6627 |
| 16-risk-80-pii | yes | Decline | RISK_BLOCK | 0.0815 | 1.4397 | 1.5254 |
| 17-risk-79-pii | yes | Refer | RISK_REVIEW | 0.0913 | 1.6912 | 1.8145 |
| 18-tokens-8000-exact | yes | Accept | ALLOW_WITH_TRACE | 0.0655 | 1.5058 | 1.6073 |
| 19-tokens-8001 | yes | Refer | TOKEN_BUDGET | 0.0772 | 1.6516 | 1.7394 |
| 20-intent-at-2000 | yes | Accept | ALLOW_CLEAN | 0.074 | 1.7314 | 1.8398 |

## agentic_architecture_journeys

Router plus path, in lane order: Lane A agent, Lane B rules, or Lane C direct API through APIM.

**Summary:** 5/5 passed (100% pass rate).

Projected latency by execution mode (includes simulation where applicable):
- **AGENTIC**: 1 case(s), max projected p95 **146.33 ms**
- **DETERMINISTIC**: 2 case(s), max projected p95 **1.89 ms**
- **APIM_DIRECT**: 2 case(s), max projected p95 **45.23 ms**

| Case | Pass | Mode | Decision | Measured p95 | Projected p95 | Simulated path ms |
| --- | --- | --- | --- | --- | --- | --- |
| jy-01-assistant-allow-clean | yes | DETERMINISTIC | Accept | 1.8929 | 1.8929 | 0.0 |
| jy-02-assistant-risk-review | yes | DETERMINISTIC | Refer | 1.4108 | 1.4108 | 0.0 |
| jy-03-partial-assistant-then-rules | yes | AGENTIC | Accept | 1.3299 | 146.3299 | 145.0 |
| jy-04-knowledge-search | yes | APIM_DIRECT | OK | 0.024 | 45.024 | 45.0 |
| jy-05-performance-metrics | yes | APIM_DIRECT | OK | 0.2279 | 45.2279 | 45.0 |

## Tool selection

Scorecard: ZEN as the runtime, GoRules BRMS for business-owned authoring and approvals. Strong fit scores 2, partial fit scores 1, weak fit scores 0.

A strong fit scores twice a partial fit. A weak fit scores 0.

Use ZEN as the Lane B runtime and keep GoRules decision tables (JDM). GoRules BRMS is the hypothesis for business-owned authoring and approvals. This POC measured the release gate in front of ZEN, not the BRMS screen editor. Keep the Git and CI gate. The YAML rules service remains the comparison for a custom interpreter.

| Criterion | GoRules BRMS (hypothesis) | ZEN Engine alone | YAML rules service | Drools (KIE) |
| --- | --- | --- | --- | --- |
| licence | partial | strong | strong | strong |
| cost | partial | strong | strong | strong |
| business_editing | partial | partial | partial | weak |
| git_ci | strong | strong | strong | weak |
| locale | strong | strong | strong | weak |
| data_control | strong | weak | weak | weak |
| rule_testing | strong | strong | strong | weak |
| reports | strong | partial | partial | weak |
| workflow | strong | strong | partial | weak |
| architecture | partial | strong | partial | partial |
| evidence | strong | strong | strong | weak |
| latency | strong | strong | strong | weak |
| Score | 70/82 | 66/82 | 60/82 | 11/82 |
| Rank | 1 | 2 | 3 | 4 |

Evidence

- **GoRules BRMS (hypothesis)** (Commercial editor, MIT runtime, cost $$): Commercial screen editor was not installed. Evidence is ZEN plus the release gate: JDM hash, approver, 20 answer-key cases, locale probes, and the Git mutant. Business editing stays partial until an underwriter changes a table in the editor.
- **ZEN Engine alone** (Open source, MIT, cost $): Executed through zen-engine on the JDM decision table. No release gate, so a changed file is live on load.
- **YAML rules service** (Own build, cost $): Executed in-process. 20 answer-key cases, locale probes, and the latency-mutant Git check. A changed YAML file is live as soon as it is loaded. No business editor.
- **Drools (KIE)** (Open source, Apache 2.0, cost $): No JDK on PATH. rules/assistant_performance.drl is authored and was not executed. 10 rules are authored in the DRL file.

