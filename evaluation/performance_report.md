# Performance and evaluation report

Generated: `2026-12-12T08:11:03.230549+00:00`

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
Router latency: median p50 **0.0239 ms**, max p95 **0.0583 ms**.

| Case | Pass | Mode | Reason | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- |
| rt-01-knowledge-read | yes | APIM_DIRECT | GOLDEN_KNOWLEDGE_API | 0.0258 | 0.0583 |
| rt-02-performance-metrics | yes | APIM_DIRECT | GOLDEN_PERFORMANCE_API | 0.0281 | 0.0289 |
| rt-03-assistant-deterministic | yes | DETERMINISTIC | GOLDEN_ASSISTANT_RULES | 0.022 | 0.0225 |
| rt-04-performance-stp | yes | DETERMINISTIC | GOLDEN_PERFORMANCE_STP | 0.0316 | 0.032 |
| rt-05-partial-assistant-agentic | yes | AGENTIC | GOLDEN_GATHER_THEN_RULES | 0.0102 | 0.0104 |
| rt-06-anomaly-agentic | yes | AGENTIC | GOLDEN_ANOMALY_AGENT | 0.0144 | 0.0147 |
| rt-07-escalation-agentic | yes | AGENTIC | GOLDEN_ESCALATION | 0.015 | 0.0152 |
| rt-08-default-agentic | yes | AGENTIC | GOLDEN_DEFAULT_AGENT | 0.0311 | 0.0314 |

## assistant_via_router

Lane B DETERMINISTIC, then ZEN assistant-turn rules (release gate).

**Summary:** 20/20 passed (100% pass rate).
End-to-end (router + rules, no simulation): max p95 **70.1216 ms**, rules-only max p95 **70.0174 ms**.

| Case | Pass | Decision | Reason | Router p95 | Rules p95 | Total p95 |
| --- | --- | --- | --- | --- | --- | --- |
| 01-allow-clean-sg | yes | Accept | ALLOW_CLEAN | 0.0724 | 0.8142 | 0.9218 |
| 02-latency-hard-stop | yes | Decline | LATENCY_HARD_STOP | 0.0709 | 1.2137 | 1.3175 |
| 03-latency-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.0461 | 0.9561 | 1.0414 |
| 04-region | yes | Refer | REGION | 0.0579 | 1.0723 | 1.1407 |
| 05-sensitive-content | yes | Refer | SENSITIVE_CONTENT | 0.0414 | 0.6147 | 0.6961 |
| 06-risk-block | yes | Decline | RISK_BLOCK | 0.0406 | 0.6843 | 0.7691 |
| 07-risk-review | yes | Refer | RISK_REVIEW | 0.0342 | 0.8511 | 0.901 |
| 08-token-budget | yes | Refer | TOKEN_BUDGET | 0.085 | 2.0096 | 2.0666 |
| 09-complex-intent | yes | Refer | COMPLEX_INTENT | 0.0413 | 0.7452 | 0.9814 |
| 10-allow-with-trace | yes | Accept | ALLOW_WITH_TRACE | 0.0479 | 0.879 | 1.0765 |
| 11-target-inclusive | yes | Accept | ALLOW_CLEAN | 0.0673 | 1.9146 | 1.9933 |
| 12-just-over-target | yes | Refer | LATENCY_OVER_TARGET | 0.0612 | 0.829 | 0.9105 |
| 13-hard-stop-boundary | yes | Refer | LATENCY_OVER_TARGET | 0.0397 | 0.6768 | 0.8037 |
| 14-risk-60-no-pii | yes | Accept | ALLOW_WITH_TRACE | 0.0361 | 0.8353 | 1.323 |
| 15-risk-60-pii | yes | Refer | RISK_REVIEW | 0.0375 | 0.6954 | 0.7655 |
| 16-risk-80-pii | yes | Decline | RISK_BLOCK | 0.0537 | 0.7825 | 0.9308 |
| 17-risk-79-pii | yes | Refer | RISK_REVIEW | 0.0831 | 6.6529 | 6.7511 |
| 18-tokens-8000-exact | yes | Accept | ALLOW_WITH_TRACE | 0.0835 | 70.0174 | 70.1216 |
| 19-tokens-8001 | yes | Refer | TOKEN_BUDGET | 0.0848 | 2.3449 | 2.4333 |
| 20-intent-at-2000 | yes | Accept | ALLOW_CLEAN | 0.0686 | 1.1475 | 1.2812 |

## agentic_architecture_journeys

Router plus path, in lane order: Lane A agent, Lane B rules, or Lane C direct API through APIM.

**Summary:** 5/5 passed (100% pass rate).

Projected latency by execution mode (includes simulation where applicable):
- **AGENTIC**: 1 case(s), max projected p95 **150.06 ms**
- **DETERMINISTIC**: 2 case(s), max projected p95 **2.83 ms**
- **APIM_DIRECT**: 2 case(s), max projected p95 **45.07 ms**

| Case | Pass | Mode | Decision | Measured p95 | Projected p95 | Simulated path ms |
| --- | --- | --- | --- | --- | --- | --- |
| jy-01-assistant-allow-clean | yes | DETERMINISTIC | Accept | 2.8287 | 2.8287 | 0.0 |
| jy-02-assistant-risk-review | yes | DETERMINISTIC | Refer | 2.7473 | 2.7473 | 0.0 |
| jy-03-partial-assistant-then-rules | yes | AGENTIC | Accept | 5.0649 | 150.0649 | 145.0 |
| jy-04-knowledge-search | yes | APIM_DIRECT | OK | 0.0672 | 45.0672 | 45.0 |
| jy-05-performance-metrics | yes | APIM_DIRECT | OK | 0.0453 | 45.0453 | 45.0 |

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

