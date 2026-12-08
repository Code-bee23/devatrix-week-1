"""Validation, JSON parsing, and human-review flagging rules."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from pydantic import ValidationError

from src.schema import AnalyzedInquiryRecord, BusinessInquiryExtraction

_CODE_FENCE_PATTERN = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_AMBIGUITY_PATTERNS = [
    re.compile(r"\bnot\s+sure\b", re.IGNORECASE),
    re.compile(r"\bno\s+idea\b", re.IGNORECASE),
    re.compile(r"\bmaybe\b", re.IGNORECASE),
    re.compile(r"\bpossibly\b", re.IGNORECASE),
    re.compile(r"\bflexible\b", re.IGNORECASE),
    re.compile(r"\btbd\b", re.IGNORECASE),
    re.compile(r"\bdepends\b", re.IGNORECASE),
    re.compile(r"\bsomething\s+like\b", re.IGNORECASE),
    re.compile(r"\basap\b", re.IGNORECASE),
    re.compile(r"\burgent(?:ly)?\b", re.IGNORECASE),
    re.compile(r"\bsoon\b", re.IGNORECASE),
    re.compile(r"\bapprox(?:imately)?\b", re.IGNORECASE),
    re.compile(r"\baround\b", re.IGNORECASE),
    re.compile(r"\broughly\b", re.IGNORECASE),
]


def strip_markdown_fences(text: str) -> str:
    """Remove leading/trailing markdown code fences around JSON output."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = _CODE_FENCE_PATTERN.sub("", cleaned).strip()
    return cleaned


def parse_and_validate_response(
    raw_response: str | dict[str, Any],
) -> tuple[Optional[BusinessInquiryExtraction], Optional[str]]:
    """Parse raw model text or dict and validate against BusinessInquiryExtraction.

    Returns:
        (validated_model, None) when valid; otherwise (None, error_description).
    """
    if isinstance(raw_response, dict):
        payload: Any = raw_response
    elif isinstance(raw_response, str):
        cleaned = strip_markdown_fences(raw_response)
        if not cleaned:
            return None, "Model returned an empty response."
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            return None, f"Malformed JSON response: {exc.msg} (line {exc.lineno}, col {exc.colno})"
    else:
        return None, f"Unsupported response type: {type(raw_response).__name__}"

    if not isinstance(payload, dict):
        return None, "Expected JSON object at root of model response."

    try:
        validated = BusinessInquiryExtraction.model_validate(payload)
    except ValidationError as exc:
        return None, f"Schema validation failed: {exc}"

    return validated, None


def assess_human_review(
    raw_message: str,
    extraction: Optional[BusinessInquiryExtraction],
    status: str = "success",
    error_message: Optional[str] = None,
) -> tuple[bool, list[str]]:
    """Determine whether an inquiry needs human review and list specific reasons."""
    reasons: list[str] = []
    stripped_message = (raw_message or "").strip()

    if not stripped_message:
        reasons.append("Empty inquiry message")
        return True, reasons

    if len(stripped_message) < 20:
        reasons.append("Inquiry message is very short or lacks detail")

    if status != "success" or extraction is None:
        reasons.append(f"Extraction failed: {error_message or 'Unknown error'}")
        return True, reasons

    if extraction.service is None:
        reasons.append("Missing service category")
    if extraction.project_type is None:
        reasons.append("Missing project type")
    if extraction.budget is None:
        reasons.append("Missing budget")
    if extraction.budget is not None and extraction.currency is None:
        reasons.append("Budget provided without currency")
    if extraction.budget is None and extraction.currency is not None:
        reasons.append("Currency mentioned without numeric budget")
    if extraction.deadline is None:
        reasons.append("Missing deadline")
    if extraction.summary is None:
        reasons.append("Missing summary")

    if any(pattern.search(stripped_message) for pattern in _AMBIGUITY_PATTERNS):
        reasons.append("Ambiguous or tentative wording in client inquiry")

    return len(reasons) > 0, reasons


def build_analyzed_record(
    inquiry_id: str,
    split: str,
    approach: str,
    raw_message: str,
    extraction: Optional[BusinessInquiryExtraction],
    status: str,
    error_message: Optional[str],
    latency_seconds: float,
) -> AnalyzedInquiryRecord:
    """Build a complete AnalyzedInquiryRecord with human-review metadata."""
    needs_review, review_reasons = assess_human_review(
        raw_message=raw_message,
        extraction=extraction,
        status=status,
        error_message=error_message,
    )

    return AnalyzedInquiryRecord(
        inquiry_id=inquiry_id,
        split=split,
        approach=approach,
        raw_message=raw_message,
        service=extraction.service if extraction else None,
        project_type=extraction.project_type if extraction else None,
        budget=extraction.budget if extraction else None,
        currency=extraction.currency if extraction else None,
        deadline=extraction.deadline if extraction else None,
        summary=extraction.summary if extraction else None,
        needs_human_review=needs_review,
        review_reasons=review_reasons,
        status="success" if status == "success" and extraction is not None else "failed",
        error_message=error_message,
        latency_seconds=round(max(0.0, latency_seconds), 4),
    )
