# Final Evaluation Report (Reserved Evaluation Set)

- **Dataset Split:** `evaluation`
- **Gemini Model:** `gemini-3.5-flash-lite`

## Summary Metrics

| Metric | simple_prompt | structured_prompt |
| --- | ---: | ---: |
| Total Inquiries | 12 | 12 |
| Valid Outputs | 12 | 12 |
| Failed Requests | 0 | 0 |
| Valid-Output Rate | 100.0% | 100.0% |
| Average Latency (s) | 3.15s | 4.13s |
| Human-Review Flag Accuracy | 91.7% | 100.0% |

## Per-Field Accuracy

| Field | simple_prompt | structured_prompt |
| --- | ---: | ---: |
| `service` | 33.3% | 100.0% |
| `project_type` | 66.7% | 100.0% |
| `budget` | 100.0% | 100.0% |
| `currency` | 100.0% | 100.0% |
| `deadline` | 100.0% | 100.0% |
| `summary` | 100.0% | 100.0% |

## Evaluation Methodology

- **Null Handling:** Absent fields in `expected_results.csv` are represented as `null`/`None`. Predicting `null` when expected is `null` counts as correct; hallucinating a value when `null` is expected, or missing an expected value, counts as incorrect.
- **`service`, `currency`, `deadline`:** Case-insensitive normalized exact match.
- **`budget`:** Numeric equality within `1e-6` tolerance (after `null` check).
- **`project_type`:** Case-insensitive exact/substring match or >= 60% meaningful token overlap.
- **`summary`:** Non-empty summary (>= 12 chars) with >= 25% meaningful token overlap against the expected summary (or both `null`).
- **Failed Requests:** Any inquiry whose API call failed, timed out, or failed JSON/Pydantic validation scores `0` across all fields for that record.

## Mismatches & Failures Detail

### `simple_prompt`

- **INQ-015** (`status=success`, latency `1.56s`): service: expected='AI/ML', actual='AI/ML document OCR and data extraction pipeline'; project_type: expected='Document OCR and Extraction Pipeline', actual='development'
- **INQ-016** (`status=success`, latency `8.26s`): service: expected='Automation', actual='HR onboarding automation'; project_type: expected='HR Onboarding Automation', actual=None
- **INQ-017** (`status=success`, latency `1.11s`): service: expected='Cloud/DevOps', actual='Cloud/DevOps support'
- **INQ-018** (`status=success`, latency `1.95s`): service: expected=None, actual='tech help'
- **INQ-020** (`status=success`, latency `6.04s`): service: expected='Cybersecurity', actual='Cybersecurity readiness audit'; project_type: expected='SOC 2 Readiness Audit', actual='SOC 2 compliance'
- **INQ-022** (`status=success`, latency `5.17s`): service: expected='AI/ML', actual='AI/ML engineering'
- **INQ-023** (`status=success`, latency `1.18s`): service: expected='Automation', actual='WhatsApp order notification bot development'; project_type: expected='WhatsApp Order Notification Bot', actual='automation workflows / Shopify integration'
- **INQ-024** (`status=success`, latency `6.59s`): service: expected=None, actual='software project'

### `structured_prompt`

All records matched expected values with zero errors.

