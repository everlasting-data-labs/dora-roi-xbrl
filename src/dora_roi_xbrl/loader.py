"""Strict EBA DPM 4.0 xBRL-CSV Report Package Loader (ZIP archive or directory).

Validates archive integrity, single-root layout, safe paths, UTF-8 without BOM,
CRLF line endings, JSON manifests, parameters.csv, FilingIndicators.csv, and
all 15 DORA ITS (EU) 2024/2956 CSV tables (b_01.01.csv - b_99.01.csv).
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .schema import (
    ALL_TABLE_IDS,
    EBA_DORA_4_0_EXTENDS_URL,
    EBA_DORA_REPORT_PACKAGE_DOC_TYPE,
    EBA_DORA_XBRL_CSV_DOC_TYPE,
    TABLE_BY_ID,
    match_table_id,
)

UTF8_BOM = b"\xef\xbb\xbf"
MAX_MEMBER_BYTES = 50 * 1024 * 1024      # 50 MiB safety guard per archive member
MAX_TOTAL_BYTES = 250 * 1024 * 1024      # 250 MiB safety guard total uncompressed

ENTITY_ID_RE = re.compile(r"^rs:([A-Za-z0-9]{20})\.(IND|CON)$")


@dataclass
class RawIssue:
    rule_id: str
    severity: str  # "error" | "warning" | "info"
    table: str
    message: str
    row: int | None = None
    column: str | None = None
    value: str | None = None
    hint: str | None = None


@dataclass
class PackageMeta:
    entity_id_raw: str = ""
    entity_lei: str = ""
    scope: str = ""
    country: str = ""
    ref_period: str = ""
    base_currency_raw: str = ""
    base_currency: str = ""
    decimals_integer: str = ""
    decimals_monetary: str = ""
    raw_params: dict[str, str] = field(default_factory=dict)


@dataclass
class LoadedPackage:
    source_path: str
    source_kind: str  # "zip" | "dir" | "memory"
    root_folder: str
    file_count: int
    meta: PackageMeta
    tables: dict[str, list[dict[str, str]]]
    present_table_files: set[str]
    filing_indicators: dict[str, str]  # templateID -> raw reported string ("true"/"false"/...)
    has_report_package_json: bool = False
    has_report_json: bool = False
    has_parameters_csv: bool = False
    has_filing_indicators_csv: bool = False
    load_issues: list[RawIssue] = field(default_factory=list)


def _is_unsafe_relpath(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        return True
    parts = [p for p in norm.split("/") if p]
    return any(p == ".." for p in parts)


def _decode_utf8_no_bom(
    raw: bytes,
    rel_name: str,
    issues: list[RawIssue],
    check_crlf: bool = False,
) -> str | None:
    if raw.startswith(UTF8_BOM):
        issues.append(
            RawIssue(
                rule_id="EBA-PKG-BOM",
                severity="error",
                table=rel_name,
                message=f"File '{rel_name}' starts with a UTF-8 BOM (0xEF 0xBB 0xBF), forbidden by EBA filing rules.",
                hint="Save as UTF-8 without BOM (Excel's 'CSV UTF-8' adds a BOM; use https://doraroi.cuhuuhoang.com for clean exports).",
            )
        )
        raw = raw[len(UTF8_BOM) :]

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        issues.append(
            RawIssue(
                rule_id="EBA-PKG-UTF8",
                severity="error",
                table=rel_name,
                message=f"File '{rel_name}' is not valid UTF-8: {exc}.",
                hint="Re-encode file as UTF-8 without BOM.",
            )
        )
        return None

    if check_crlf and b"\n" in raw:
        bare_lf = b"\n" in raw.replace(b"\r\n", b"")
        if bare_lf:
            issues.append(
                RawIssue(
                    rule_id="EBA-PKG-CRLF",
                    severity="warning",
                    table=rel_name,
                    message=f"CSV file '{rel_name}' uses LF line endings instead of RFC 4180 CRLF (\\r\\n).",
                    hint="Normalize CSV line endings to CRLF (\\r\\n) for strict EBA/NCA portal compatibility.",
                )
            )

    return text


def _parse_csv_rows(text: str) -> tuple[list[str], list[dict[str, str]]]:
    if not text.strip():
        return [], []
    reader = csv.reader(io.StringIO(text, newline=""))
    all_rows = list(reader)
    if not all_rows:
        return [], []
    headers = [h.strip() for h in all_rows[0]]
    rows: list[dict[str, str]] = []
    for raw_row in all_rows[1:]:
        if not any(cell.strip() for cell in raw_row):
            continue
        row_dict: dict[str, str] = {}
        for idx, hdr in enumerate(headers):
            if not hdr:
                continue
            row_dict[hdr] = raw_row[idx].strip() if idx < len(raw_row) else ""
        rows.append(row_dict)
    return headers, rows


def _process_members(
    members: list[tuple[str, bytes]],
    source_path: str,
    source_kind: str,
    root_folder: str,
    initial_issues: list[RawIssue],
) -> LoadedPackage:
    issues = list(initial_issues)
    meta = PackageMeta()
    tables: dict[str, list[dict[str, str]]] = {tid: [] for tid in ALL_TABLE_IDS}
    present_table_files: set[str] = set()
    filing_indicators: dict[str, str] = {}

    has_report_package_json = False
    has_report_json = False
    has_parameters_csv = False
    has_filing_indicators_csv = False

    for rel_path, raw_bytes in members:
        norm = rel_path.replace("\\", "/").lstrip("/")
        lower = norm.lower()

        # 1. META-INF/reportPackage.json
        if lower == "meta-inf/reportpackage.json":
            has_report_package_json = True
            if norm != "META-INF/reportPackage.json":
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-01",
                        severity="error",
                        table=norm,
                        message=f"Exact case 'META-INF/reportPackage.json' required, found '{norm}'.",
                    )
                )
            text = _decode_utf8_no_bom(raw_bytes, norm, issues)
            if text is not None:
                try:
                    data: Any = json.loads(text)
                    doc_type = (data.get("documentInfo") or {}).get("documentType") if isinstance(data, dict) else None
                    if doc_type != EBA_DORA_REPORT_PACKAGE_DOC_TYPE:
                        issues.append(
                            RawIssue(
                                rule_id="EBA-PKG-01",
                                severity="error",
                                table="META-INF/reportPackage.json",
                                column="documentInfo.documentType",
                                value=str(doc_type or ""),
                                message=(
                                    f"META-INF/reportPackage.json documentType is '{doc_type}' "
                                    f"(expected '{EBA_DORA_REPORT_PACKAGE_DOC_TYPE}')."
                                ),
                                hint=f"Set documentInfo.documentType to '{EBA_DORA_REPORT_PACKAGE_DOC_TYPE}'.",
                            )
                        )
                except json.JSONDecodeError as exc:
                    issues.append(
                        RawIssue(
                            rule_id="EBA-PKG-01",
                            severity="error",
                            table="META-INF/reportPackage.json",
                            message=f"META-INF/reportPackage.json is not valid JSON: {exc}.",
                        )
                    )
            continue

        # 2. reports/report.json
        if lower == "reports/report.json":
            has_report_json = True
            if norm != "reports/report.json":
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-02",
                        severity="error",
                        table=norm,
                        message=f"Exact case 'reports/report.json' required, found '{norm}'.",
                    )
                )
            text = _decode_utf8_no_bom(raw_bytes, norm, issues)
            if text is not None:
                try:
                    data = json.loads(text)
                    doc_info = data.get("documentInfo") if isinstance(data, dict) else None
                    doc_type = doc_info.get("documentType") if isinstance(doc_info, dict) else None
                    extends = doc_info.get("extends") if isinstance(doc_info, dict) else None
                    if doc_type != EBA_DORA_XBRL_CSV_DOC_TYPE:
                        issues.append(
                            RawIssue(
                                rule_id="EBA-PKG-02",
                                severity="error",
                                table="reports/report.json",
                                column="documentInfo.documentType",
                                value=str(doc_type or ""),
                                message=(
                                    f"reports/report.json documentType is '{doc_type}' "
                                    f"(expected '{EBA_DORA_XBRL_CSV_DOC_TYPE}')."
                                ),
                            )
                        )
                    if not isinstance(extends, list) or EBA_DORA_4_0_EXTENDS_URL not in extends:
                        https_variant = EBA_DORA_4_0_EXTENDS_URL.replace("http://", "https://", 1)
                        hint = (
                            f"Use official http:// URI '{EBA_DORA_4_0_EXTENDS_URL}' (EBA taxonomy identifier uses http://, not https://)."
                            if isinstance(extends, list) and https_variant in extends
                            else f"Include '{EBA_DORA_4_0_EXTENDS_URL}' in documentInfo.extends."
                        )
                        issues.append(
                            RawIssue(
                                rule_id="EBA-PKG-02",
                                severity="error",
                                table="reports/report.json",
                                column="documentInfo.extends",
                                value=str(extends or ""),
                                message=f"reports/report.json missing EBA DORA 4.0 taxonomy URI '{EBA_DORA_4_0_EXTENDS_URL}'.",
                                hint=hint,
                            )
                        )
                except json.JSONDecodeError as exc:
                    issues.append(
                        RawIssue(
                            rule_id="EBA-PKG-02",
                            severity="error",
                            table="reports/report.json",
                            message=f"reports/report.json is not valid JSON: {exc}.",
                        )
                    )
            continue

        # 3. reports/parameters.csv
        if lower == "reports/parameters.csv":
            has_parameters_csv = True
            if norm != "reports/parameters.csv":
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-03",
                        severity="error",
                        table=norm,
                        message=f"Exact case 'reports/parameters.csv' required, found '{norm}'.",
                    )
                )
            text = _decode_utf8_no_bom(raw_bytes, norm, issues, check_crlf=True)
            if text is not None:
                headers, rows = _parse_csv_rows(text)
                if headers[:2] != ["name", "value"]:
                    issues.append(
                        RawIssue(
                            rule_id="EBA-PKG-03",
                            severity="error",
                            table="parameters.csv",
                            message=f"parameters.csv must have header 'name,value', found '{','.join(headers)}'.",
                        )
                    )
                for row in rows:
                    key = (row.get("name") or row.get("NAME") or "").strip()
                    val = (row.get("value") or row.get("VALUE") or "").strip()
                    if not key:
                        continue
                    meta.raw_params[key] = val
                    if key == "entityID":
                        meta.entity_id_raw = val
                        m = ENTITY_ID_RE.match(val)
                        if m:
                            meta.entity_lei = m.group(1)
                            meta.scope = m.group(2)
                        else:
                            # Extract best-effort LEI portion for Error 714 diagnostics
                            cleaned = re.sub(r"^rs:", "", val, flags=re.IGNORECASE)
                            cleaned = re.sub(r"\.(IND|CON)$", "", cleaned, flags=re.IGNORECASE)
                            meta.entity_lei = cleaned
                    elif key == "refPeriod":
                        meta.ref_period = val
                    elif key == "baseCurrency":
                        meta.base_currency_raw = val
                        meta.base_currency = re.sub(r"^iso4217:", "", val, flags=re.IGNORECASE).upper()
                    elif key == "decimalsInteger":
                        meta.decimals_integer = val
                    elif key == "decimalsMonetary":
                        meta.decimals_monetary = val
            continue

        # 4. reports/FilingIndicators.csv
        if lower == "reports/filingindicators.csv":
            has_filing_indicators_csv = True
            if norm != "reports/FilingIndicators.csv":
                issues.append(
                    RawIssue(
                        rule_id="EBA-ERR-808",
                        severity="error",
                        table=norm,
                        message=f"Exact case 'reports/FilingIndicators.csv' required, found '{norm}'.",
                    )
                )
            text = _decode_utf8_no_bom(raw_bytes, norm, issues, check_crlf=True)
            if text is not None:
                headers, rows = _parse_csv_rows(text)
                if headers[:2] != ["templateID", "reported"]:
                    issues.append(
                        RawIssue(
                            rule_id="EBA-ERR-808",
                            severity="error",
                            table="FilingIndicators.csv",
                            message=f"FilingIndicators.csv must have header 'templateID,reported', found '{','.join(headers)}'.",
                        )
                    )
                for row_idx, row in enumerate(rows, start=1):
                    tid = (row.get("templateID") or row.get("templateId") or "").strip()
                    rep = (row.get("reported") or "").strip()
                    if not tid:
                        continue
                    if tid in filing_indicators:
                        issues.append(
                            RawIssue(
                                rule_id="EBA-ERR-808",
                                severity="error",
                                table="FilingIndicators.csv",
                                row=row_idx,
                                column="templateID",
                                value=tid,
                                message=f"Duplicate templateID '{tid}' in FilingIndicators.csv.",
                            )
                        )
                    filing_indicators[tid] = rep
            continue

        # 5. reports/b_XX.XX.csv data tables
        if lower.startswith("reports/") and lower.endswith(".csv"):
            table_id = match_table_id(norm)
            if table_id is None:
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-EXTRA",
                        severity="warning",
                        table=norm,
                        message=f"Unrecognized CSV file '{norm}' in reports/ directory.",
                    )
                )
                continue

            table_def = TABLE_BY_ID[table_id]
            expected_path = f"reports/{table_def.file_name}"
            if norm != expected_path:
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-CASE",
                        severity="error",
                        table=table_id,
                        message=f"Table filename must be canonical lowercase '{expected_path}', found '{norm}'.",
                    )
                )

            present_table_files.add(table_id)
            text = _decode_utf8_no_bom(raw_bytes, norm, issues, check_crlf=True)
            if text is None:
                continue

            headers, raw_rows = _parse_csv_rows(text)
            expected_cols = [c.code for c in table_def.columns]
            lower_to_actual: dict[str, str] = {}
            for h in headers:
                lower_to_actual[h.lower()] = h

            for col_code in expected_cols:
                if col_code not in headers:
                    if col_code in lower_to_actual:
                        issues.append(
                            RawIssue(
                                rule_id="EBA-CSV-HDR",
                                severity="error",
                                table=table_id,
                                column=col_code,
                                value=lower_to_actual[col_code],
                                message=f"CSV header in {table_def.file_name} must be lowercase '{col_code}', found '{lower_to_actual[col_code]}'.",
                            )
                        )
                    else:
                        issues.append(
                            RawIssue(
                                rule_id="EBA-CSV-HDR",
                                severity="error",
                                table=table_id,
                                column=col_code,
                                message=f"Missing required column header '{col_code}' in {table_def.file_name}.",
                            )
                        )

            expected_set = set(expected_cols)
            for h in headers:
                if h.lower() not in expected_set:
                    issues.append(
                        RawIssue(
                            rule_id="EBA-CSV-HDR-EXTRA",
                            severity="warning",
                            table=table_id,
                            column=h,
                            message=f"Unexpected extra column '{h}' in {table_def.file_name}.",
                        )
                    )

            normalized_rows: list[dict[str, str]] = []
            for raw_row in raw_rows:
                clean_row: dict[str, str] = {}
                for col_code in expected_cols:
                    actual_hdr = lower_to_actual.get(col_code, col_code)
                    clean_row[col_code] = raw_row.get(actual_hdr, "").strip()
                normalized_rows.append(clean_row)
            tables[table_id] = normalized_rows

    # Infer country from b_01.01 if present
    if tables["b_01.01"]:
        c0030 = tables["b_01.01"][0].get("c0030", "")
        if c0030.startswith("eba_GA:") and len(c0030) == 9:
            meta.country = c0030[7:].upper()

    # Check missing required package control files
    if not has_report_package_json:
        issues.append(
            RawIssue(
                rule_id="EBA-PKG-01",
                severity="error",
                table="META-INF/reportPackage.json",
                message="Package is missing mandatory META-INF/reportPackage.json.",
                hint=f"Add META-INF/reportPackage.json with documentType '{EBA_DORA_REPORT_PACKAGE_DOC_TYPE}'.",
            )
        )
    if not has_report_json:
        issues.append(
            RawIssue(
                rule_id="EBA-PKG-02",
                severity="error",
                table="reports/report.json",
                message="Package is missing mandatory reports/report.json.",
                hint=f"Add reports/report.json extending '{EBA_DORA_4_0_EXTENDS_URL}'.",
            )
        )
    if not has_parameters_csv:
        issues.append(
            RawIssue(
                rule_id="EBA-PKG-03",
                severity="error",
                table="reports/parameters.csv",
                message="Package is missing mandatory reports/parameters.csv.",
                hint="Include name,value rows for entityID, refPeriod, baseCurrency, decimalsInteger, decimalsMonetary.",
            )
        )
    if not has_filing_indicators_csv:
        issues.append(
            RawIssue(
                rule_id="EBA-ERR-808",
                severity="error",
                table="reports/FilingIndicators.csv",
                message="Package is missing mandatory reports/FilingIndicators.csv (causes EBA Error 808).",
                hint="Include templateID,reported for B_01.01 through B_99.01.",
            )
        )

    return LoadedPackage(
        source_path=source_path,
        source_kind=source_kind,
        root_folder=root_folder,
        file_count=len(members),
        meta=meta,
        tables=tables,
        present_table_files=present_table_files,
        filing_indicators=filing_indicators,
        has_report_package_json=has_report_package_json,
        has_report_json=has_report_json,
        has_parameters_csv=has_parameters_csv,
        has_filing_indicators_csv=has_filing_indicators_csv,
        load_issues=issues,
    )


def load_package_bytes(zip_bytes: bytes, source_label: str = "<memory>.zip") -> LoadedPackage:
    """Load an EBA DPM 4.0 xBRL-CSV report package directly from in-memory ZIP bytes."""
    issues: list[RawIssue] = []
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes), "r")
    except zipfile.BadZipFile as exc:
        issues.append(
            RawIssue(
                rule_id="EBA-PKG-ZIP",
                severity="error",
                table="package",
                message=f"Archive is not a valid ZIP file: {exc}.",
            )
        )
        return LoadedPackage(
            source_path=source_label,
            source_kind="zip",
            root_folder="",
            file_count=0,
            meta=PackageMeta(),
            tables={tid: [] for tid in ALL_TABLE_IDS},
            present_table_files=set(),
            filing_indicators={},
            load_issues=issues,
        )

    with zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            issues.append(
                RawIssue(
                    rule_id="EBA-PKG-ZIP",
                    severity="error",
                    table=bad_member,
                    message=f"ZIP CRC-32 corruption detected in member '{bad_member}'.",
                )
            )

        raw_infos = [info for info in zf.infolist() if not info.is_dir()]
        filtered_infos: list[zipfile.ZipInfo] = []
        saw_macos = False
        for info in raw_infos:
            norm = info.filename.replace("\\", "/")
            if norm.startswith("__MACOSX/") or norm.endswith("/.DS_Store") or norm == ".DS_Store":
                saw_macos = True
                continue
            if _is_unsafe_relpath(norm):
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-PATH",
                        severity="error",
                        table=norm,
                        message=f"Unsafe path traversal entry '{norm}' rejected in ZIP archive.",
                    )
                )
                continue
            filtered_infos.append(info)

        if saw_macos:
            issues.append(
                RawIssue(
                    rule_id="EBA-PKG-MACOS",
                    severity="warning",
                    table="package",
                    message="Archive contains macOS metadata (__MACOSX / .DS_Store), which may be rejected by NCA portals.",
                    hint="Re-package without Finder metadata or export via https://doraroi.cuhuuhoang.com.",
                )
            )

        # Verify XBRL Report Packages 1.0 single top-level root folder requirement
        roots: set[str] = set()
        has_loose_root_file = False
        for info in filtered_infos:
            norm = info.filename.replace("\\", "/")
            parts = norm.split("/")
            if len(parts) < 2:
                has_loose_root_file = True
            else:
                roots.add(parts[0])

        root_folder = ""
        strip_prefix = ""
        if not filtered_infos:
            issues.append(
                RawIssue(
                    rule_id="EBA-PKG-ZIP",
                    severity="error",
                    table="package",
                    message="ZIP archive contains no files.",
                )
            )
        elif has_loose_root_file or len(roots) != 1 or next(iter(roots)).lower() in {"meta-inf", "reports"}:
            # Check if ZIP put META-INF/ and/or reports/ directly at top level (common mistake!)
            if any(r.lower() in {"meta-inf", "reports"} for r in roots):
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-ROOT",
                        severity="error",
                        table="package",
                        message=(
                            "ZIP archive lacks a single top-level root folder "
                            "(META-INF/ or reports/ is placed directly at ZIP root)."
                        ),
                        hint="Wrap META-INF/ and reports/ inside a single root folder named <LEI>.<IND|CON>_<CC>_DORA010100_DORA_<YYYY-MM-DD>_<TS>/.",
                    )
                )
            else:
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-ROOT",
                        severity="error",
                        table="package",
                        message=f"XBRL Report Package 1.0 requires exactly 1 top-level root folder (found {sorted(roots) or ['<loose files>']}).",
                    )
                )
        else:
            root_folder = next(iter(roots))
            strip_prefix = f"{root_folder}/"

        members: list[tuple[str, bytes]] = []
        total_bytes = 0
        for info in filtered_infos:
            norm = info.filename.replace("\\", "/")
            if info.file_size > MAX_MEMBER_BYTES:
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-SIZE",
                        severity="error",
                        table=norm,
                        message=f"Member '{norm}' exceeds maximum safe size ({MAX_MEMBER_BYTES // (1024 * 1024)} MiB).",
                    )
                )
                continue
            total_bytes += info.file_size
            if total_bytes > MAX_TOTAL_BYTES:
                issues.append(
                    RawIssue(
                        rule_id="EBA-PKG-SIZE",
                        severity="error",
                        table="package",
                        message=f"Total uncompressed archive size exceeds {MAX_TOTAL_BYTES // (1024 * 1024)} MiB safety limit.",
                    )
                )
                break
            rel = norm[len(strip_prefix) :] if strip_prefix and norm.startswith(strip_prefix) else norm
            members.append((rel, zf.read(info.filename)))

    return _process_members(
        members=members,
        source_path=source_label,
        source_kind="zip",
        root_folder=root_folder,
        initial_issues=issues,
    )


def load_package_dir(dir_path: Path) -> LoadedPackage:
    """Load an unpacked EBA DPM 4.0 xBRL-CSV directory (pointing either to package root or its parent)."""
    issues: list[RawIssue] = []
    target = dir_path

    # Allow pointing either at the package root (contains META-INF/ or reports/)
    # OR at a wrapper directory containing a single package root folder.
    entries = [p for p in target.iterdir() if p.name not in {".DS_Store", "__MACOSX"}]
    child_names_lower = {p.name.lower() for p in entries}
    if "meta-inf" not in child_names_lower and "reports" not in child_names_lower:
        subdirs = [p for p in entries if p.is_dir()]
        if len(subdirs) == 1:
            target = subdirs[0]

    root_folder = target.name
    members: list[tuple[str, bytes]] = []
    total_bytes = 0

    for file_path in sorted(target.rglob("*")):
        if not file_path.is_file():
            continue
        rel_parts = file_path.relative_to(target).parts
        if any(p in {".DS_Store", "__MACOSX"} for p in rel_parts):
            issues.append(
                RawIssue(
                    rule_id="EBA-PKG-MACOS",
                    severity="warning",
                    table="/".join(rel_parts),
                    message="Directory contains macOS metadata (.DS_Store / __MACOSX).",
                )
            )
            continue
        size = file_path.stat().st_size
        if size > MAX_MEMBER_BYTES:
            issues.append(
                RawIssue(
                    rule_id="EBA-PKG-SIZE",
                    severity="error",
                    table="/".join(rel_parts),
                    message=f"File '{'/'.join(rel_parts)}' exceeds safe size limit.",
                )
            )
            continue
        total_bytes += size
        if total_bytes > MAX_TOTAL_BYTES:
            issues.append(
                RawIssue(
                    rule_id="EBA-PKG-SIZE",
                    severity="error",
                    table="package",
                    message="Total directory size exceeds safe size limit.",
                )
            )
            break
        members.append(("/".join(rel_parts), file_path.read_bytes()))

    return _process_members(
        members=members,
        source_path=str(dir_path),
        source_kind="dir",
        root_folder=root_folder,
        initial_issues=issues,
    )


def load_package(path: str | Path) -> LoadedPackage:
    """Load an EBA DPM 4.0 xBRL-CSV package from a `.zip` file or unpacked directory."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Path does not exist: {p}")
    if p.is_dir():
        return load_package_dir(p)
    if p.is_file():
        return load_package_bytes(p.read_bytes(), source_label=str(p))
    raise ValueError(f"Unsupported path type: {p}")
