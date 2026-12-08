"""Pydantic schemas for structured business inquiry extraction and output records."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMPTY_LIKE_VALUES = {
    "",
    "null",
    "none",
    "n/a",
    "na",
    "not specified",
    "not mentioned",
    "unknown",
    "tbd",
}


class BusinessInquiryExtraction(BaseModel):
    """Structured fields extracted from a single unstructured client inquiry."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    service: Optional[str] = Field(
        default=None,
        description=(
            "Primary software service requested (e.g., Web Development, Mobile App Development, "
            "AI/ML, Automation, Cloud/DevOps, UI/UX Design, Cybersecurity). Null if unclear."
        ),
    )
    project_type: Optional[str] = Field(
        default=None,
        description=(
            "Specific project or deliverable type (e.g., E-commerce Website, Cross-Platform "
            "Mobile App, RAG Chatbot, Workflow Automation). Null if unclear."
        ),
    )
    budget: Optional[float] = Field(
        default=None,
        ge=0,
        description=(
            "Numeric budget explicitly stated by the client. Must be >= 0. "
            "Do not guess or infer; use null if absent."
        ),
    )
    currency: Optional[str] = Field(
        default=None,
        description=(
            "Currency code explicitly stated with the budget (e.g., USD, EUR, GBP, PKR, CAD). "
            "Do not guess; use null if absent."
        ),
    )
    deadline: Optional[str] = Field(
        default=None,
        description=(
            "Explicit delivery timeline or target date mentioned by the client "
            "(e.g., '2026-08-01', '6 weeks', 'Q3 2026'). Do not infer; use null if absent."
        ),
    )
    summary: Optional[str] = Field(
        default=None,
        description=(
            "Concise 1-2 sentence summary of what the client is asking for, grounded strictly "
            "in the message. Use null if the message is empty or meaningless."
        ),
    )

    @field_validator("service", "project_type", "deadline", "summary", mode="before")
    @classmethod
    def _normalize_optional_text(cls, value: Any) -> Optional[str]:
        """Convert empty or null-like strings into Python None (JSON null)."""
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned.lower() in _EMPTY_LIKE_VALUES:
                return None
            return cleaned
        return str(value).strip() or None

    @field_validator("currency", mode="before")
    @classmethod
    def _normalize_currency(cls, value: Any) -> Optional[str]:
        """Normalize currency strings to uppercase and treat null-like strings as None."""
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned.lower() in _EMPTY_LIKE_VALUES:
                return None
            return cleaned.upper()
        return str(value).strip().upper() or None

    @field_validator("budget", mode="before")
    @classmethod
    def _validate_budget(cls, value: Any) -> Optional[float]:
        """Parse numeric budget values and reject booleans or negative numbers."""
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("budget must be a number, not a boolean.")
        if isinstance(value, (int, float)):
            numeric = float(value)
        elif isinstance(value, str):
            cleaned = value.strip()
            if cleaned.lower() in _EMPTY_LIKE_VALUES:
                return None
            try:
                numeric = float(cleaned.replace(",", ""))
            except ValueError as exc:
                raise ValueError(f"budget '{value}' is not a valid numeric value.") from exc
        else:
            raise ValueError(f"Unsupported budget type: {type(value).__name__}")

        if numeric < 0:
            raise ValueError("budget must be a non-negative number.")
        return numeric


class AnalyzedInquiryRecord(BaseModel):
    """Complete exported record combining extracted fields, review flags, and run metadata."""

    inquiry_id: str
    split: str = "custom"
    approach: str
    raw_message: str
    service: Optional[str] = None
    project_type: Optional[str] = None
    budget: Optional[float] = None
    currency: Optional[str] = None
    deadline: Optional[str] = None
    summary: Optional[str] = None
    needs_human_review: bool = True
    review_reasons: list[str] = Field(default_factory=list)
    status: Literal["success", "failed"] = "success"
    error_message: Optional[str] = None
    latency_seconds: float = Field(default=0.0, ge=0.0)
