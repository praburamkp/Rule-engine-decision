# Performance and evaluation report

Generated: `2026-12-12T10:14:04.514894+00:00`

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
Router latency: median p50 **0.0149 ms**, max p95 **0.0204 ms**.

| Case | Pass | Mode | Reason | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- |
| rt-01-knowledge-read | yes | APIM_DIRECT | GOLDEN_KNOWLEDGE_API | 0.016 | 0.0169 |
| rt-02-performance-metrics | yes | APIM_DIRECT | GOLDEN_PERFORMANCE_API | 0.018 | 0.0189 |
| rt-03-assistant-deterministic | yes | DETERMINISTIC | GOLDEN_ASSISTANT_RULES | 0.0138 | 0.0141 |
| rt-04-performance-stp | yes | DETERMINISTIC | GOLDEN_PERFORMANCE_STP | 0.0198 | 0.0204 |
| rt-05-partial-assistant-agentic | yes | AGENTIC | GOLDEN_GATHER_THEN_RULES | 0.0062 | 0.0064 |
| rt-06-anomaly-agentic | yes | AGENTIC | GOLDEN_ANOMALY_AGENT | 0.0089 | 0.0092 |
| rt-07-escalation-agentic | yes | AGENTIC | GOLDEN_ESCALATION | 0.0094 | 0.0096 |
| rt-08-default-agentic | yes | AGENTIC | GOLDEN_DEFAULT_AGENT | 0.0191 | 0.0196 |

## assistant_via_router

Lane B DETERMINISTIC, then ZEN assistant-turn rules (release gate).

**Summary:** 20/20 passed (100% pass rate).
End-to-end (router + rules, no simulation): max p95 **49.1515 ms**, rules-only max p95 **49.0502 ms**.

| Case | Pass | Decision | Reason | Router p95 | Rules p95 | Total p95 |
| --- | --- | --- | --- | --- | --- | --- |
| 01-allow-clean-sg | yes | Accept | ALLOW_CLEAN | 0.0357 | 0.95 | 1.0091 |
| 02-latency-hard-stop | yes | Decline | LATENCY_HARD_STOP | 0.057 | 1.2832 | 1.3697 |
| 03-latency-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.0597 | 0.9007 | 1.0171 |
| 04-region | yes | Refer | REGION | 0.0481 | 0.7033 | 0.762 |
| 05-sensitive-content | yes | Refer | SENSITIVE_CONTENT | 0.0562 | 0.8066 | 0.8515 |
| 06-risk-block | yes | Decline | RISK_BLOCK | 0.0436 | 0.7642 | 0.8106 |
| 07-risk-review | yes | Refer | RISK_REVIEW | 0.0433 | 0.8107 | 0.8715 |
| 08-token-budget | yes | Refer | TOKEN_BUDGET | 0.0421 | 0.7394 | 0.8463 |
| 09-complex-intent | yes | Refer | COMPLEX_INTENT | 0.0597 | 0.7191 | 0.7882 |
| 10-allow-with-trace | yes | Accept | ALLOW_WITH_TRACE | 0.0618 | 0.7675 | 0.8831 |
| 11-target-inclusive | yes | Accept | ALLOW_CLEAN | 0.0343 | 0.5864 | 0.6309 |
| 12-just-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.0344 | 0.5968 | 0.6637 |
| 13-hard-stop-boundary | yes | Refer | LATENCY_OVER_TARGET | 0.051 | 0.821 | 0.9427 |
| 14-risk-60-no-pii | yes | Accept | ALLOW_WITH_TRACE | 0.0433 | 0.8776 | 0.9327 |
| 15-risk-60-pii | yes | Refer | RISK_REVIEW | 0.0283 | 0.4486 | 0.4854 |
| 16-risk-80-pii | yes | Decline | RISK_BLOCK | 0.0421 | 0.6257 | 0.6947 |
| 17-risk-79-pii | yes | Refer | RISK_REVIEW | 0.0374 | 0.6151 | 0.6989 |
| 18-tokens-8000-exact | yes | Accept | ALLOW_WITH_TRACE | 0.0429 | 0.7581 | 0.8376 |
| 19-tokens-8001 | yes | Refer | TOKEN_BUDGET | 0.0823 | 49.0502 | 49.1515 |
| 20-intent-at-2000 | yes | Accept | ALLOW_CLEAN | 0.0953 | 6.0203 | 6.1404 |

## agentic_architecture_journeys

Router plus path, in lane order: Lane A agent, Lane B rules, or Lane C direct API through APIM.

**Summary:** 5/5 passed (100% pass rate).

Projected latency by execution mode (includes simulation where applicable):
- **AGENTIC**: 1 case(s), max projected p95 **145.88 ms**
- **DETERMINISTIC**: 2 case(s), max projected p95 **1.24 ms**
- **APIM_DIRECT**: 2 case(s), max projected p95 **45.05 ms**

| Case | Pass | Mode | Decision | Measured p95 | Projected p95 | Simulated path ms |
| --- | --- | --- | --- | --- | --- | --- |
| jy-01-assistant-allow-clean | yes | DETERMINISTIC | Accept | 1.2421 | 1.2421 | 0.0 |
| jy-02-assistant-risk-review | yes | DETERMINISTIC | Refer | 1.0313 | 1.0313 | 0.0 |
| jy-03-partial-assistant-then-rules | yes | AGENTIC | Accept | 0.8849 | 145.8849 | 145.0 |
| jy-04-knowledge-search | yes | APIM_DIRECT | OK | 0.047 | 45.047 | 45.0 |
| jy-05-performance-metrics | yes | APIM_DIRECT | OK | 0.0198 | 45.0198 | 45.0 |

## Tool selection

The decision follows this scorecard. Strong fit scores 2, partial fit scores 1, weak fit scores 0.

A strong fit scores twice a partial fit. A weak fit scores 0.

Decision: GoRules BRMS (hypothesis) is rank 1 at 70/82. A strong fit scores twice a partial fit, and a weak fit scores 0. GoRules BRMS (hypothesis) is the only option with strong data control and strong reports. That choice runs the ZEN runtime on Lane B, keeps the GoRules decision tables (JDM), and loads a decision only when the release file matches the JDM hash and names an approver. The commercial screen editor was not installed, so licence, cost, business editing, and architecture stay partial. ZEN Engine alone is rank 2 at 66/82: the same answers, and a changed file goes live on load. YAML rules service is rank 3 at 60/82. Drools (KIE) is rank 4 at 11/82 and was not executed. Latency stayed under 50 ms for every engine that ran, so it did not change this order.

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

