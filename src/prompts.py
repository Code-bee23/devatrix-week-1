"""Prompt strategies for extracting structured fields from business inquiries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

APPROACH_SIMPLE = "simple_prompt"
APPROACH_STRUCTURED = "structured_prompt"
VALID_APPROACHES = (APPROACH_SIMPLE, APPROACH_STRUCTURED)

STRUCTURED_SYSTEM_INSTRUCTION = """You are an AI intake assistant for a software development company.
Your job is to extract structured lead information from unstructured client business inquiries.

Strict extraction rules:
1. Ground every field strictly in the client's message. NEVER invent, estimate, or infer missing information.
2. Represent any missing, unstated, or uncertain field as JSON null.
3. For `service`, choose the clearest matching category when explicitly indicated:
   - Web Development
   - Mobile App Development
   - AI/ML
   - Automation
   - Cloud/DevOps
   - UI/UX Design
   - Cybersecurity
   Use null if the client does not specify what kind of solution they need.
4. For `project_type`, extract a concise name for the specific deliverable requested (e.g., "B2C E-commerce Website", "RAG Customer Support Chatbot"). Use null if unclear.
5. For `budget`, extract only an explicit non-negative number stated by the client. If the budget is described vaguely (e.g., "flexible", "undecided") or omitted, use null.
6. For `currency`, extract the 3-letter currency code (e.g., USD, EUR, GBP, PKR, CAD, AUD, AED) only if explicitly stated. Do not guess a currency from context.
7. For `deadline`, extract the explicit target date or timeframe (e.g., "2026-08-15", "4 weeks", "Q3 2026"). Do not infer a deadline if none is stated.
8. For `summary`, write 1-2 factual sentences summarizing the inquiry without adding assumptions.
"""


@dataclass(frozen=True)
class PromptSpec:
    """Container describing a prompt strategy and whether JSON schema enforcement is used."""

    approach: str
    system_instruction: Optional[str]
    user_prompt: str
    use_response_schema: bool


def build_simple_prompt(raw_message: str) -> str:
    """Build a simple natural-language extraction prompt without formal schema enforcement."""
    return (
        "Read the following client business inquiry and extract these fields into JSON:\n"
        "- service\n"
        "- project_type\n"
        "- budget (number or null)\n"
        "- currency (3-letter code or null)\n"
        "- deadline (string or null)\n"
        "- summary (short summary)\n\n"
        "Do not guess missing details. Use null if a field is not mentioned. "
        "Respond with JSON only.\n\n"
        f"Client inquiry:\n{raw_message}"
    )


def build_structured_prompt(raw_message: str) -> str:
    """Build a schema-guided extraction prompt for structured JSON output."""
    return (
        "Analyze the client inquiry below and populate the structured JSON schema.\n"
        "Remember: never invent budgets, currencies, deadlines, or services that are not "
        "explicitly stated in the message—return null instead.\n\n"
        f"Client inquiry:\n\"\"\"\n{raw_message}\n\"\"\""
    )


def get_prompt_spec(approach: str, raw_message: str) -> PromptSpec:
    """Return the PromptSpec for the requested extraction approach."""
    if approach == APPROACH_SIMPLE:
        return PromptSpec(
            approach=APPROACH_SIMPLE,
            system_instruction=None,
            user_prompt=build_simple_prompt(raw_message),
            use_response_schema=False,
        )
    if approach == APPROACH_STRUCTURED:
        return PromptSpec(
            approach=APPROACH_STRUCTURED,
            system_instruction=STRUCTURED_SYSTEM_INSTRUCTION,
            user_prompt=build_structured_prompt(raw_message),
            use_response_schema=True,
        )
    raise ValueError(f"Unknown approach '{approach}'. Expected one of {VALID_APPROACHES}.")
