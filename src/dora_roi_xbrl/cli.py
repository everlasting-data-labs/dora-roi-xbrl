"""Command-line interface for dora-roi-xbrl (`dora-roi`)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .demo import build_demo_package_bytes, write_demo_package
from .formatter import (
    STUDIO_URL,
    format_report_json,
    format_report_markdown,
    format_report_sarif,
    format_report_table,
)
from .lei import validate_lei
from .loader import load_package_bytes
from .validator import ValidationReport, validate_package, validate_path


def _write_text(file_path: str, content: str) -> str:
    p = Path(file_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return str(p)


def _emit_report_artifacts(
    report: ValidationReport,
    *,
    strict: bool,
    sarif_path: str | None,
    json_out_path: str | None,
    summary_out_path: str | None,
    github_actions: bool,
    artifact_uri: str | None = None,
) -> tuple[bool, str, str]:
    passed = report.valid and (not strict or report.warning_count == 0)
    written_sarif = ""
    written_json = ""

    if sarif_path:
        sarif_content = format_report_sarif(report, __version__, artifact_uri=artifact_uri)
        written_sarif = _write_text(sarif_path, sarif_content)

    if json_out_path:
        written_json = _write_text(json_out_path, format_report_json(report, __version__) + "\n")

    md_summary = ""
    if summary_out_path or (github_actions and os.environ.get("GITHUB_STEP_SUMMARY")):
        md_summary = format_report_markdown(
            report,
            __version__,
            strict=strict,
            sarif_path=written_sarif,
            json_path=written_json,
        )

    if summary_out_path:
        _write_text(summary_out_path, md_summary)

    if github_actions:
        gh_summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if gh_summary and md_summary:
            with open(gh_summary, "a", encoding="utf-8") as fh:
                fh.write(md_summary)
                if not md_summary.endswith("\n"):
                    fh.write("\n")

        gh_output = os.environ.get("GITHUB_OUTPUT")
        if gh_output:
            verdict = "PASS" if passed else "FAIL"
            out_lines = [
                f"valid={'true' if passed else 'false'}",
                f"verdict={verdict}",
                f"score={report.score}",
                f"errors={report.error_count}",
                f"warnings={report.warning_count}",
                f"populated-tables={report.populated_tables}",
                f"total-rows={report.total_rows}",
                f"sarif-file={written_sarif}",
                f"json-file={written_json}",
            ]
            with open(gh_output, "a", encoding="utf-8") as fh:
                fh.write("\n".join(out_lines) + "\n")

    return passed, written_sarif, written_json


def _add_report_output_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--sarif",
        nargs="?",
        const="dora-roi-results.sarif",
        default=None,
        metavar="PATH",
        help="Write SARIF 2.1.0 report for GitHub Code Scanning (default: dora-roi-results.sarif)",
    )
    p.add_argument(
        "--json-out",
        default=None,
        metavar="PATH",
        help="Write machine-readable JSON validation report to file",
    )
    p.add_argument(
        "--summary-out",
        default=None,
        metavar="PATH",
        help="Write Markdown validation summary table to file",
    )
    p.add_argument(
        "--github-actions",
        action="store_true",
        help="Emit GitHub Actions GITHUB_OUTPUT variables and GITHUB_STEP_SUMMARY Markdown table",
    )


def _build_parser() -> argparse.ArgumentParser:
    epilog = (
        "Companion browser-local Excel -> xBRL-CSV converter, live GLEIF LEI bulk lookup,\n"
        f"and full 15-table NCA submission studio (zero data upload): {STUDIO_URL}"
    )
    parser = argparse.ArgumentParser(
        prog="dora-roi",
        description=(
            "Zero-dependency EBA DPM 4.0 DORA Register of Information (RoI) xBRL-CSV "
            "pre-submission validator CLI (ITS (EU) 2024/2956)."
        ),
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"dora-roi-xbrl {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    # validate
    p_val = subparsers.add_parser(
        "validate",
        help="Validate an EBA DPM 4.0 DORA RoI xBRL-CSV .zip archive or unpacked directory",
        description=(
            "Validate a DORA RoI xBRL-CSV report package (.zip or directory) against "
            "EBA Reporting Framework 4.0 (Errata 5) structural, UTF-8 no-BOM, ISO 17442 LEI MOD 97-10, "
            "Error 714/805/807/808, closed-list prefix, and conditional rules (VR_01-VR_12)."
        ),
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_val.add_argument(
        "path",
        help="Path to the EBA xBRL-CSV .zip archive or unpacked package directory",
    )
    p_val.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output machine-readable JSON report to stdout for CI/CD pipelines",
    )
    p_val.add_argument(
        "--strict",
        "--fail-on-warning",
        action="store_true",
        dest="strict",
        help="Exit with code 1 if any warnings are present in addition to blocking errors",
    )
    p_val.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Hide the 15-table matrix and print only summary + diagnostics",
    )
    p_val.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color sequences in terminal output",
    )
    _add_report_output_flags(p_val)

    # demo
    p_demo = subparsers.add_parser(
        "demo",
        help="Generate and/or validate a synthetic 15-table EU financial entity demo package",
        description=(
            "Generate a complete, 0-error, 15-table EBA DPM 4.0 xBRL-CSV demo package "
            "(NordicPay Digital Bank S.A., valid synthetic ISO 17442 LEIs). "
            "With no --output, runs an in-memory generation & full validation (safe on read-only filesystems)."
        ),
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_demo.add_argument(
        "-o",
        "--output",
        help="Write the synthetic 15-table demo package to this .zip path (or directory with --dir)",
    )
    p_demo.add_argument(
        "--dir",
        action="store_true",
        dest="as_dir",
        help="Write unpacked EBA directory tree into --output instead of a .zip file",
    )
    p_demo.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output JSON summary/validation report",
    )
    p_demo.add_argument(
        "--strict",
        "--fail-on-warning",
        action="store_true",
        dest="strict",
        help="Exit with code 1 if any warnings are present",
    )
    p_demo.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color sequences in terminal output",
    )
    _add_report_output_flags(p_demo)

    # lei
    p_lei = subparsers.add_parser(
        "lei",
        help="Verify one or more ISO 17442 LEIs offline using MOD 97-10 checksums",
        description=(
            "Check 20-character ISO 17442 Legal Entity Identifiers offline via MOD 97-10. "
            f"For live GLEIF registration status lookup, visit {STUDIO_URL}/#gleif-section"
        ),
    )
    p_lei.add_argument("leis", nargs="+", help="One or more 20-character LEI codes to verify")
    p_lei.add_argument("--json", action="store_true", dest="as_json", help="Output JSON result")

    return parser


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        report = validate_path(args.path)
    except (FileNotFoundError, ValueError, OSError) as exc:
        if args.as_json:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 2

    try:
        passed, written_sarif, _ = _emit_report_artifacts(
            report,
            strict=args.strict,
            sarif_path=args.sarif,
            json_out_path=args.json_out,
            summary_out_path=args.summary_out,
            github_actions=args.github_actions,
            artifact_uri=args.path,
        )
    except OSError as exc:
        print(f"Error writing output artifact: {exc}", file=sys.stderr)
        return 2

    if args.as_json:
        print(format_report_json(report, __version__))
    else:
        print(
            format_report_table(
                report,
                __version__,
                strict=args.strict,
                quiet=args.quiet,
                no_color=args.no_color,
                stream=sys.stdout,
            )
        )
        if written_sarif:
            print(f"\nSARIF 2.1.0 report written to: {written_sarif}")

    return 0 if passed else 1


def _cmd_demo(args: argparse.Namespace) -> int:
    if args.output:
        try:
            written = write_demo_package(args.output, as_dir=args.as_dir)
            report = validate_path(written)
            passed, written_sarif, _ = _emit_report_artifacts(
                report,
                strict=args.strict,
                sarif_path=args.sarif,
                json_out_path=args.json_out,
                summary_out_path=args.summary_out,
                github_actions=args.github_actions,
                artifact_uri=str(written),
            )
        except OSError as exc:
            if args.as_json:
                print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
            else:
                print(f"Error writing demo package: {exc}", file=sys.stderr)
            return 2

        if args.as_json:
            payload = json.loads(format_report_json(report, __version__))
            payload["writtenPath"] = str(written)
            print(json.dumps(payload, indent=2))
        else:
            print(f"Wrote synthetic 15-table EBA DPM 4.0 demo package to: {written}\n")
            print(
                format_report_table(
                    report,
                    __version__,
                    strict=args.strict,
                    no_color=args.no_color,
                    stream=sys.stdout,
                )
            )
            if written_sarif:
                print(f"\nSARIF 2.1.0 report written to: {written_sarif}")
            print(f"\nRe-validate anytime with: dora-roi validate {written}")
        return 0 if passed else 1

    # Zero-write in-memory demo generation + self-validation
    root_folder, zip_bytes = build_demo_package_bytes()
    pkg = load_package_bytes(zip_bytes, source_label=f"<in-memory>/{root_folder}.zip")
    report = validate_package(pkg)

    try:
        passed, written_sarif, _ = _emit_report_artifacts(
            report,
            strict=args.strict,
            sarif_path=args.sarif,
            json_out_path=args.json_out,
            summary_out_path=args.summary_out,
            github_actions=args.github_actions,
            artifact_uri=f"{root_folder}.zip",
        )
    except OSError as exc:
        print(f"Error writing output artifact: {exc}", file=sys.stderr)
        return 2

    if args.as_json:
        print(format_report_json(report, __version__))
    else:
        print(
            format_report_table(
                report,
                __version__,
                strict=args.strict,
                no_color=args.no_color,
                stream=sys.stdout,
            )
        )
        if written_sarif:
            print(f"\nSARIF 2.1.0 report written to: {written_sarif}")
        print("\nWrite this synthetic 15-table demo ZIP to disk with:")
        print("  dora-roi demo -o dora-roi-demo.zip")
        print(f"\nConvert your own Excel (.xlsx) register locally in-browser: {STUDIO_URL}")
    return 0 if passed else 1


def _cmd_lei(args: argparse.Namespace) -> int:
    results = []
    all_valid = True
    for raw in args.leis:
        res = validate_lei(raw)
        if not res.valid:
            all_valid = False
        results.append(
            {
                "input": raw,
                "normalized": res.normalized,
                "valid": res.valid,
                "reason": res.reason,
            }
        )

    if args.as_json:
        print(json.dumps({"allValid": all_valid, "results": results}, indent=2))
    else:
        for r in results:
            status = "VALID  " if r["valid"] else "INVALID"
            detail = "" if r["valid"] else f" — {r['reason']}"
            print(f"[{status}] {r['normalized'] or r['input']}{detail}")
        print(f"\nLive GLEIF entity status & bulk lookup: {STUDIO_URL}/#gleif-section")

    return 0 if all_valid else 1


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "validate":
        return _cmd_validate(args)
    if args.command == "demo":
        return _cmd_demo(args)
    if args.command == "lei":
        return _cmd_lei(args)
    parser.print_help()
    return 0
