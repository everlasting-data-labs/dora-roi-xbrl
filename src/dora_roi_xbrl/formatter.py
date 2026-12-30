"""Clean CLI Table & JSON Output Formatters for dora-roi-xbrl."""

from __future__ import annotations

import json
import os
import sys
from typing import TextIO

from .validator import ValidationReport

STUDIO_URL = "https://doraroi.cuhuuhoang.com"


class _Ansi:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    CYAN = "\033[36m"


def _supports_color(stream: TextIO, no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR") is not None:
        return False
    return hasattr(stream, "isatty") and stream.isatty()


def _c(text: str, code: str, enabled: bool) -> str:
    return f"{code}{text}{_Ansi.RESET}" if enabled else text


def format_report_json(report: ValidationReport, version: str) -> str:
    payload = report.to_dict()
    payload["tool"] = {
        "name": "dora-roi-xbrl",
        "version": version,
        "spec": "EBA Reporting Framework 4.0 / ITS (EU) 2024/2956",
        "studioUrl": STUDIO_URL,
    }
    return json.dumps(payload, indent=2)


def format_report_table(
    report: ValidationReport,
    version: str,
    *,
    strict: bool = False,
    quiet: bool = False,
    no_color: bool = False,
    stream: TextIO | None = None,
) -> str:
    color = _supports_color(stream or sys.stdout, no_color)
    passed = report.valid and (not strict or report.warning_count == 0)

    lines: list[str] = []
    title = f"dora-roi-xbrl v{version} — EBA DPM 4.0 DORA RoI xBRL-CSV Validator"
    lines.append(_c(title, _Ansi.BOLD + _Ansi.CYAN, color))
    lines.append("=" * len(title))
    lines.append(f"Target       : {report.source_path} ({report.source_kind})")
    if report.root_folder:
        lines.append(f"Root Folder  : {report.root_folder}")
    lines.append(
        f"Parameters   : entityID={report.entity_id or '<missing>'} | "
        f"refPeriod={report.ref_period or '<missing>'} | "
        f"baseCurrency={report.base_currency or '<missing>'}"
    )

    if not quiet:
        lines.append("")
        hdr = f"{'Template':<9} {'File':<13} {'FilingInd':<10} {'Rows':>6} {'Err':>5} {'Warn':>5}  {'Status':<8} Title"
        lines.append(_c(hdr, _Ansi.BOLD, color))
        lines.append("-" * 92)
        for s in report.table_summaries:
            if s.status == "fail":
                st = _c(f"{'FAIL':<8}", _Ansi.BOLD + _Ansi.RED, color)
            elif s.status == "warn":
                st = _c(f"{'WARN':<8}", _Ansi.BOLD + _Ansi.YELLOW, color)
            elif s.status == "empty":
                st = _c(f"{'EMPTY':<8}", _Ansi.DIM, color)
            else:
                st = _c(f"{'PASS':<8}", _Ansi.GREEN, color)
            lines.append(
                f"{s.template_id:<9} {s.file_name:<13} {s.filing_indicator:<10} "
                f"{s.row_count:>6} {s.error_count:>5} {s.warning_count:>5}  {st} {s.title}"
            )

    lines.append("")
    if passed:
        verdict = _c("PASS — READY FOR NCA SUBMISSION", _Ansi.BOLD + _Ansi.GREEN, color)
    elif strict and report.valid and report.warning_count > 0:
        verdict = _c("FAIL (STRICT MODE — WARNINGS PRESENT)", _Ansi.BOLD + _Ansi.YELLOW, color)
    else:
        verdict = _c("FAIL — BLOCKING EBA VALIDATION ERRORS FOUND", _Ansi.BOLD + _Ansi.RED, color)

    lines.append(
        f"Verdict      : {verdict}  |  Score: {report.score}/100  |  "
        f"Errors: {report.error_count}  |  Warnings: {report.warning_count}  |  "
        f"Tables: {report.populated_tables}/15  |  Rows: {report.total_rows}  |  "
        f"Checks: {report.checks_evaluated}"
    )

    if report.issues:
        lines.append("")
        lines.append(_c("Diagnostics:", _Ansi.BOLD, color))
        lines.append("-" * 92)
        for iss in report.issues:
            if iss.severity == "error":
                badge = _c("ERROR", _Ansi.BOLD + _Ansi.RED, color)
            elif iss.severity == "warning":
                badge = _c("WARN ", _Ansi.BOLD + _Ansi.YELLOW, color)
            else:
                badge = _c("INFO ", _Ansi.CYAN, color)

            loc = iss.table
            if iss.row is not None:
                loc += f" row {iss.row}"
            if iss.column:
                loc += f" [{iss.column}]"

            val_part = f" (value={iss.value!r})" if iss.value else ""
            lines.append(f"[{badge}] {iss.rule_id:<14} {loc}: {iss.message}{val_part}")
            if iss.hint:
                lines.append(f"        {_c('Hint:', _Ansi.DIM, color)} {iss.hint}")

    if not passed:
        lines.append("")
        lines.append(
            _c(
                f"Need browser-local Excel -> xBRL-CSV conversion, live GLEIF LEI lookup, or auto-fix? {STUDIO_URL}",
                _Ansi.DIM,
                color,
            )
        )

    return "\n".join(lines)
