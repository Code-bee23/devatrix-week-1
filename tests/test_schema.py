"""Unit tests for Pydantic schema validation and null/budget normalization."""

import pytest
from pydantic import ValidationError

from src.schema import BusinessInquiryExtraction


def test_valid_full_extraction() -> None:
    record = BusinessInquiryExtraction(
        service="Web Development",
        project_type="E-commerce Website",
        budget=12000,
        currency="usd",
        deadline="2026-08-15",
        summary="Client needs an e-commerce website.",
    )
    assert record.service == "Web Development"
    assert record.budget == 12000.0
    assert record.currency == "USD"


def test_optional_and_null_like_strings_become_none() -> None:
    record = BusinessInquiryExtraction(
        service="N/A",
        project_type="",
        budget="null",
        currency="unknown",
        deadline="None",
        summary="  ",
    )
    assert record.service is None
    assert record.project_type is None
    assert record.budget is None
    assert record.currency is None
    assert record.deadline is None
    assert record.summary is None


def test_zero_budget_is_allowed() -> None:
    record = BusinessInquiryExtraction(budget=0)
    assert record.budget == 0.0


def test_negative_budget_raises_validation_error() -> None:
    with pytest.raises(ValidationError):
        BusinessInquiryExtraction(budget=-500)


def test_boolean_budget_raises_validation_error() -> None:
    with pytest.raises(ValidationError):
        BusinessInquiryExtraction(budget=True)


def test_non_numeric_budget_raises_validation_error() -> None:
    with pytest.raises(ValidationError):
        BusinessInquiryExtraction(budget="around five thousand")
