"""Unit tests for JSON parsing, validation errors, and human-review flagging."""

from src.schema import BusinessInquiryExtraction
from src.validator import (
    assess_human_review,
    build_analyzed_record,
    parse_and_validate_response,
)


def test_parse_valid_json_with_code_fences() -> None:
    raw = """```json
    {
      "service": "AI/ML",
      "project_type": "Chatbot",
      "budget": 8000,
      "currency": "eur",
      "deadline": "4 weeks",
      "summary": "Build a support chatbot."
    }
    ```"""
    ext, err = parse_and_validate_response(raw)
    assert err is None
    assert ext is not None
    assert ext.service == "AI/ML"
    assert ext.currency == "EUR"
    assert ext.budget == 8000.0


def test_parse_malformed_json_returns_error() -> None:
    ext, err = parse_and_validate_response('{"service": "Web Development", ')
    assert ext is None
    assert err is not None
    assert "Malformed JSON" in err


def test_parse_non_object_json_returns_error() -> None:
    ext, err = parse_and_validate_response('["not", "an", "object"]')
    assert ext is None
    assert err is not None
    assert "Expected JSON object" in err


def test_parse_negative_budget_returns_schema_error() -> None:
    ext, err = parse_and_validate_response('{"budget": -10}')
    assert ext is None
    assert err is not None
    assert "Schema validation failed" in err


def test_assess_human_review_for_empty_message() -> None:
    needs_review, reasons = assess_human_review("", None, status="failed", error_message="Empty")
    assert needs_review is True
    assert "Empty inquiry message" in reasons


def test_assess_human_review_for_missing_and_mismatched_fields() -> None:
    ext = BusinessInquiryExtraction(
        service="Automation",
        project_type="CRM Sync",
        budget=3000,
        currency=None,
        deadline=None,
        summary="Sync CRM leads.",
    )
    needs_review, reasons = assess_human_review(
        "We need CRM sync automation around 3000.",
        ext,
        status="success",
    )
    assert needs_review is True
    assert "Budget provided without currency" in reasons
    assert "Missing deadline" in reasons
    assert "Ambiguous or tentative wording in client inquiry" in reasons


def test_complete_clear_record_does_not_need_human_review() -> None:
    ext = BusinessInquiryExtraction(
        service="Web Development",
        project_type="B2C E-commerce Website",
        budget=12000,
        currency="USD",
        deadline="2026-08-15",
        summary="Client wants a custom B2C e-commerce website.",
    )
    rec = build_analyzed_record(
        inquiry_id="INQ-001",
        split="development",
        approach="structured_prompt",
        raw_message="We need a custom B2C e-commerce website. Budget is 12000 USD by 2026-08-15.",
        extraction=ext,
        status="success",
        error_message=None,
        latency_seconds=0.5,
    )
    assert rec.status == "success"
    assert rec.needs_human_review is False
    assert rec.review_reasons == []
