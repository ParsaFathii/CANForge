# CANForge — Automotive CAN Bus Simulator, Analyzer & Diagnostics Laboratory
# Copyright © 2026 Parsa Fathi
# SPDX-License-Identifier: Apache-2.0

"""Command line interface (argparse, stdlib only).

Commands:

- ``analyze`` — full session report (default: Markdown to stdout)
- ``ids``     — per-CAN-ID table (CSV)

Exit codes: ``0`` success, ``1`` file-format error (missing file, bad log
format, invalid DBC/preset), ``2`` usage error (argparse).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .decode import SignalDatabase, SignalDatabaseError
from .loader import FileFormatError, LogSession, load_preset, load_session
from .report import RENDER_FORMATS, Analysis, analyze, per_id_csv, render
from .stats import compute_stats

INPUT_FORMAT_HINT = "session log file (.jsonl, .json, .csv, .txt)"


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser (exposed for tests and reuse)."""
    parser = argparse.ArgumentParser(
        prog="canforge-analytics",
        description="Analyze CANForge CAN bus session logs (educational simulator data).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze_parser = subparsers.add_parser("analyze", help="Analyze a session log")
    analyze_parser.add_argument("--input", required=True, help=INPUT_FORMAT_HINT)
    analyze_parser.add_argument(
        "--dbc", help="DBC-like signal database JSON (enables signal decoding)"
    )
    analyze_parser.add_argument(
        "--preset",
        help="ECU preset JSON (expected periods for the periodic-gap heuristic)",
    )
    analyze_parser.add_argument(
        "--format",
        choices=RENDER_FORMATS,
        default="markdown",
        help="report format (default: markdown)",
    )
    analyze_parser.add_argument(
        "--output", help="write the report to FILE instead of stdout"
    )

    ids_parser = subparsers.add_parser("ids", help="Print the per-CAN-ID table (CSV)")
    ids_parser.add_argument("--input", required=True, help=INPUT_FORMAT_HINT)
    return parser


def _print_warnings(session: LogSession) -> None:
    """Print loader warnings to stderr (stdout stays clean for redirection)."""
    for warning in session.warnings:
        print(f"warning: {warning}", file=sys.stderr)


def _load_input(path_text: str) -> LogSession:
    """Load a session log, raising FileFormatError for missing files."""
    path = Path(path_text)
    if not path.is_file():
        raise FileFormatError(f"log file not found: {path}")
    session = load_session(path)
    return session


def _run_analyze(args: argparse.Namespace) -> int:
    """Handle the ``analyze`` subcommand."""
    session = _load_input(args.input)
    _print_warnings(session)
    database = None
    if args.dbc:
        database = SignalDatabase.from_file(args.dbc)
    expected_periods = None
    preset_name = None
    if args.preset:
        preset = load_preset(args.preset)
        expected_periods = preset.periods
        preset_name = preset.name
    analysis: Analysis = analyze(
        session,
        database=database,
        expected_periods=expected_periods,
        preset_name=preset_name,
    )
    text = render(analysis, args.format)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"wrote {args.format} report to {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


def _run_ids(args: argparse.Namespace) -> int:
    """Handle the ``ids`` subcommand (per-CAN-ID CSV table)."""
    session = _load_input(args.input)
    _print_warnings(session)
    stats = compute_stats(session)
    sys.stdout.write(per_id_csv(stats))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point; returns the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "analyze":
            return _run_analyze(args)
        return _run_ids(args)
    except (FileFormatError, SignalDatabaseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
