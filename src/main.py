"""Command-line entry point for running the Business Inquiry Analyzer pipeline."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from src.analyzer import BusinessInquiryAnalyzer
from src.config import ConfigurationError, load_config, setup_logging
from src.data_loader import load_inquiries_csv
from src.exporter import export_results
from src.prompts import APPROACH_SIMPLE, APPROACH_STRUCTURED

logger = logging.getLogger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Analyze unstructured client business inquiries using Gemini and Pydantic."
    )
    parser.add_argument(
        "--split",
        choices=["development", "evaluation", "all"],
        default="development",
        help="Dataset split to analyze (default: development).",
    )
    parser.add_argument(
        "--approach",
        choices=[APPROACH_SIMPLE, APPROACH_STRUCTURED, "both"],
        default="both",
        help="Prompting strategy to execute (default: both).",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Optional custom input CSV path (overrides --split file selection).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay in seconds between API requests to stay within free-tier RPM (default: 1.0).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the extraction pipeline and export CSV/JSON results."""
    setup_logging()
    args = parse_args(argv)

    try:
        config = load_config(require_api_key=True)
    except ConfigurationError as exc:
        logger.error("Configuration error: %s", exc)
        return 1

    if args.input is not None:
        input_path = args.input
    elif args.split == "development":
        input_path = config.data_dir / "development.csv"
    elif args.split == "evaluation":
        input_path = config.data_dir / "evaluation.csv"
    else:
        input_path = config.data_dir / "inquiries.csv"

    try:
        inquiries = load_inquiries_csv(input_path)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("Failed to load input CSV: %s", exc)
        return 1

    approaches = (
        [APPROACH_SIMPLE, APPROACH_STRUCTURED]
        if args.approach == "both"
        else [args.approach]
    )

    analyzer = BusinessInquiryAnalyzer(config=config)
    all_records = []

    logger.info(
        "Starting analysis | model=%s | input=%s (%d inquiries) | approaches=%s",
        config.gemini_model,
        input_path.name,
        len(inquiries),
        ", ".join(approaches),
    )

    for approach in approaches:
        records = analyzer.analyze_batch(
            inquiries=inquiries,
            approach=approach,
            request_delay_seconds=args.delay,
        )
        all_records.extend(records)

        if args.split == "development" and args.input is None:
            stem = f"dev_{approach}"
        elif args.split == "evaluation" and args.input is None:
            stem = f"eval_{approach}"
        else:
            stem = f"custom_{approach}"

        csv_out = config.results_dir / f"{stem}.csv"
        json_out = config.results_dir / f"{stem}.json"
        export_results(records, csv_out, json_out)
        logger.info("Saved %s results to %s and %s", approach, csv_out.name, json_out.name)

    combined_csv = config.results_dir / "actual_results.csv"
    combined_json = config.results_dir / "actual_results.json"
    export_results(all_records, combined_csv, combined_json)
    logger.info("Saved combined results to %s and %s", combined_csv.name, combined_json.name)

    succeeded = sum(1 for r in all_records if r.status == "success")
    failed = len(all_records) - succeeded
    avg_latency = (
        sum(r.latency_seconds for r in all_records) / len(all_records)
        if all_records
        else 0.0
    )
    logger.info(
        "Completed %d total runs: %d succeeded, %d failed, avg latency %.2fs.",
        len(all_records),
        succeeded,
        failed,
        avg_latency,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
