"""Gemini API integration for analyzing unstructured client business inquiries."""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from google import genai
from google.genai import types
from google.genai.errors import APIError, ClientError, ServerError

from src.config import AppConfig, ConfigurationError
from src.data_loader import InquiryInput
from src.prompts import APPROACH_STRUCTURED, PromptSpec, get_prompt_spec
from src.schema import AnalyzedInquiryRecord, BusinessInquiryExtraction
from src.validator import build_analyzed_record, parse_and_validate_response

logger = logging.getLogger(__name__)


def create_gemini_client(config: AppConfig) -> genai.Client:
    """Create an official Google Gen AI SDK client with configured timeout."""
    if not config.gemini_api_key:
        raise ConfigurationError(
            "GEMINI_API_KEY is required to call the Gemini API. "
            "Set it in your .env file."
        )

    return genai.Client(
        api_key=config.gemini_api_key,
        http_options=types.HttpOptions(timeout=config.timeout_seconds * 1000),
    )


class BusinessInquiryAnalyzer:
    """Extracts and validates structured inquiry records using Gemini."""

    def __init__(
        self,
        config: AppConfig,
        client: Optional[Any] = None,
        max_retries: int = 2,
        retry_delay_seconds: float = 4.0,
    ) -> None:
        self.config = config
        self._client = client
        self.max_retries = max(0, max_retries)
        self.retry_delay_seconds = max(0.0, retry_delay_seconds)

    def _get_client(self) -> Any:
        """Lazily initialize the Gemini SDK client when first needed."""
        if self._client is None:
            self._client = create_gemini_client(self.config)
        return self._client

    def _build_generate_config(self, prompt_spec: PromptSpec) -> types.GenerateContentConfig:
        """Build GenerateContentConfig tailored to the chosen prompt strategy."""
        if prompt_spec.use_response_schema:
            return types.GenerateContentConfig(
                temperature=0.0,
                system_instruction=prompt_spec.system_instruction,
                response_mime_type="application/json",
                response_schema=BusinessInquiryExtraction,
            )
        return types.GenerateContentConfig(
            temperature=0.0,
        )

    def _invoke_model_with_retries(self, prompt_spec: PromptSpec) -> tuple[Optional[str], Optional[str], float]:
        """Call Gemini with bounded retries on rate limits (429) and transient 5xx errors.

        Returns:
            (raw_text, error_message, latency_seconds)
        """
        client = self._get_client()
        gen_config = self._build_generate_config(prompt_spec)
        start_time = time.perf_counter()

        for attempt in range(self.max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=self.config.gemini_model,
                    contents=prompt_spec.user_prompt,
                    config=gen_config,
                )
                elapsed = time.perf_counter() - start_time
                response_text = getattr(response, "text", None)
                if not response_text or not str(response_text).strip():
                    return None, "Gemini returned an empty text response.", elapsed
                return str(response_text), None, elapsed

            except ClientError as exc:
                status_code = getattr(exc, "code", None)
                is_rate_limit = status_code == 429 or "429" in str(exc) or "quota" in str(exc).lower()
                if is_rate_limit and attempt < self.max_retries:
                    wait_seconds = self.retry_delay_seconds * (attempt + 1)
                    logger.warning(
                        "Rate limit hit (attempt %d/%d). Retrying in %.1fs...",
                        attempt + 1,
                        self.max_retries + 1,
                        wait_seconds,
                    )
                    time.sleep(wait_seconds)
                    continue
                elapsed = time.perf_counter() - start_time
                label = "Rate limit exceeded" if is_rate_limit else "Gemini client error"
                return None, f"{label}: {exc}", elapsed

            except ServerError as exc:
                if attempt < self.max_retries:
                    wait_seconds = self.retry_delay_seconds * (attempt + 1)
                    logger.warning(
                        "Gemini server error (attempt %d/%d). Retrying in %.1fs...",
                        attempt + 1,
                        self.max_retries + 1,
                        wait_seconds,
                    )
                    time.sleep(wait_seconds)
                    continue
                elapsed = time.perf_counter() - start_time
                return None, f"Gemini server error: {exc}", elapsed

            except APIError as exc:
                elapsed = time.perf_counter() - start_time
                return None, f"Gemini API error: {exc}", elapsed

            except (TimeoutError, OSError) as exc:
                elapsed = time.perf_counter() - start_time
                return None, f"Request timeout or network error: {exc}", elapsed

            except Exception as exc:  # noqa: BLE001 - prevent a single record from crashing batch
                elapsed = time.perf_counter() - start_time
                return None, f"Unexpected error during model call: {exc}", elapsed

        elapsed = time.perf_counter() - start_time
        return None, "Exhausted maximum retries without a response.", elapsed

    def analyze_inquiry(
        self,
        inquiry: InquiryInput,
        approach: str = APPROACH_STRUCTURED,
    ) -> AnalyzedInquiryRecord:
        """Analyze a single inquiry and return a validated AnalyzedInquiryRecord."""
        raw_message = inquiry.raw_message or ""
        if not raw_message.strip():
            logger.warning("[%s] Skipping API call: empty inquiry message.", inquiry.inquiry_id)
            return build_analyzed_record(
                inquiry_id=inquiry.inquiry_id,
                split=inquiry.split,
                approach=approach,
                raw_message=raw_message,
                extraction=None,
                status="failed",
                error_message="Empty inquiry message.",
                latency_seconds=0.0,
            )

        prompt_spec = get_prompt_spec(approach=approach, raw_message=raw_message)
        raw_text, api_error, latency_seconds = self._invoke_model_with_retries(prompt_spec)

        if api_error is not None or raw_text is None:
            logger.error("[%s | %s] API failure: %s", inquiry.inquiry_id, approach, api_error)
            return build_analyzed_record(
                inquiry_id=inquiry.inquiry_id,
                split=inquiry.split,
                approach=approach,
                raw_message=raw_message,
                extraction=None,
                status="failed",
                error_message=api_error,
                latency_seconds=latency_seconds,
            )

        extraction, validation_error = parse_and_validate_response(raw_text)
        if validation_error is not None or extraction is None:
            logger.warning(
                "[%s | %s] Validation failure: %s",
                inquiry.inquiry_id,
                approach,
                validation_error,
            )
            return build_analyzed_record(
                inquiry_id=inquiry.inquiry_id,
                split=inquiry.split,
                approach=approach,
                raw_message=raw_message,
                extraction=None,
                status="failed",
                error_message=validation_error,
                latency_seconds=latency_seconds,
            )

        return build_analyzed_record(
            inquiry_id=inquiry.inquiry_id,
            split=inquiry.split,
            approach=approach,
            raw_message=raw_message,
            extraction=extraction,
            status="success",
            error_message=None,
            latency_seconds=latency_seconds,
        )

    def analyze_batch(
        self,
        inquiries: list[InquiryInput],
        approach: str = APPROACH_STRUCTURED,
        request_delay_seconds: float = 0.0,
    ) -> list[AnalyzedInquiryRecord]:
        """Process a batch of inquiries sequentially without crashing on individual failures."""
        results: list[AnalyzedInquiryRecord] = []
        total = len(inquiries)

        for idx, inquiry in enumerate(inquiries, start=1):
            record = self.analyze_inquiry(inquiry, approach=approach)
            results.append(record)
            logger.info(
                "(%d/%d) %s | %s | status=%s | review=%s | latency=%.2fs",
                idx,
                total,
                record.inquiry_id,
                approach,
                record.status,
                record.needs_human_review,
                record.latency_seconds,
            )
            if request_delay_seconds > 0 and idx < total:
                time.sleep(request_delay_seconds)

        return results
