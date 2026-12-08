"""CSV loading utilities for business inquiries and expected ground-truth records."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

REQUIRED_INQUIRY_COLUMNS = {"inquiry_id", "split", "raw_message"}
REQUIRED_EXPECTED_COLUMNS = {
    "inquiry_id",
    "split",
    "service",
    "project_type",
    "budget",
    "currency",
    "deadline",
    "summary",
    "expected_needs_human_review",
}


@dataclass(frozen=True)
class InquiryInput:
    """Single unstructured client inquiry loaded from CSV."""

    inquiry_id: str
    split: str
    client_name: str
    channel: str
    raw_message: str


@dataclass(frozen=True)
class ExpectedRecord:
    """Manually authored ground-truth values for evaluating an inquiry."""

    inquiry_id: str
    split: str
    service: Optional[str]
    project_type: Optional[str]
    budget: Optional[float]
    currency: Optional[str]
    deadline: Optional[str]
    summary: Optional[str]
    expected_needs_human_review: bool


def _clean_optional_str(value: str) -> Optional[str]:
    """Convert empty or null-like CSV cell strings to None."""
    cleaned = (value or "").strip()
    if cleaned.lower() in {"", "null", "none", "nan", "na", "n/a"}:
        return None
    return cleaned


def _parse_optional_float(value: str) -> Optional[float]:
    """Convert a CSV numeric string to float or None."""
    cleaned = _clean_optional_str(value)
    if cleaned is None:
        return None
    return float(cleaned)


def _parse_bool(value: str) -> bool:
    """Parse boolean strings from CSV ('True', 'false', '1', etc.)."""
    return (value or "").strip().lower() in {"true", "1", "yes"}


def load_inquiries_csv(csv_path: Path) -> list[InquiryInput]:
    """Load inquiry records from a CSV file while preserving empty messages."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Inquiries CSV not found: {csv_path}")

    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    missing = REQUIRED_INQUIRY_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Inquiries CSV {csv_path} is missing columns: {sorted(missing)}")

    records: list[InquiryInput] = []
    for _, row in df.iterrows():
        records.append(
            InquiryInput(
                inquiry_id=str(row["inquiry_id"]).strip(),
                split=str(row["split"]).strip() or "custom",
                client_name=str(row.get("client_name", "")).strip(),
                channel=str(row.get("channel", "")).strip(),
                raw_message=str(row["raw_message"]),
            )
        )
    return records


def load_expected_results_csv(csv_path: Path) -> dict[str, ExpectedRecord]:
    """Load ground-truth expected results keyed by inquiry_id."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Expected results CSV not found: {csv_path}")

    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    missing = REQUIRED_EXPECTED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Expected results CSV {csv_path} is missing columns: {sorted(missing)}")

    expected_map: dict[str, ExpectedRecord] = {}
    for _, row in df.iterrows():
        inquiry_id = str(row["inquiry_id"]).strip()
        expected_map[inquiry_id] = ExpectedRecord(
            inquiry_id=inquiry_id,
            split=str(row["split"]).strip(),
            service=_clean_optional_str(str(row["service"])),
            project_type=_clean_optional_str(str(row["project_type"])),
            budget=_parse_optional_float(str(row["budget"])),
            currency=_clean_optional_str(str(row["currency"])),
            deadline=_clean_optional_str(str(row["deadline"])),
            summary=_clean_optional_str(str(row["summary"])),
            expected_needs_human_review=_parse_bool(str(row["expected_needs_human_review"])),
        )
    return expected_map
