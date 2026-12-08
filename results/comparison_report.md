# Prompt Comparison Report (Development Set)

- **Dataset Split:** `development`
- **Gemini Model:** `gemini-3.5-flash-lite`

## Summary Metrics

| Metric | simple_prompt | structured_prompt |
| --- | ---: | ---: |
| Total Inquiries | 12 | 12 |
| Valid Outputs | 12 | 12 |
| Failed Requests | 0 | 0 |
| Valid-Output Rate | 100.0% | 100.0% |
| Average Latency (s) | 5.70s | 3.08s |
| Human-Review Flag Accuracy | 100.0% | 100.0% |

## Per-Field Accuracy

| Field | simple_prompt | structured_prompt |
| --- | ---: | ---: |
| `service` | 58.3% | 100.0% |
| `project_type` | 75.0% | 83.3% |
| `budget` | 100.0% | 100.0% |
| `currency` | 100.0% | 100.0% |
| `deadline` | 83.3% | 100.0% |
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

- **INQ-002** (`status=success`, latency `10.62s`): service: expected='Mobile App Development', actual='cross-platform mobile app development'
- **INQ-003** (`status=success`, latency `11.61s`): service: expected='AI/ML', actual='AI/ML solution'
- **INQ-004** (`status=success`, latency `2.91s`): service: expected='Automation', actual='Workflow automation'; project_type: expected='Invoice Processing Automation', actual='PDF supplier invoice line item extraction and QuickBooks integration'
- **INQ-005** (`status=success`, latency `2.75s`): service: expected='Cloud/DevOps', actual='Cloud/DevOps engineering'; project_type: expected='AWS Cloud Migration', actual='Migrate legacy monolith to AWS with Terraform and automated backups'
- **INQ-006** (`status=success`, latency `3.89s`): deadline: expected=None, actual='this year'
- **INQ-007** (`status=success`, latency `4.14s`): deadline: expected='3 weeks', actual='3 weeks from kickoff'
- **INQ-010** (`status=success`, latency `3.06s`): project_type: expected='CRM Lead Sync Workflow', actual='Integration/Sync'
- **INQ-011** (`status=success`, latency `4.86s`): service: expected='Cybersecurity', actual='cybersecurity engagement'

### `structured_prompt`

- **INQ-004** (`status=success`, latency `1.78s`): project_type: expected='Invoice Processing Automation', actual='PDF invoice line item extraction and QuickBooks integration'
- **INQ-010** (`status=success`, latency `2.40s`): project_type: expected='CRM Lead Sync Workflow', actual='HubSpot CRM to Google Sheets and Slack synchronization'

