"""Configuration management and logging setup for Business Inquiry Analyzer."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TIMEOUT_SECONDS = 30
_PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "replace_me"}


class ConfigurationError(RuntimeError):
    """Raised when required configuration or environment variables are invalid."""


@dataclass(frozen=True)
class AppConfig:
    """Application settings loaded from environment variables and project paths."""

    gemini_api_key: Optional[str]
    gemini_model: str
    timeout_seconds: int
    project_root: Path
    data_dir: Path
    results_dir: Path


def get_project_root() -> Path:
    """Return the repository root directory using pathlib."""
    return Path(__file__).resolve().parent.parent


def load_config(require_api_key: bool = False, env_path: Optional[Path] = None) -> AppConfig:
    """Load environment variables from .env and return an AppConfig instance.

    Args:
        require_api_key: When True, raises ConfigurationError if GEMINI_API_KEY is missing
            or still set to a placeholder value.
        env_path: Optional explicit path to a .env file. Defaults to <project_root>/.env.

    Returns:
        Populated AppConfig object.
    """
    project_root = get_project_root()
    resolved_env_path = env_path or (project_root / ".env")
    if resolved_env_path.exists():
        load_dotenv(dotenv_path=resolved_env_path, override=False)

    raw_api_key = os.getenv("GEMINI_API_KEY")
    api_key = raw_api_key.strip() if raw_api_key else None

    if require_api_key and (not api_key or api_key.lower() in _PLACEHOLDER_KEYS):
        raise ConfigurationError(
            "GEMINI_API_KEY is missing or invalid. Copy .env.example to .env and set "
            "a valid Gemini API key from Google AI Studio."
        )

    raw_model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    gemini_model = raw_model.strip() if raw_model and raw_model.strip() else DEFAULT_GEMINI_MODEL

    raw_timeout = os.getenv("GEMINI_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)).strip()
    try:
        timeout_seconds = int(raw_timeout)
        if timeout_seconds <= 0:
            raise ValueError("Timeout must be positive.")
    except ValueError as exc:
        raise ConfigurationError(
            f"Invalid GEMINI_TIMEOUT_SECONDS value '{raw_timeout}'. Expected a positive integer."
        ) from exc

    return AppConfig(
        gemini_api_key=api_key,
        gemini_model=gemini_model,
        timeout_seconds=timeout_seconds,
        project_root=project_root,
        data_dir=project_root / "data",
        results_dir=project_root / "results",
    )


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root logging with a clean, readable format."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger("inquiry_analyzer")
