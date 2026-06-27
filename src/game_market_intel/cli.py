"""Minimal command-line delivery layer over the shared analysis service."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from game_market_intel.models import AnalysisResult
from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_custom_analysis,
    run_sample_analysis,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m game_market_intel.cli",
        description="Run the bounded game-market analysis pipeline.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    sample_parser = subparsers.add_parser(
        "sample",
        help="Analyze the bundled Hades sample through the shared service.",
    )
    _add_output_args(sample_parser)

    custom_parser = subparsers.add_parser(
        "custom",
        help="Analyze a bounded custom title, competitor CSV, and feedback TXT.",
    )
    custom_parser.add_argument(
        "--title",
        required=True,
        help="Project or game title for the custom analysis.",
    )
    custom_parser.add_argument(
        "--target-market",
        help="Optional user-supplied target market context.",
    )
    custom_parser.add_argument(
        "--platforms",
        help=(
            "Optional semicolon-separated platform context, for example: "
            "PC; Nintendo Switch."
        ),
    )
    custom_parser.add_argument(
        "--genre",
        help="Optional user-supplied genre context.",
    )
    custom_parser.add_argument(
        "--audience",
        help="Optional user-supplied audience context.",
    )
    custom_parser.add_argument(
        "--business-question",
        help=(
            "Optional user-supplied business question to display as project context."
        ),
    )
    custom_parser.add_argument(
        "--competitors",
        required=True,
        type=Path,
        help="Path to a UTF-8 competitor CSV using the documented columns.",
    )
    custom_parser.add_argument(
        "--feedback",
        required=True,
        type=Path,
        help="Path to a UTF-8 player-feedback TXT file.",
    )
    _add_output_args(custom_parser)

    return parser


def _add_output_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--markdown-out",
        required=True,
        type=Path,
        help="Path where the rendered Markdown report should be written.",
    )
    parser.add_argument(
        "--json-out",
        required=True,
        type=Path,
        help="Path where the schema-versioned JSON export should be written.",
    )


def _read_required_bytes(path: Path, label: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise RuntimeError(f"Could not read {label} at {path}: {exc}") from exc


def _write_output(path: Path, contents: str, label: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
    except OSError as exc:
        raise RuntimeError(f"Could not write {label} to {path}: {exc}") from exc


def _write_result(result: AnalysisResult, markdown_out: Path, json_out: Path) -> None:
    _write_output(markdown_out, result.markdown, "Markdown report")
    _write_output(json_out, result.json_export, "JSON export")


def _run_sample(args: argparse.Namespace) -> None:
    result = run_sample_analysis()
    _write_result(result, args.markdown_out, args.json_out)


def _run_custom(args: argparse.Namespace) -> None:
    competitor_csv = _read_required_bytes(args.competitors, "competitor CSV")
    feedback_txt = _read_required_bytes(args.feedback, "player-feedback TXT")
    result = run_custom_analysis(
        project_title=args.title,
        competitor_csv=competitor_csv,
        competitor_filename=str(args.competitors),
        feedback_txt=feedback_txt,
        feedback_filename=str(args.feedback),
        target_market=args.target_market,
        platforms=args.platforms,
        genre=args.genre,
        audience=args.audience,
        business_question=args.business_question,
    )
    _write_result(result, args.markdown_out, args.json_out)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "sample":
            _run_sample(args)
        elif args.command == "custom":
            _run_custom(args)
        else:
            parser.error(f"Unsupported command: {args.command}")
    except (AnalysisPipelineError, RuntimeError, ValueError, ValidationError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
