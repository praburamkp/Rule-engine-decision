# Performance and evaluation report

Generated: `2026-12-12T08:42:14.224741+00:00`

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
Router latency: median p50 **0.0186 ms**, max p95 **0.0387 ms**.

| Case | Pass | Mode | Reason | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- |
| rt-01-knowledge-read | yes | APIM_DIRECT | GOLDEN_KNOWLEDGE_API | 0.0189 | 0.0387 |
| rt-02-performance-metrics | yes | APIM_DIRECT | GOLDEN_PERFORMANCE_API | 0.0182 | 0.0363 |
| rt-03-assistant-deterministic | yes | DETERMINISTIC | GOLDEN_ASSISTANT_RULES | 0.0204 | 0.0252 |
| rt-04-performance-stp | yes | DETERMINISTIC | GOLDEN_PERFORMANCE_STP | 0.0192 | 0.0198 |
| rt-05-partial-assistant-agentic | yes | AGENTIC | GOLDEN_GATHER_THEN_RULES | 0.006 | 0.0063 |
| rt-06-anomaly-agentic | yes | AGENTIC | GOLDEN_ANOMALY_AGENT | 0.009 | 0.0093 |
| rt-07-escalation-agentic | yes | AGENTIC | GOLDEN_ESCALATION | 0.0093 | 0.0097 |
| rt-08-default-agentic | yes | AGENTIC | GOLDEN_DEFAULT_AGENT | 0.0196 | 0.0205 |

## assistant_via_router

Lane B DETERMINISTIC, then ZEN assistant-turn rules (release gate).

**Summary:** 20/20 passed (100% pass rate).
End-to-end (router + rules, no simulation): max p95 **3.684 ms**, rules-only max p95 **3.594 ms**.

| Case | Pass | Decision | Reason | Router p95 | Rules p95 | Total p95 |
| --- | --- | --- | --- | --- | --- | --- |
| 01-allow-clean-sg | yes | Accept | ALLOW_CLEAN | 0.0522 | 0.6659 | 0.7064 |
| 02-latency-hard-stop | yes | Decline | LATENCY_HARD_STOP | 0.0336 | 0.453 | 0.5153 |
| 03-latency-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.0565 | 0.6521 | 0.7061 |
| 04-region | yes | Refer | REGION | 0.042 | 0.5532 | 0.6241 |
| 05-sensitive-content | yes | Refer | SENSITIVE_CONTENT | 0.0592 | 0.809 | 0.8786 |
| 06-risk-block | yes | Decline | RISK_BLOCK | 0.0357 | 0.5762 | 0.6293 |
| 07-risk-review | yes | Refer | RISK_REVIEW | 0.0374 | 0.5002 | 0.5504 |
| 08-token-budget | yes | Refer | TOKEN_BUDGET | 0.0272 | 0.4637 | 0.506 |
| 09-complex-intent | yes | Refer | COMPLEX_INTENT | 0.0281 | 0.5391 | 0.5783 |
| 10-allow-with-trace | yes | Accept | ALLOW_WITH_TRACE | 0.0339 | 0.5967 | 0.6358 |
| 11-target-inclusive | yes | Accept | ALLOW_CLEAN | 0.0632 | 0.785 | 0.8664 |
| 12-just-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.0403 | 0.5598 | 0.6143 |
| 13-hard-stop-boundary | yes | Refer | LATENCY_OVER_TARGET | 0.0426 | 0.628 | 0.7141 |
| 14-risk-60-no-pii | yes | Accept | ALLOW_WITH_TRACE | 0.0272 | 0.4702 | 0.5084 |
| 15-risk-60-pii | yes | Refer | RISK_REVIEW | 0.0306 | 0.4767 | 0.5158 |
| 16-risk-80-pii | yes | Decline | RISK_BLOCK | 0.0255 | 0.5146 | 0.5503 |
| 17-risk-79-pii | yes | Refer | RISK_REVIEW | 0.0429 | 0.7961 | 0.8625 |
| 18-tokens-8000-exact | yes | Accept | ALLOW_WITH_TRACE | 0.0276 | 0.4765 | 0.5154 |
| 19-tokens-8001 | yes | Refer | TOKEN_BUDGET | 0.0268 | 0.4642 | 0.4995 |
| 20-intent-at-2000 | yes | Accept | ALLOW_CLEAN | 0.0627 | 3.594 | 3.684 |

## agentic_architecture_journeys

Router plus path, in lane order: Lane A agent, Lane B rules, or Lane C direct API through APIM.

**Summary:** 5/5 passed (100% pass rate).

Projected latency by execution mode (includes simulation where applicable):
- **AGENTIC**: 1 case(s), max projected p95 **145.69 ms**
- **DETERMINISTIC**: 2 case(s), max projected p95 **39.96 ms**
- **APIM_DIRECT**: 2 case(s), max projected p95 **45.07 ms**

| Case | Pass | Mode | Decision | Measured p95 | Projected p95 | Simulated path ms |
| --- | --- | --- | --- | --- | --- | --- |
| jy-01-assistant-allow-clean | yes | DETERMINISTIC | Accept | 39.9624 | 39.9624 | 0.0 |
| jy-02-assistant-risk-review | yes | DETERMINISTIC | Refer | 1.4286 | 1.4286 | 0.0 |
| jy-03-partial-assistant-then-rules | yes | AGENTIC | Accept | 0.6881 | 145.6881 | 145.0 |
| jy-04-knowledge-search | yes | APIM_DIRECT | OK | 0.0495 | 45.0495 | 45.0 |
| jy-05-performance-metrics | yes | APIM_DIRECT | OK | 0.0693 | 45.0693 | 45.0 |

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

