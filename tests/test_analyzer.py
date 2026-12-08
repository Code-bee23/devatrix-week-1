"""Mocked tests for BusinessInquiryAnalyzer failure handling and batch resilience."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai.errors import APIError, ClientError

from src.analyzer import BusinessInquiryAnalyzer
from src.config import AppConfig, ConfigurationError, load_config
from src.data_loader import InquiryInput
from src.prompts import APPROACH_SIMPLE, APPROACH_STRUCTURED


def _make_config(tmp_path) -> AppConfig:
    return AppConfig(
        gemini_api_key="fake-test-key",
        gemini_model="gemini-3.5-flash-lite",
        timeout_seconds=10,
        project_root=tmp_path,
        data_dir=tmp_path / "data",
        results_dir=tmp_path / "results",
    )


def _make_inquiry(inquiry_id: str, raw_message: str) -> InquiryInput:
    return InquiryInput(
        inquiry_id=inquiry_id,
        split="development",
        client_name="Test Client",
        channel="email",
        raw_message=raw_message,
    )


def test_missing_api_key_raises_configuration_error(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("GEMINI_MODEL=gemini-3.5-flash-lite\n", encoding="utf-8")

    with pytest.raises(ConfigurationError):
        load_config(require_api_key=True, env_path=empty_env)


def test_empty_message_skips_api_and_flags_review(tmp_path) -> None:
    mock_client = MagicMock()
    analyzer = BusinessInquiryAnalyzer(config=_make_config(tmp_path), client=mock_client)

    record = analyzer.analyze_inquiry(_make_inquiry("INQ-EMPTY", "   "), approach=APPROACH_STRUCTURED)

    mock_client.models.generate_content.assert_not_called()
    assert record.status == "failed"
    assert record.needs_human_review is True
    assert "Empty inquiry message" in record.review_reasons
    assert record.latency_seconds == 0.0


def test_successful_extraction_simple_and_structured(tmp_path) -> None:
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text='{"service": "Web Development", "project_type": "Portal", "budget": 5000, "currency": "USD", "deadline": "2026-09-01", "summary": "Client wants a portal."}'
    )
    analyzer = BusinessInquiryAnalyzer(config=_make_config(tmp_path), client=mock_client)
    inquiry = _make_inquiry("INQ-100", "Need a web portal for 5000 USD by 2026-09-01.")

    rec_simple = analyzer.analyze_inquiry(inquiry, approach=APPROACH_SIMPLE)
    rec_structured = analyzer.analyze_inquiry(inquiry, approach=APPROACH_STRUCTURED)

    assert rec_simple.status == "success"
    assert rec_structured.status == "success"
    assert rec_structured.budget == 5000.0
    assert rec_structured.needs_human_review is False


def test_malformed_json_response_handled_gracefully(tmp_path) -> None:
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text="Sure! Here is JSON: {broken")
    analyzer = BusinessInquiryAnalyzer(config=_make_config(tmp_path), client=mock_client)

    record = analyzer.analyze_inquiry(_make_inquiry("INQ-BADJSON", "Need a mobile app."))

    assert record.status == "failed"
    assert record.error_message is not None
    assert "Malformed JSON" in record.error_message
    assert record.needs_human_review is True


def test_rate_limit_retries_then_succeeds(tmp_path) -> None:
    mock_client = MagicMock()
    rate_limit_err = ClientError(429, {"error": {"message": "Quota exceeded"}})
    ok_resp = SimpleNamespace(
        text='{"service": "AI/ML", "project_type": "Chatbot", "budget": null, "currency": null, "deadline": null, "summary": "Client wants a chatbot."}'
    )
    mock_client.models.generate_content.side_effect = [rate_limit_err, ok_resp]

    analyzer = BusinessInquiryAnalyzer(
        config=_make_config(tmp_path),
        client=mock_client,
        max_retries=1,
        retry_delay_seconds=0.0,
    )
    record = analyzer.analyze_inquiry(_make_inquiry("INQ-429", "We need an AI chatbot."))

    assert record.status == "success"
    assert record.service == "AI/ML"
    assert record.budget is None
    assert mock_client.models.generate_content.call_count == 2


def test_batch_continues_after_timeout_and_api_errors(tmp_path) -> None:
    mock_client = MagicMock()
    ok_resp = SimpleNamespace(
        text='{"service": "Automation", "project_type": "Workflow", "budget": 2000, "currency": "USD", "deadline": "2 weeks", "summary": "Workflow automation."}'
    )
    api_err = APIError(500, {"error": {"message": "Internal error"}})
    mock_client.models.generate_content.side_effect = [
        ok_resp,
        TimeoutError("Request timed out"),
        api_err,
    ]

    analyzer = BusinessInquiryAnalyzer(
        config=_make_config(tmp_path),
        client=mock_client,
        max_retries=0,
        retry_delay_seconds=0.0,
    )
    inquiries = [
        _make_inquiry("INQ-1", "Need workflow automation for 2000 USD in 2 weeks."),
        _make_inquiry("INQ-2", "Need a web app."),
        _make_inquiry("INQ-3", "Need DevOps help."),
    ]

    records = analyzer.analyze_batch(inquiries, approach=APPROACH_STRUCTURED)

    assert len(records) == 3
    assert [r.status for r in records] == ["success", "failed", "failed"]
    assert "timeout" in (records[1].error_message or "").lower()
    assert "API error" in (records[2].error_message or "")
