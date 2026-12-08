# Business Inquiry Analyzer

**Devatrix Technologies — AI Engineer & Forward Deployed Engineer (FDE) Week 1 Assignment**

## 1. Introduction & Problem Statement

Software agencies and consulting teams receive client leads across emails, contact forms, WhatsApp, and LinkedIn as messy, unstructured messages. Sales and engineering staff spend significant time reading raw messages, copying details into spreadsheets or CRMs, and chasing missing budgets or timelines.

**Business Inquiry Analyzer** converts unstructured client inquiries into clean, validated JSON and CSV lead records using the **official Google Gen AI Python SDK (`google-genai`)** and **Pydantic**, while strictly avoiding hallucination: absent fields remain `null`, and incomplete or vague leads are automatically flagged for human review.

### How This Helps a Software House
- Turns free-text client messages into structured CRM-ready records (`service`, `project_type`, `budget`, `currency`, `deadline`, `summary`).
- Eliminates manual copy-paste intake and standardizes service categorization.
- Surfaces `needs_human_review` and concrete `review_reasons` so sales teams immediately know which follow-up questions to ask.

---

## 2. Key Features & Workflow

1. **Configurable Gemini Integration:** Loads `GEMINI_API_KEY`, `GEMINI_MODEL`, and timeout settings from `.env` using `python-dotenv`.
2. **Strict Pydantic Validation:** Enforces types, normalizes null-like strings to `None` (`null` in JSON), and validates `budget >= 0`.
3. **Two Prompting Strategies:**
   - `simple_prompt`: Natural-language JSON extraction prompt without schema enforcement.
   - `structured_prompt`: System-instructed, schema-guided extraction using Gemini's `response_schema`.
4. **Human-Review Flagging:** Flags empty, short, failed, missing-field, mismatched-currency, or ambiguously worded inquiries.
5. **Batch Resilience & Latency Tracking:** Handles empty inputs, malformed JSON, schema validation errors, timeouts, rate limits (`429`), and API failures per record without crashing the batch.
6. **Rigorous Evaluation:** Splits 24 synthetic inquiries into 12 development examples (for comparison) and 12 reserved evaluation examples (kept untouched during prompt design).

---

## 3. Technology Stack

- **Python 3.10+** (runs on standard CPU; no Docker or GPU required)
- **`google-genai`** (Official Google Gen AI Python SDK)
- **`pydantic` v2** (Data validation and JSON schema generation)
- **`pandas`** (CSV ingestion and export)
- **`python-dotenv`** (Environment variable loading)
- **`pytest`** (Mocked automated test suite)

---

## 4. Folder Structure

```text
devatrix-week-1/
├── src/
│   ├── __init__.py
│   ├── main.py          # CLI entry point for running extraction pipelines
│   ├── analyzer.py      # Gemini SDK client, retry/error handling, latency tracking
│   ├── schema.py        # Pydantic models & validators
│   ├── prompts.py       # Simple vs. structured prompt implementations
│   ├── config.py        # .env configuration & logging setup
│   ├── data_loader.py   # CSV loading for inquiries and ground truth
│   ├── validator.py     # JSON parsing & human-review flagging
│   ├── exporter.py      # CSV and JSON export utilities
│   └── evaluator.py     # Prompt comparison & evaluation report generator
├── data/
│   ├── inquiries.csv    # All 24 synthetic inquiries
│   ├── development.csv  # 12 development inquiries
│   └── evaluation.csv   # 12 reserved evaluation inquiries
├── results/
│   ├── expected_results.csv  # Ground-truth values for all 24 inquiries
│   ├── actual_results.csv    # Latest combined extraction outputs
│   ├── comparison_report.md  # Development-set prompt comparison
│   └── evaluation_report.md  # Reserved evaluation-set report
├── tests/
│   ├── __init__.py
│   ├── test_schema.py
│   ├── test_validator.py
│   └── test_analyzer.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 5. Setup & Installation (Windows PowerShell)

1. **Verify Python 3.10+ is installed:**
   ```powershell
   python --version
   ```

2. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configure your Gemini API key (free tier supported via Google AI Studio):**
   ```powershell
   Copy-Item .env.example .env
   ```
   Open `.env` and set your key and model ID:
   ```dotenv
   GEMINI_API_KEY=your_real_api_key_here
   GEMINI_MODEL=gemini-3.5-flash-lite
   GEMINI_TIMEOUT_SECONDS=30
   ```
   > **Security note:** `.env` is listed in `.gitignore`. Never commit API keys to GitHub.

---

## 6. Dataset & Prompt Execution

The project includes **24** fictional inquiries in `data/inquiries.csv` split evenly into:
- `data/development.csv` (12 examples: `INQ-001` – `INQ-012`)
- `data/evaluation.csv` (12 reserved examples: `INQ-013` – `INQ-024`)

### Run Both Approaches on the Development Split
```powershell
python -m src.main --split development --approach both --delay 2.0
python -m src.evaluator --split development
```
This saves predictions into `results/dev_simple_prompt.*`, `results/dev_structured_prompt.*`, `results/actual_results.*`, and generates `results/comparison_report.md`.

### Run Both Approaches on the Reserved Evaluation Split
```powershell
python -m src.main --split evaluation --approach both --delay 2.0
python -m src.evaluator --split evaluation
```
This generates `results/eval_simple_prompt.*`, `results/eval_structured_prompt.*`, `results/actual_results.*`, and `results/evaluation_report.md`.

---

## 7. Running Automated Tests

All unit tests use mocks and run offline without making Gemini API calls:

```powershell
pytest -v
```

---

## 8. Example Input & Output

**Input Inquiry (`INQ-002`):**
> "Hi team, we need a cross-platform mobile app development agency to build a fitness tracking mobile app for iOS and Android with workout logs and Apple Health sync. We have allocated 18500 GBP for the build."

**Validated JSON Output:**
```json
{
  "inquiry_id": "INQ-002",
  "split": "development",
  "approach": "structured_prompt",
  "service": "Mobile App Development",
  "project_type": "Fitness Tracking Mobile App",
  "budget": 18500.0,
  "currency": "GBP",
  "deadline": null,
  "summary": "Client wants a cross-platform iOS and Android fitness tracking mobile app with workout logs and Apple Health sync.",
  "needs_human_review": true,
  "review_reasons": [
    "Missing deadline"
  ],
  "status": "success",
  "error_message": null,
  "latency_seconds": 1.45
}
```

---

## 9. Evaluation Results (`gemini-3.5-flash-lite`)

Measured on the **12 reserved evaluation inquiries** ([results/evaluation_report.md](results/evaluation_report.md)) and **12 development inquiries** ([results/comparison_report.md](results/comparison_report.md)):

| Metric (Reserved Evaluation Set) | `simple_prompt` | `structured_prompt` |
| --- | ---: | ---: |
| Valid-Output Rate | 100.0% (12/12) | 100.0% (12/12) |
| Failed Requests | 0 | 0 |
| Average Latency | 3.15s | 4.13s |
| Human-Review Flag Accuracy | 91.7% | 100.0% |
| `service` Accuracy | 33.3% | 100.0% |
| `project_type` Accuracy | 66.7% | 100.0% |
| `budget` Accuracy | 100.0% | 100.0% |
| `currency` Accuracy | 100.0% | 100.0% |
| `deadline` Accuracy | 100.0% | 100.0% |
| `summary` Accuracy | 100.0% | 100.0% |

**Key takeaway:** Both approaches achieved 100% valid JSON output, but `structured_prompt` (using `system_instruction` + `response_schema`) eliminated category drift and null-handling errors on ambiguous messages (`INQ-018`, `INQ-024`), lifting `service` accuracy from 33.3% to 100.0% and `project_type` accuracy from 66.7% to 100.0%.

---

## 10. Limitations & Future Improvements

- **Free-Tier Rate Limits:** Running many inquiries back-to-back may hit requests-per-minute limits; use `--delay` to pace requests.
- **Exact String Scoring on Free Text:** Fields like `project_type` and `summary` admit valid paraphrases, so automated token-overlap scoring is an approximation compared to human review.
- **Future Improvements:** Add CRM webhook/Slack integration for flagged inquiries, support multi-language inquiry translation, and add asynchronous batch concurrency for paid-tier deployments.
