"""Command-line interface for dora-roi-xbrl (`dora-roi`)."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .demo import build_demo_package_bytes, write_demo_package
from .formatter import STUDIO_URL, format_report_json, format_report_table
from .lei import validate_lei
from .loader import load_package_bytes
from .validator import validate_package, validate_path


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
            "EBA Reporting Framework 4.0 structural, UTF-8 no-BOM, ISO 17442 LEI MOD 97-10, "
            "Error 714/807/808, closed-list prefix, and conditional rules (VR_01-VR_12)."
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
        help="Output machine-readable JSON report for CI/CD pipelines",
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
        "--no-color",
        action="store_true",
        help="Disable ANSI color sequences in terminal output",
    )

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

    passed = report.valid and (not args.strict or report.warning_count == 0)
    return 0 if passed else 1


def _cmd_demo(args: argparse.Namespace) -> int:
    if args.output:
        try:
            written = write_demo_package(args.output, as_dir=args.as_dir)
            report = validate_path(written)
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
                    no_color=args.no_color,
                    stream=sys.stdout,
                )
            )
            print(f"\nRe-validate anytime with: dora-roi validate {written}")
        return 0 if report.valid else 1

    # Zero-write in-memory demo generation + self-validation
    root_folder, zip_bytes = build_demo_package_bytes()
    pkg = load_package_bytes(zip_bytes, source_label=f"<in-memory>/{root_folder}.zip")
    report = validate_package(pkg)

    if args.as_json:
        print(format_report_json(report, __version__))
    else:
        print(
            format_report_table(
                report,
                __version__,
                no_color=args.no_color,
                stream=sys.stdout,
            )
        )
        print("\nWrite this synthetic 15-table demo ZIP to disk with:")
        print("  dora-roi demo -o dora-roi-demo.zip")
        print(f"\nConvert your own Excel (.xlsx) register locally in-browser: {STUDIO_URL}")
    return 0 if report.valid else 1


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
