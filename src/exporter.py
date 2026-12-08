"""Export utilities for saving validated inquiry records to CSV and JSON."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.schema import AnalyzedInquiryRecord

CSV_COLUMN_ORDER = [
    "inquiry_id",
    "split",
    "approach",
    "service",
    "project_type",
    "budget",
    "currency",
    "deadline",
    "summary",
    "needs_human_review",
    "review_reasons",
    "status",
    "error_message",
    "latency_seconds",
    "raw_message",
]


def export_results_to_csv(records: list[AnalyzedInquiryRecord], output_path: Path) -> Path:
    """Export analyzed records to a CSV file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for record in records:
        data = record.model_dump()
        data["review_reasons"] = "; ".join(record.review_reasons)
        rows.append({col: data.get(col) for col in CSV_COLUMN_ORDER})

    df = pd.DataFrame(rows, columns=CSV_COLUMN_ORDER)
    df.to_csv(output_path, index=False, encoding="utf-8")
    return output_path


def export_results_to_json(records: list[AnalyzedInquiryRecord], output_path: Path) -> Path:
    """Export analyzed records to a UTF-8 JSON file with explicit null values."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [record.model_dump(mode="json") for record in records]
    output_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_path


def export_results(
    records: list[AnalyzedInquiryRecord],
    csv_path: Path,
    json_path: Path,
) -> tuple[Path, Path]:
    """Export analyzed records to both CSV and JSON files."""
    saved_csv = export_results_to_csv(records, csv_path)
    saved_json = export_results_to_json(records, json_path)
    return saved_csv, saved_json
