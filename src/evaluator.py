"""Evaluation and prompt-comparison logic for Business Inquiry Analyzer."""

from __future__ import annotations

import argparse
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import load_config, setup_logging
from src.data_loader import ExpectedRecord, load_expected_results_csv
from src.prompts import APPROACH_SIMPLE, APPROACH_STRUCTURED

logger = logging.getLogger(__name__)

_STOP_WORDS = {
    "a",
    "an",
    "and",
    "app",
    "application",
    "based",
    "build",
    "client",
    "custom",
    "for",
    "in",
    "into",
    "needs",
    "of",
    "on",
    "or",
    "platform",
    "solution",
    "system",
    "the",
    "to",
    "wants",
    "website",
    "with",
}

EXTRACTED_FIELDS = ("service", "project_type", "budget", "currency", "deadline", "summary")


@dataclass(frozen=True)
class FieldComparison:
    """Comparison outcome for a single inquiry across all six extracted fields."""

    inquiry_id: str
    approach: str
    status: str
    latency_seconds: float
    field_matches: dict[str, bool]
    mismatches: list[str]
    review_flag_match: bool
    error_message: Optional[str]


@dataclass(frozen=True)
class ApproachMetrics:
    """Aggregated evaluation metrics for one prompt approach."""

    approach: str
    total_records: int
    valid_outputs: int
    failed_requests: int
    valid_output_rate: float
    avg_latency_seconds: float
    field_accuracy: dict[str, float]
    review_flag_accuracy: float
    comparisons: list[FieldComparison]


def _clean_actual_str(value: object) -> Optional[str]:
    """Convert pandas/CSV NaN or blank values into None."""
    if value is None:
        return None
    if isinstance(value, float) and pd.isna(value):
        return None
    text = str(value).strip()
    if text.lower() in {"", "nan", "none", "null", "na", "n/a"}:
        return None
    return text


def _clean_actual_float(value: object) -> Optional[float]:
    """Convert pandas/CSV budget values into Optional[float]."""
    text = _clean_actual_str(value)
    if text is None:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _tokenize(text: str) -> set[str]:
    """Extract normalized alphanumeric tokens minus common filler words."""
    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    meaningful = tokens - _STOP_WORDS
    return meaningful if meaningful else tokens


def compare_exact_text(actual: Optional[str], expected: Optional[str]) -> bool:
    """Strict case-insensitive comparison treating null == null as a match."""
    if actual is None and expected is None:
        return True
    if actual is None or expected is None:
        return False
    return actual.strip().lower() == expected.strip().lower()


def compare_budget(actual: Optional[float], expected: Optional[float]) -> bool:
    """Numeric comparison treating null == null as a match."""
    if actual is None and expected is None:
        return True
    if actual is None or expected is None:
        return False
    return abs(actual - expected) <= 1e-6


def compare_project_type(actual: Optional[str], expected: Optional[str]) -> bool:
    """Compare project_type with null awareness and normalized token overlap."""
    if actual is None and expected is None:
        return True
    if actual is None or expected is None:
        return False
    a_norm = actual.strip().lower()
    e_norm = expected.strip().lower()
    if a_norm == e_norm or a_norm in e_norm or e_norm in a_norm:
        return True
    a_tokens = _tokenize(a_norm)
    e_tokens = _tokenize(e_norm)
    if not e_tokens:
        return False
    overlap = len(a_tokens & e_tokens) / len(e_tokens)
    return overlap >= 0.6


def compare_summary(actual: Optional[str], expected: Optional[str]) -> bool:
    """Compare summary for presence, null handling, and semantic token overlap."""
    if actual is None and expected is None:
        return True
    if actual is None or expected is None:
        return False
    if len(actual.strip()) < 12:
        return False
    a_tokens = _tokenize(actual)
    e_tokens = _tokenize(expected)
    if not e_tokens:
        return True
    overlap = len(a_tokens & e_tokens) / len(e_tokens)
    return overlap >= 0.25


def evaluate_predictions_df(
    predictions_df: pd.DataFrame,
    expected_map: dict[str, ExpectedRecord],
    approach: str,
) -> ApproachMetrics:
    """Evaluate a dataframe of predictions for a single approach against expected values."""
    subset = predictions_df[predictions_df["approach"] == approach]
    comparisons: list[FieldComparison] = []

    for _, row in subset.iterrows():
        inquiry_id = str(row["inquiry_id"]).strip()
        if inquiry_id not in expected_map:
            logger.warning("Skipping %s: not found in expected_results.csv", inquiry_id)
            continue

        exp = expected_map[inquiry_id]
        status = str(row.get("status", "failed")).strip()
        latency = float(row.get("latency_seconds", 0.0) or 0.0)
        error_message = _clean_actual_str(row.get("error_message"))

        act_service = _clean_actual_str(row.get("service"))
        act_project = _clean_actual_str(row.get("project_type"))
        act_budget = _clean_actual_float(row.get("budget"))
        act_currency = _clean_actual_str(row.get("currency"))
        act_deadline = _clean_actual_str(row.get("deadline"))
        act_summary = _clean_actual_str(row.get("summary"))
        act_review = str(row.get("needs_human_review", "True")).strip().lower() in {"true", "1"}

        if status != "success":
            matches = {field: False for field in EXTRACTED_FIELDS}
            mismatches = [f"request_failed ({error_message or 'unknown'})"]
        else:
            matches = {
                "service": compare_exact_text(act_service, exp.service),
                "project_type": compare_project_type(act_project, exp.project_type),
                "budget": compare_budget(act_budget, exp.budget),
                "currency": compare_exact_text(act_currency, exp.currency),
                "deadline": compare_exact_text(act_deadline, exp.deadline),
                "summary": compare_summary(act_summary, exp.summary),
            }
            actual_vals = {
                "service": act_service,
                "project_type": act_project,
                "budget": act_budget,
                "currency": act_currency,
                "deadline": act_deadline,
                "summary": act_summary,
            }
            expected_vals = {
                "service": exp.service,
                "project_type": exp.project_type,
                "budget": exp.budget,
                "currency": exp.currency,
                "deadline": exp.deadline,
                "summary": exp.summary,
            }
            mismatches = [
                f"{field}: expected={expected_vals[field]!r}, actual={actual_vals[field]!r}"
                for field, ok in matches.items()
                if not ok
            ]

        comparisons.append(
            FieldComparison(
                inquiry_id=inquiry_id,
                approach=approach,
                status=status,
                latency_seconds=latency,
                field_matches=matches,
                mismatches=mismatches,
                review_flag_match=(act_review == exp.expected_needs_human_review),
                error_message=error_message,
            )
        )

    total = len(comparisons)
    valid_outputs = sum(1 for c in comparisons if c.status == "success")
    failed_requests = total - valid_outputs
    valid_rate = (valid_outputs / total * 100.0) if total else 0.0
    avg_latency = (sum(c.latency_seconds for c in comparisons) / total) if total else 0.0
    review_acc = (
        sum(1 for c in comparisons if c.review_flag_match) / total * 100.0 if total else 0.0
    )

    field_accuracy = {
        field: (
            sum(1 for c in comparisons if c.field_matches[field]) / total * 100.0
            if total
            else 0.0
        )
        for field in EXTRACTED_FIELDS
    }

    return ApproachMetrics(
        approach=approach,
        total_records=total,
        valid_outputs=valid_outputs,
        failed_requests=failed_requests,
        valid_output_rate=valid_rate,
        avg_latency_seconds=avg_latency,
        field_accuracy=field_accuracy,
        review_flag_accuracy=review_acc,
        comparisons=comparisons,
    )


def render_markdown_report(
    title: str,
    split_label: str,
    model_name: str,
    metrics_list: list[ApproachMetrics],
) -> str:
    """Render a clean Markdown report summarizing metrics, methodology, and failures."""
    lines: list[str] = [
        f"# {title}",
        "",
        f"- **Dataset Split:** `{split_label}`",
        f"- **Gemini Model:** `{model_name}`",
        "",
        "## Summary Metrics",
        "",
        "| Metric | " + " | ".join(m.approach for m in metrics_list) + " |",
        "| --- | " + " | ".join("---:" for _ in metrics_list) + " |",
        "| Total Inquiries | " + " | ".join(str(m.total_records) for m in metrics_list) + " |",
        "| Valid Outputs | " + " | ".join(str(m.valid_outputs) for m in metrics_list) + " |",
        "| Failed Requests | " + " | ".join(str(m.failed_requests) for m in metrics_list) + " |",
        "| Valid-Output Rate | " + " | ".join(f"{m.valid_output_rate:.1f}%" for m in metrics_list) + " |",
        "| Average Latency (s) | " + " | ".join(f"{m.avg_latency_seconds:.2f}s" for m in metrics_list) + " |",
        "| Human-Review Flag Accuracy | " + " | ".join(f"{m.review_flag_accuracy:.1f}%" for m in metrics_list) + " |",
        "",
        "## Per-Field Accuracy",
        "",
        "| Field | " + " | ".join(m.approach for m in metrics_list) + " |",
        "| --- | " + " | ".join("---:" for _ in metrics_list) + " |",
    ]

    for field in EXTRACTED_FIELDS:
        row_vals = " | ".join(f"{m.field_accuracy[field]:.1f}%" for m in metrics_list)
        lines.append(f"| `{field}` | {row_vals} |")

    lines.extend(
        [
            "",
            "## Evaluation Methodology",
            "",
            "- **Null Handling:** Absent fields in `expected_results.csv` are represented as `null`/`None`. "
            "Predicting `null` when expected is `null` counts as correct; hallucinating a value when `null` is expected, "
            "or missing an expected value, counts as incorrect.",
            "- **`service`, `currency`, `deadline`:** Case-insensitive normalized exact match.",
            "- **`budget`:** Numeric equality within `1e-6` tolerance (after `null` check).",
            "- **`project_type`:** Case-insensitive exact/substring match or >= 60% meaningful token overlap.",
            "- **`summary`:** Non-empty summary (>= 12 chars) with >= 25% meaningful token overlap against the expected summary (or both `null`).",
            "- **Failed Requests:** Any inquiry whose API call failed, timed out, or failed JSON/Pydantic validation scores `0` across all fields for that record.",
            "",
            "## Mismatches & Failures Detail",
            "",
        ]
    )

    for m in metrics_list:
        lines.append(f"### `{m.approach}`")
        lines.append("")
        failures = [c for c in m.comparisons if c.mismatches]
        if not failures:
            lines.append("All records matched expected values with zero errors.")
        else:
            for item in failures:
                lines.append(
                    f"- **{item.inquiry_id}** (`status={item.status}`, latency `{item.latency_seconds:.2f}s`): "
                    + "; ".join(item.mismatches)
                )
        lines.append("")

    return "\n".join(lines)


def run_evaluation(split: str, results_csv: Optional[Path] = None) -> Path:
    """Evaluate saved predictions for a split and write the Markdown report."""
    config = load_config(require_api_key=False)
    expected_map = load_expected_results_csv(config.results_dir / "expected_results.csv")
    filtered_expected = {
        k: v for k, v in expected_map.items() if v.split == split
    }

    if results_csv is not None:
        df = pd.read_csv(results_csv, dtype=str, keep_default_na=False)
    else:
        prefix = "dev" if split == "development" else "eval"
        frames = []
        for approach in (APPROACH_SIMPLE, APPROACH_STRUCTURED):
            candidate = config.results_dir / f"{prefix}_{approach}.csv"
            if candidate.exists():
                frames.append(pd.read_csv(candidate, dtype=str, keep_default_na=False))
        if not frames:
            fallback = config.results_dir / "actual_results.csv"
            if not fallback.exists():
                raise FileNotFoundError(
                    f"No prediction CSV files found in {config.results_dir}. Run src.main first."
                )
            df = pd.read_csv(fallback, dtype=str, keep_default_na=False)
        else:
            df = pd.concat(frames, ignore_index=True)

    df = df[df["split"] == split]
    if df.empty:
        raise ValueError(f"No prediction rows found for split '{split}'.")

    metrics_list = [
        evaluate_predictions_df(df, filtered_expected, APPROACH_SIMPLE),
        evaluate_predictions_df(df, filtered_expected, APPROACH_STRUCTURED),
    ]

    if split == "development":
        title = "Prompt Comparison Report (Development Set)"
        report_path = config.results_dir / "comparison_report.md"
    else:
        title = "Final Evaluation Report (Reserved Evaluation Set)"
        report_path = config.results_dir / "evaluation_report.md"

    report_content = render_markdown_report(
        title=title,
        split_label=split,
        model_name=config.gemini_model,
        metrics_list=metrics_list,
    )
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report_content + "\n", encoding="utf-8")
    logger.info("Saved report to %s", report_path)
    return report_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for evaluator."""
    parser = argparse.ArgumentParser(
        description="Compare and evaluate extraction approaches against expected_results.csv."
    )
    parser.add_argument(
        "--split",
        choices=["development", "evaluation"],
        required=True,
        help="Which dataset split to evaluate.",
    )
    parser.add_argument(
        "--results-csv",
        type=Path,
        default=None,
        help="Optional explicit predictions CSV path.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for generating comparison or evaluation reports."""
    setup_logging()
    args = parse_args(argv)
    try:
        report_path = run_evaluation(split=args.split, results_csv=args.results_csv)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("Evaluation failed: %s", exc)
        return 1

    print(f"Report written to: {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
