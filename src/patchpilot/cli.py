"""Command-line interface for analyzing a saved unified diff."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from patchpilot.analyzer import analyze
from patchpilot.consequence import analyze_consequences
from patchpilot.models import AnalyzeRequest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="patchpilot",
        description="Explainable static risk triage for a unified diff.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    command = subparsers.add_parser("analyze", help="Analyze a diff file or standard input.")
    command.add_argument(
        "--diff-file",
        type=Path,
        help="Path to a unified diff. If omitted, read standard input.",
    )
    command.add_argument("--title", default="Local diff analysis")
    command.add_argument("--base-ref", default="base")
    command.add_argument("--head-ref", default="head")
    command.add_argument("--json", action="store_true", help="Print the full JSON response.")
    consequence = subparsers.add_parser(
        "consequence", help="Trace downstream impact in a local Python repository."
    )
    consequence.add_argument("--repo-root", type=Path, required=True)
    consequence.add_argument("--diff-file", type=Path, required=True)
    consequence.add_argument("--max-depth", type=int, default=5)
    consequence.add_argument(
        "--coverage-json",
        type=Path,
        help="coverage.py JSON exported with --show-contexts.",
    )
    consequence.add_argument("--json", action="store_true", help="Print the full JSON report.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "consequence":
            diff = args.diff_file.read_text(encoding="utf-8")
            coverage_data = (
                json.loads(args.coverage_json.read_text(encoding="utf-8"))
                if args.coverage_json
                else None
            )
            report = analyze_consequences(
                args.repo_root, diff, max_depth=args.max_depth, coverage_data=coverage_data
            )
            report = analyze_consequences(
                args.repo_root, diff, max_depth=args.max_depth, coverage_data=coverage_data
            )
            if args.json:
                print(json.dumps(report.to_dict(), indent=2))
                return 0
            print(f"Consequence analysis: {len(report.changed_files)} changed file(s)")
            modules = report.graph_stats.get("modules", 0)
            edges = report.graph_stats.get("edges", 0)
            print(f"Indexed {modules} modules and {edges} dependency edges.")
            print("\nDownstream impact:")
            for item in report.impacted_files:
                print(
                    f"  [depth {item.depth}] {item.path} "
                    f"({item.relationship}, {item.confidence} confidence)"
                )
                print("    Causal path: " + " -> ".join(item.causal_path))
            print("\nGraph-selected tests:")
            for path in report.targeted_tests:
                print(f"  - {path}")
            print("\nChanged-line coverage baseline tests:")
            for path in report.coverage_selected_tests:
                print(f"  - {path}")
            print("\nGraph-only test candidates:")
            for path in report.graph_only_tests:
                print(f"  - {path}")
            for warning in report.warnings:
                print(f"WARNING: {warning}")
            print("\nPredictions are static hypotheses, not proof of runtime failure.")
            return 0
        diff = args.diff_file.read_text(encoding="utf-8") if args.diff_file else sys.stdin.read()
        request = AnalyzeRequest(
            title=args.title,
            base_ref=args.base_ref,
            head_ref=args.head_ref,
            diff=diff,
        )
        result = analyze(request)
    except (OSError, UnicodeError, ValidationError, ValueError) as exc:
        print(f"patchpilot: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(result.model_dump_json(indent=2))
        return 0

    print(f"{result.title}: {result.risk_level.upper()} risk ({result.risk_score}/100)")
    print(result.summary)
    if not result.analysis_complete:
        print("Analysis status: INCOMPLETE — risk score may understate unparsed changes.")
    if result.analysis_warnings:
        print()
        print("Analysis warnings:")
        for warning in result.analysis_warnings:
            print(f"  WARNING: {warning}")
    print()
    if result.files:
        print("Changed files:")
        for item in result.files:
            print(f"  {item.path} (+{item.additions}/-{item.deletions})")
        print()
    print("Findings:")
    for finding in result.findings:
        print(f"  [{finding.severity.upper()}] {finding.title} ({finding.rule_id})")
        print(f"    {finding.detail}")
        for evidence in finding.evidence:
            print(f"    Evidence: {evidence}")
        for location in finding.locations:
            print(f"    Location: {location}")
    print()
    print("Suggested checks:")
    for recommendation in result.recommended_tests:
        print(f"  - {recommendation}")
    print()
    print(result.disclaimer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
