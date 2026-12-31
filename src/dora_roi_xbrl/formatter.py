"""Clean CLI Table, JSON, SARIF 2.1.0, and GitHub Step Summary Formatters for dora-roi-xbrl."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any, TextIO

from .schema import TABLE_BY_ID
from .validator import ValidationIssue, ValidationReport

STUDIO_URL = "https://doraroi.cuhuuhoang.com"
SARIF_SCHEMA_URL = "https://json.schemastore.org/sarif-2.1.0.json"

CORE_SARIF_RULES: dict[str, tuple[str, str, str]] = {
    "EBA-ERR-714": (
        "EbaError714EntityIdMismatch",
        "EBA Error 714: parameters.csv entityID invalid or mismatched with B_01.01.c0010",
        "error",
    ),
    "EBA-ERR-805": (
        "EbaError805PrimaryKeyOrScope",
        "EBA Error 805: Blank open-table primary key or IND/CON scope inconsistency",
        "error",
    ),
    "EBA-ERR-807": (
        "EbaError807BrokenForeignKey",
        "EBA Error 807: Broken cross-table foreign key reference across DORA RoI templates",
        "error",
    ),
    "EBA-ERR-808": (
        "EbaError808FilingIndicators",
        "EBA Error 808: FilingIndicators.csv missing, malformed, or inconsistent with CSV tables",
        "error",
    ),
    "EBA-PKG-BOM": (
        "EbaPackageUtf8BomForbidden",
        "EBA UTF-8 BOM detected (files must be UTF-8 without BOM)",
        "error",
    ),
    "EBA-PKG-ROOT": (
        "EbaPackageSingleRootRequired",
        "XBRL Report Packages 1.0 requires a single top-level root folder inside the ZIP archive",
        "error",
    ),
    "EBA-LEI-01": (
        "EbaInvalidIso17442Lei",
        "Invalid ISO 17442 Legal Entity Identifier (MOD 97-10 checksum failure)",
        "error",
    ),
    "EBA-LEI-04": (
        "EbaInvalidProviderLei",
        "ICT third-party provider LEI failed ISO 17442 MOD 97-10 verification",
        "error",
    ),
    "EBA-QCO-02": (
        "EbaIdentifierCodeTypeMismatch",
        "Identifier code type (eba_qCO:*) mismatches LEI vs EUID/CRN/VAT value format",
        "error",
    ),
    "EBA-WARN-B0103": (
        "EbaB0103EmptyBranchesSoftWarning",
        "Optional template B_01.03 (Branches) has 0 rows (non-blocking EBA Errata 5 soft warning)",
        "warning",
    ),
}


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


def _md_escape(raw: str | None) -> str:
    return str(raw or "").replace("|", "\\|").replace("\r\n", " ").replace("\n", " ").replace("\r", " ")


def _normalize_uri(path_str: str | None, fallback: str = "dora-roi-package.zip") -> str:
    if not path_str or path_str.startswith("<"):
        return fallback
    raw = path_str.replace("\\", "/")
    try:
        p = Path(path_str)
        if p.is_absolute():
            rel = os.path.relpath(str(p), os.getcwd()).replace("\\", "/")
            if not rel.startswith(".."):
                raw = rel
            else:
                raw = p.name or fallback
    except (ValueError, OSError):
        pass
    cleaned = raw.lstrip("./").lstrip("/")
    if not cleaned or cleaned.startswith(".."):
        return Path(path_str).name or fallback
    return cleaned


def _resolve_issue_artifact_uri(report: ValidationReport, issue: ValidationIssue, base_uri: str) -> str:
    if report.source_kind != "dir":
        return base_uri

    table = (issue.table or "").strip()
    if table in TABLE_BY_ID:
        rel_sub = f"reports/{TABLE_BY_ID[table].file_name}"
    elif table in {"parameters.csv", "FilingIndicators.csv"}:
        rel_sub = f"reports/{table}"
    elif "/" in table:
        rel_sub = table.lstrip("/")
    else:
        return base_uri

    # Check if root_folder sits inside base_uri directory
    base_path = Path(report.source_path)
    direct = base_path / rel_sub
    if direct.is_file():
        return _normalize_uri(str(direct), fallback=f"{base_uri}/{rel_sub}")
    if report.root_folder:
        nested = base_path / report.root_folder / rel_sub
        if nested.is_file():
            return _normalize_uri(str(nested), fallback=f"{base_uri}/{report.root_folder}/{rel_sub}")
    return f"{base_uri.rstrip('/')}/{rel_sub}"


def _severity_to_sarif_level(severity: str) -> str:
    sev = (severity or "").lower()
    if sev == "error":
        return "error"
    if sev == "warning":
        return "warning"
    return "note"


def _severity_to_score(severity: str) -> str:
    sev = (severity or "").lower()
    if sev == "error":
        return "8.0"
    if sev == "warning":
        return "4.5"
    return "1.0"


def _rule_name_from_id(rule_id: str) -> str:
    parts = [p for p in rule_id.replace("_", "-").split("-") if p]
    return "".join(p.capitalize() for p in parts) or "EbaDoraRule"


def format_report_json(report: ValidationReport, version: str) -> str:
    payload = report.to_dict()
    payload["tool"] = {
        "name": "dora-roi-xbrl",
        "version": version,
        "spec": "EBA Reporting Framework 4.0 (Errata 5) / ITS (EU) 2024/2956",
        "studioUrl": STUDIO_URL,
    }
    return json.dumps(payload, indent=2)


def format_report_sarif(
    report: ValidationReport,
    version: str,
    *,
    artifact_uri: str | None = None,
) -> str:
    """Emit a strict SARIF 2.1.0 report for GitHub Code Scanning Alerts."""
    base_uri = _normalize_uri(artifact_uri or report.source_path)

    rules_by_id: dict[str, dict[str, Any]] = {}
    for rid, (rname, rdesc, rlevel) in CORE_SARIF_RULES.items():
        rules_by_id[rid] = {
            "id": rid,
            "name": rname,
            "shortDescription": {"text": rdesc},
            "fullDescription": {
                "text": f"{rdesc}. Validated against EU DORA ITS (EU) 2024/2956 & EBA DPM 4.0 (Errata 5)."
            },
            "helpUri": STUDIO_URL,
            "defaultConfiguration": {"level": rlevel},
            "properties": {
                "tags": ["compliance", "eu-dora", "eba-dpm-4.0", "xbrl-csv"],
                "precision": "high",
                "security-severity": "8.0" if rlevel == "error" else "4.5",
            },
        }

    results: list[dict[str, Any]] = []
    for iss in report.issues:
        level = _severity_to_sarif_level(iss.severity)
        if iss.rule_id not in rules_by_id:
            rules_by_id[iss.rule_id] = {
                "id": iss.rule_id,
                "name": _rule_name_from_id(iss.rule_id),
                "shortDescription": {"text": f"EU DORA EBA DPM 4.0 validation rule {iss.rule_id}"},
                "fullDescription": {
                    "text": f"Validation rule {iss.rule_id} from EU DORA Register of Information EBA DPM 4.0 (Errata 5)."
                },
                "helpUri": STUDIO_URL,
                "defaultConfiguration": {"level": level},
                "properties": {
                    "tags": ["compliance", "eu-dora", "eba-dpm-4.0", "xbrl-csv"],
                    "precision": "high",
                    "security-severity": _severity_to_score(iss.severity),
                },
            }

        target_uri = _resolve_issue_artifact_uri(report, iss, base_uri)
        # CSV row 1 corresponds to file line 2 (line 1 is the CSV header row)
        start_line = (iss.row + 1) if (iss.row is not None and iss.row >= 1) else 1

        loc_parts = [iss.table]
        if iss.row is not None:
            loc_parts.append(f"row {iss.row}")
        if iss.column:
            loc_parts.append(f"[{iss.column}]")
        loc_text = " ".join(loc_parts)
        msg_text = f"[{iss.rule_id}] {loc_text}: {iss.message}"
        if iss.value:
            msg_text += f" (value={iss.value!r})"
        if iss.hint:
            msg_text += f" — Hint: {iss.hint}"

        fp_seed = f"{iss.rule_id}|{target_uri}|{iss.table}|{iss.row or ''}|{iss.column or ''}|{iss.value or ''}"
        fp_hash = hashlib.sha256(fp_seed.encode("utf-8")).hexdigest()

        logical_name = f"{iss.table}.{iss.column}" if iss.column else iss.table
        results.append(
            {
                "ruleId": iss.rule_id,
                "level": level,
                "message": {"text": msg_text},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": target_uri},
                            "region": {"startLine": start_line},
                        },
                        "logicalLocations": [
                            {
                                "name": logical_name,
                                "fullyQualifiedName": f"{report.root_folder or base_uri}/{logical_name}",
                                "kind": "resource",
                            }
                        ],
                    }
                ],
                "partialFingerprints": {"primaryLocationLineHash": fp_hash},
                "properties": {
                    "table": iss.table,
                    "row": iss.row,
                    "column": iss.column,
                    "severity": iss.severity,
                    "entityID": report.entity_id,
                    "refPeriod": report.ref_period,
                },
            }
        )

    sarif_doc = {
        "$schema": SARIF_SCHEMA_URL,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "dora-roi-xbrl",
                        "informationUri": STUDIO_URL,
                        "version": version,
                        "rules": list(rules_by_id.values()),
                    }
                },
                "invocations": [
                    {
                        "executionSuccessful": True,
                        "endTimeUtc": report.validated_at,
                    }
                ],
                "results": results,
            }
        ],
    }
    return json.dumps(sarif_doc, indent=2) + "\n"


def format_report_markdown(
    report: ValidationReport,
    version: str,
    *,
    strict: bool = False,
    sarif_path: str = "",
    json_path: str = "",
) -> str:
    """Emit a rich GitHub Step Summary Markdown report."""
    passed = report.valid and (not strict or report.warning_count == 0)
    if passed:
        verdict = "PASS — READY FOR NCA SUBMISSION"
        badge = "PASS"
    elif strict and report.valid and report.warning_count > 0:
        verdict = "FAIL (STRICT MODE — WARNINGS PRESENT)"
        badge = "FAIL (STRICT)"
    else:
        verdict = "FAIL — BLOCKING EBA VALIDATION ERRORS FOUND"
        badge = "FAIL"

    lines: list[str] = [
        f"## EU DORA RoI `xBRL-CSV` Validation — `{badge}`",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **Verdict** | **{verdict}** |",
        f"| **Readiness Score** | `{report.score}/100` |",
        f"| **Errors / Warnings** | `{report.error_count}` blocking errors · `{report.warning_count}` warnings |",
        f"| **Tables & Rows** | `{report.populated_tables}/15` populated templates · `{report.total_rows}` rows · `{report.checks_evaluated}` checks |",
        f"| **Target** | `{_md_escape(report.source_path)}` (`{report.source_kind}`) |",
        f"| **Parameters** | `entityID={_md_escape(report.entity_id or '<missing>')}` · `refPeriod={_md_escape(report.ref_period or '<missing>')}` · `baseCurrency={_md_escape(report.base_currency or '<missing>')}` |",
        f"| **Validator** | `dora-roi-xbrl v{version}` (EBA DPM 4.0 Errata 5 / ITS (EU) 2024/2956) |",
    ]
    if sarif_path:
        lines.append(f"| **SARIF 2.1.0 Output** | `{_md_escape(sarif_path)}` |")
    if json_path:
        lines.append(f"| **JSON Report** | `{_md_escape(json_path)}` |")

    lines.extend(
        [
            "",
            "### 15-Table EBA DPM 4.0 Template Matrix",
            "",
            "| Template | File | FilingInd | Rows | Errors | Warnings | Status |",
            "| :--- | :--- | :---: | ---: | ---: | ---: | :---: |",
        ]
    )
    for s in report.table_summaries:
        st_label = s.status.upper()
        lines.append(
            f"| `{s.template_id}` | `{s.file_name}` | `{_md_escape(s.filing_indicator)}` | "
            f"{s.row_count} | {s.error_count} | {s.warning_count} | **{st_label}** |"
        )

    if report.issues:
        max_rows = 50
        lines.extend(
            [
                "",
                f"### Validation Diagnostics ({len(report.issues)} total)",
                "",
                "| Severity | Rule ID | Location | Message | Hint |",
                "| :---: | :--- | :--- | :--- | :--- |",
            ]
        )
        for iss in report.issues[:max_rows]:
            loc = iss.table
            if iss.row is not None:
                loc += f" row {iss.row}"
            if iss.column:
                loc += f" `{iss.column}`"
            lines.append(
                f"| **{iss.severity.upper()}** | `{_md_escape(iss.rule_id)}` | {_md_escape(loc)} | "
                f"{_md_escape(iss.message)} | {_md_escape(iss.hint or '—')} |"
            )
        if len(report.issues) > max_rows:
            lines.append(
                f"\n*Showing first {max_rows} of {len(report.issues)} diagnostics. Inspect JSON or SARIF output for full details.*"
            )

    lines.extend(
        [
            "",
            f"> Need 100% browser-local Excel (`.xlsx`) -> `xBRL-CSV` conversion, live GLEIF LEI status/drift audit, or 15-table NCA filing packs? Visit **[DORA RoI xBRL-CSV Studio]({STUDIO_URL}/)** (zero server upload).",
            "",
        ]
    )
    return "\n".join(lines)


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
