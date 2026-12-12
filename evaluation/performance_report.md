# Performance and evaluation report

Generated: `2026-12-12T07:27:24.898129+00:00`

## Architecture

Agentic AI with golden-rules router

| Path | Role |
| --- | --- |
| **AGENTIC** | Orchestrator LLM plus tools (simulated overhead in POC) |
| **DETERMINISTIC** | Versioned rules engine (ZEN, measured) |
| **APIM_DIRECT** | REST via API Management (simulated latency in POC) |

Methodology: 10 warmup and 50 timed samples per case. totalProjectedMs adds documented simulation for agent and APIM paths; rules and router are measured.

## golden_execution_routing

Router chooses AGENTIC, DETERMINISTIC, or APIM_DIRECT before LLM or APIM.

**Summary:** 8/8 passed (100% pass rate).
Router latency: median p50 **0.0126 ms**, max p95 **0.0307 ms**.

| Case | Pass | Mode | Reason | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- |
| rt-01-servicing-read | yes | APIM_DIRECT | GOLDEN_READ_API | 0.0078 | 0.0082 |
| rt-02-partner-quote | yes | APIM_DIRECT | GOLDEN_PARTNER_QUOTE | 0.0091 | 0.0307 |
| rt-03-uw-deterministic | yes | DETERMINISTIC | GOLDEN_STP_RULES | 0.0094 | 0.0097 |
| rt-04-claims-stp | yes | DETERMINISTIC | GOLDEN_CLAIMS_STP | 0.0147 | 0.0152 |
| rt-05-partial-uw-agentic | yes | AGENTIC | GOLDEN_GATHER_THEN_RULES | 0.012 | 0.0123 |
| rt-06-fraud-agentic | yes | AGENTIC | GOLDEN_FRAUD_AGENT | 0.0183 | 0.0187 |
| rt-07-complaint-agentic | yes | AGENTIC | GOLDEN_HUMAN_COMPLEX | 0.0148 | 0.0152 |
| rt-08-default-agentic | yes | AGENTIC | GOLDEN_DEFAULT_AGENT | 0.0132 | 0.0135 |

## underwriting_via_router

Golden route DETERMINISTIC then ZEN term-life rules (release gate).

**Summary:** 20/20 passed (100% pass rate).
End-to-end (router + rules, no simulation): max p95 **1.031 ms**, rules-only max p95 **0.9236 ms**.

| Case | Pass | Decision | Reason | Router p95 | Rules p95 | Total p95 |
| --- | --- | --- | --- | --- | --- | --- |
| 01-stp-clean-sg | yes | Accept | STP_CLEAN | 0.0213 | 0.5651 | 0.5952 |
| 02-age-under-18 | yes | Decline | AGE_OUT_OF_RANGE | 0.0426 | 0.7977 | 0.8313 |
| 03-age-over-65 | yes | Decline | AGE_OUT_OF_RANGE | 0.0547 | 0.8504 | 0.9183 |
| 04-jurisdiction | yes | Refer | JURISDICTION | 0.0417 | 0.9236 | 0.9762 |
| 05-medical-disclosure | yes | Refer | MEDICAL_DISCLOSURE | 0.0284 | 0.722 | 0.8183 |
| 06-health-decline | yes | Decline | HEALTH_DECLINE | 0.0341 | 0.5578 | 0.6047 |
| 07-health-review | yes | Refer | HEALTH_REVIEW | 0.0216 | 0.453 | 0.4869 |
| 08-high-sum | yes | Refer | HIGH_SUM_ASSURED | 0.04 | 0.8056 | 0.8542 |
| 09-occupation | yes | Refer | OCCUPATION | 0.0306 | 0.511 | 0.552 |
| 10-accept-with-evidence | yes | Accept | STP_WITH_EVIDENCE | 0.0239 | 0.4521 | 0.4931 |
| 11-age-18-inclusive | yes | Accept | STP_CLEAN | 0.0214 | 0.4512 | 0.4821 |
| 12-age-65-needs-evidence | yes | Accept | STP_WITH_EVIDENCE | 0.0212 | 0.4765 | 0.5183 |
| 13-clean-upper-bounds | yes | Accept | STP_CLEAN | 0.048 | 0.6898 | 0.7835 |
| 14-bmi-30-nonsmoker | yes | Accept | STP_WITH_EVIDENCE | 0.034 | 0.6335 | 0.6849 |
| 15-bmi-30-smoker | yes | Refer | HEALTH_REVIEW | 0.022 | 0.4697 | 0.5089 |
| 16-bmi-35-smoker | yes | Decline | HEALTH_DECLINE | 0.0205 | 0.4623 | 0.4922 |
| 17-bmi-34-9-smoker | yes | Refer | HEALTH_REVIEW | 0.0374 | 0.6908 | 0.7484 |
| 18-sum-1000000-exact | yes | Accept | STP_WITH_EVIDENCE | 0.0403 | 0.6573 | 0.7143 |
| 19-sum-1000001 | yes | Refer | HIGH_SUM_ASSURED | 0.0519 | 0.9181 | 1.031 |
| 20-occupation-at-250000 | yes | Accept | STP_CLEAN | 0.0484 | 0.5807 | 0.6375 |

## agentic_architecture_journeys

Router plus path: deterministic rules, simulated APIM, or agent with optional rules follow-up.

**Summary:** 5/5 passed (100% pass rate).

Projected latency by execution mode (includes simulation where applicable):
- **DETERMINISTIC**: 2 case(s), max projected p95 **1.22 ms**
- **AGENTIC**: 1 case(s), max projected p95 **145.97 ms**
- **APIM_DIRECT**: 2 case(s), max projected p95 **45.01 ms**

| Case | Pass | Mode | Decision | Measured p95 | Projected p95 | Simulated path ms |
| --- | --- | --- | --- | --- | --- | --- |
| jy-01-uw-stp-clean | yes | DETERMINISTIC | Accept | 1.2168 | 1.2168 | 0.0 |
| jy-02-uw-refer-rules | yes | DETERMINISTIC | Refer | 0.8694 | 0.8694 | 0.0 |
| jy-03-uw-partial-agent-then-rules | yes | AGENTIC | Accept | 0.9697 | 145.9697 | 145.0 |
| jy-04-policy-status-apim | yes | APIM_DIRECT | OK | 0.0083 | 45.0083 | 45.0 |
| jy-05-partner-quote-apim | yes | APIM_DIRECT | OK | 0.0148 | 45.0148 | 45.0 |

