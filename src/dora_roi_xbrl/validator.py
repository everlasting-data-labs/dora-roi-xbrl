"""Pre-Submission EBA DPM 4.0 DORA Register of Information (RoI) Validator.

Implements full structural, datatype, ISO 17442 LEI MOD 97-10, ISO 3166/4217/8601,
EBA closed-list prefix, Error 714 (entityID match), Error 807 (cross-table foreign keys),
Error 808 (FilingIndicators), and conditional business rules VR_01..VR_12
for Commission Implementing Regulation (EU) 2024/2956.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .lei import validate_lei
from .loader import ENTITY_ID_RE, LoadedPackage, RawIssue, load_package
from .schema import (
    ALL_TABLE_IDS,
    DORA_TABLES,
    EBA_BOOLEANS,
    EBA_CODE_TYPES,
    EBA_CONTRACT_TYPES,
    EBA_ICT_SERVICES,
    ISO_3166_ALPHA2,
    ISO_4217_CURRENCIES,
    TABLE_BY_ID,
    TABLE_BY_TEMPLATE_ID,
    ColumnDef,
)

ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
DECIMAL_RE = re.compile(r"^\d+(\.\d+)?$")
INTEGER_RE = re.compile(r"^\d+$")
SIGNED_INT_RE = re.compile(r"^-?\d+$")
COUNTRY_RE = re.compile(r"^eba_GA:([A-Z]{2})$")
BARE_COUNTRY_RE = re.compile(r"^[A-Za-z]{2}$")
CURRENCY_RE = re.compile(r"^(?:eba_CU|iso4217):([A-Z]{3})$")
BARE_CURRENCY_RE = re.compile(r"^[A-Za-z]{3}$")
PARAM_CURRENCY_RE = re.compile(r"^iso4217:([A-Z]{3})$")
ENTITY_TYPE_RE = re.compile(r"^eba_CT:[A-Za-z0-9_]+$")
CODE_TYPE_RE = re.compile(r"^eba_qCO:[A-Za-z0-9_]+$")
QUALITATIVE_RE = re.compile(r"^eba_ZZ:[A-Za-z0-9_]+$")
EBA_ANY_RE = re.compile(r"^eba_[A-Za-z]+:[A-Za-z0-9_]+$")
EUID_OR_REG_RE = re.compile(r"^[A-Z]{2}[A-Z0-9._-]*\.[A-Z0-9]+|^(DE|FR|LU|NL|IE|BE|AT|ES|IT)[A-Z0-9]{6,14}$", re.IGNORECASE)


def _check_code_type_consistency(
    id_val: str,
    code_type: str,
    table_id: str,
    row_num: int,
    id_col: str,
    type_col: str,
    issues: list[ValidationIssue],
) -> None:
    ident = (id_val or "").strip()
    ctype = (code_type or "").strip()
    if not ident or not ctype:
        return
    lei_check = validate_lei(ident)
    if ctype == "eba_qCO:qx2000":
        if not lei_check.valid and EUID_OR_REG_RE.match(ident):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-QCO-02",
                    severity="error",
                    table=table_id,
                    row=row_num,
                    column=type_col,
                    value=f"{ident} ({ctype})",
                    message=(
                        f"Identifier '{ident}' matches an EUID/CRN/VAT pattern rather than a 20-char LEI, "
                        f"but {type_col} is set to eba_qCO:qx2000 (LEI)."
                    ),
                    hint="Use eba_qCO:qx2001 (EUID), eba_qCO:qx2002 (CRN), or eba_qCO:qx2003 (VAT), or provide an active LEI.",
                )
            )
    elif ctype in {"eba_qCO:qx2001", "eba_qCO:qx2002", "eba_qCO:qx2003"} and lei_check.valid:
        issues.append(
            ValidationIssue(
                rule_id="EBA-QCO-02",
                severity="error",
                table=table_id,
                row=row_num,
                column=type_col,
                value=f"{ident} ({ctype})",
                message=(
                    f"Identifier '{ident}' in {table_id}.{id_col} is a valid ISO 17442 LEI (MOD 97-10), "
                    f"but {type_col} is set to {ctype}."
                ),
                hint="Change code type to eba_qCO:qx2000 (LEI).",
            )
        )


@dataclass(frozen=True)
class ValidationIssue:
    rule_id: str
    severity: str  # "error" | "warning" | "info"
    table: str
    message: str
    row: int | None = None
    column: str | None = None
    value: str | None = None
    hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "ruleId": self.rule_id,
            "severity": self.severity,
            "table": self.table,
            "message": self.message,
        }
        if self.row is not None:
            out["row"] = self.row
        if self.column is not None:
            out["column"] = self.column
        if self.value is not None:
            out["value"] = self.value
        if self.hint is not None:
            out["hint"] = self.hint
        return out


@dataclass(frozen=True)
class TableValidationSummary:
    table_id: str
    template_id: str
    file_name: str
    title: str
    row_count: int
    file_present: bool
    filing_indicator: str
    error_count: int
    warning_count: int
    status: str  # "pass" | "warn" | "fail" | "empty"

    def to_dict(self) -> dict[str, Any]:
        return {
            "tableId": self.table_id,
            "templateId": self.template_id,
            "fileName": self.file_name,
            "title": self.title,
            "rowCount": self.row_count,
            "filePresent": self.file_present,
            "filingIndicator": self.filing_indicator,
            "errorCount": self.error_count,
            "warningCount": self.warning_count,
            "status": self.status,
        }


@dataclass(frozen=True)
class ValidationReport:
    valid: bool
    score: int
    error_count: int
    warning_count: int
    info_count: int
    total_rows: int
    populated_tables: int
    checks_evaluated: int
    source_path: str
    source_kind: str
    root_folder: str
    entity_id: str
    ref_period: str
    base_currency: str
    table_summaries: tuple[TableValidationSummary, ...]
    issues: tuple[ValidationIssue, ...]
    validated_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "score": self.score,
            "errorCount": self.error_count,
            "warningCount": self.warning_count,
            "infoCount": self.info_count,
            "totalRows": self.total_rows,
            "populatedTables": self.populated_tables,
            "checksEvaluated": self.checks_evaluated,
            "package": {
                "sourcePath": self.source_path,
                "sourceKind": self.source_kind,
                "rootFolder": self.root_folder,
                "entityID": self.entity_id,
                "refPeriod": self.ref_period,
                "baseCurrency": self.base_currency,
            },
            "tableSummaries": [s.to_dict() for s in self.table_summaries],
            "issues": [i.to_dict() for i in self.issues],
            "validatedAt": self.validated_at,
        }


def is_valid_iso_date(val: str) -> bool:
    """Validate strict ISO 8601 YYYY-MM-DD calendar date (plus EBA sentinel 9999-12-31)."""
    m = ISO_DATE_RE.match(val)
    if not m:
        return False
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if year == 9999 and month == 12 and day == 31:
        return True
    if year < 1900 or year > 2199:
        return False
    try:
        dt.date(year, month, day)
    except ValueError:
        return False
    return True


def _validate_cell_type(
    col: ColumnDef,
    raw_val: str,
    table_id: str,
    row_index: int,
    issues: list[ValidationIssue],
) -> None:
    val = (raw_val or "").strip()
    if not val:
        return

    ctype = col.col_type
    if ctype == "lei":
        res = validate_lei(val)
        if not res.valid:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-LEI-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Invalid LEI in {table_id}.{col.code}: {res.reason}.",
                    hint="Provide a valid 20-character ISO 17442 LEI passing MOD 97-10 checksum.",
                )
            )
        elif val != val.upper():
            issues.append(
                ValidationIssue(
                    rule_id="EBA-LEI-02",
                    severity="warning",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"LEI should be uppercase in {table_id}.{col.code}.",
                    hint=f"Normalize to '{res.normalized}'.",
                )
            )

    elif ctype == "date":
        if not is_valid_iso_date(val):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-DATE-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Invalid date format '{val}' in {table_id}.{col.code}.",
                    hint="Use strict ISO 8601 YYYY-MM-DD (or 9999-12-31 for indefinite active entries).",
                )
            )

    elif ctype == "decimal":
        if not DECIMAL_RE.match(val):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-NUM-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Invalid non-negative decimal '{val}' in {table_id}.{col.code}.",
                    hint="Use plain digits with optional dot decimal (e.g. 420000 or 12500.50); no commas or symbols.",
                )
            )

    elif ctype == "integer":
        if not INTEGER_RE.match(val):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-INT-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Invalid non-negative integer '{val}' in {table_id}.{col.code}.",
                    hint="Enter a whole non-negative integer (e.g. 60, 90, 1).",
                )
            )

    elif ctype == "country":
        if val == "eba_GA:qx2007":
            return  # Official EBA "Not applicable"
        m = COUNTRY_RE.match(val)
        if not m:
            bare = val.upper() if BARE_COUNTRY_RE.match(val) else None
            hint = (
                f"Replace '{val}' with 'eba_GA:{bare}'."
                if bare and bare in ISO_3166_ALPHA2
                else "Example: eba_GA:DE, eba_GA:LU, eba_GA:NL."
            )
            issues.append(
                ValidationIssue(
                    rule_id="EBA-GA-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Country '{val}' must use EBA DPM prefix eba_GA:<ISO-3166-1-alpha-2>.",
                    hint=hint,
                )
            )
        elif m.group(1) not in ISO_3166_ALPHA2:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-GA-02",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Unknown ISO 3166-1 alpha-2 country code '{m.group(1)}' in {table_id}.{col.code}.",
                    hint="Use a valid 2-letter ISO country code prefixed with eba_GA:.",
                )
            )

    elif ctype == "currency":
        m = CURRENCY_RE.match(val)
        if not m:
            bare = val.upper() if BARE_CURRENCY_RE.match(val) else None
            hint = (
                f"Replace '{val}' with 'eba_CU:{bare}'."
                if bare and bare in ISO_4217_CURRENCIES
                else "Example: eba_CU:EUR or eba_CU:USD."
            )
            issues.append(
                ValidationIssue(
                    rule_id="EBA-CU-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Currency '{val}' must use EBA currency prefix eba_CU:<ISO-4217> (or iso4217:<ISO-4217>).",
                    hint=hint,
                )
            )
        elif m.group(1) not in ISO_4217_CURRENCIES:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-CU-02",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Unknown ISO 4217 currency code '{m.group(1)}' in {table_id}.{col.code}.",
                    hint="Use a valid ISO 4217 3-letter code such as eba_CU:EUR, eba_CU:USD, eba_CU:GBP, eba_CU:CHF.",
                )
            )

    elif ctype == "entityType":
        if not ENTITY_TYPE_RE.match(val):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-CT-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Entity type '{val}' must use EBA taxonomy prefix eba_CT:*.",
                    hint="Examples: eba_CT:x12 (Credit institution), eba_CT:x14 (EMI), eba_CT:x16 (CASP), eba_CT:x212 (Legal person).",
                )
            )

    elif ctype == "contractType":
        if val not in EBA_CONTRACT_TYPES:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-CO-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Invalid contract type '{val}' in {table_id}.{col.code}.",
                    hint="Allowed values: eba_CO:x1 (Standalone), eba_CO:x2 (Overarching), eba_CO:x3 (Subsequent/Associated).",
                )
            )

    elif ctype == "codeType":
        if val not in EBA_CODE_TYPES and not CODE_TYPE_RE.match(val):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-QCO-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Invalid identifier code type '{val}' in {table_id}.{col.code}.",
                    hint="Examples: eba_qCO:qx2000 (LEI), eba_qCO:qx2001 (EUID), eba_qCO:qx2002 (CRN), eba_qCO:qx2003 (VAT).",
                )
            )

    elif ctype == "ictService":
        if val not in EBA_ICT_SERVICES:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-TA-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Invalid ICT service type '{val}' in {table_id}.{col.code}.",
                    hint="Must be one of Annex III codes eba_TA:S01 through eba_TA:S19 (e.g. eba_TA:S17 IaaS, eba_TA:S19 SaaS).",
                )
            )

    elif ctype == "booleanEba":
        if val not in EBA_BOOLEANS:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-BT-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Boolean indicator '{val}' must use EBA closed-list code (not raw Yes/No).",
                    hint="Use eba_BT:x28 (Yes), eba_BT:x29 (No), or eba_BT:x21 (Assessment not performed).",
                )
            )

    elif ctype == "qualitative":
        if not QUALITATIVE_RE.match(val):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-ZZ-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Qualitative rating '{val}' must use EBA taxonomy prefix eba_ZZ:*.",
                    hint="Examples: eba_ZZ:x791 (Low), eba_ZZ:x792 (Medium), eba_ZZ:x793 (High), eba_ZZ:x797 (Full reliance).",
                )
            )

    elif ctype == "ebaAny":
        if not EBA_ANY_RE.match(val):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-ENUM-01",
                    severity="error",
                    table=table_id,
                    row=row_index,
                    column=col.code,
                    value=val,
                    message=f"Enumerated code '{val}' must use an EBA taxonomy prefix (eba_<domain>:<code>).",
                    hint="Example: eba_CO:x1, eba_CO:x4, eba_ZZ:x791.",
                )
            )


def _convert_raw_issue(raw: RawIssue) -> ValidationIssue:
    return ValidationIssue(
        rule_id=raw.rule_id,
        severity=raw.severity,
        table=raw.table,
        row=raw.row,
        column=raw.column,
        value=raw.value,
        message=raw.message,
        hint=raw.hint,
    )


def validate_package(pkg: LoadedPackage) -> ValidationReport:
    """Execute full EBA DPM 4.0 DORA RoI Pre-Submission Validation on a loaded package."""
    issues: list[ValidationIssue] = [_convert_raw_issue(i) for i in pkg.load_issues]
    checks_evaluated = len(pkg.load_issues) + 4  # archive + manifests

    # Short-circuit noisy cascade errors if archive itself is unreadable/empty
    if pkg.file_count == 0 and any(i.rule_id == "EBA-PKG-ZIP" for i in issues):
        summaries = tuple(
            TableValidationSummary(
                table_id=tdef.id,
                template_id=tdef.template_id,
                file_name=tdef.file_name,
                title=tdef.title,
                row_count=0,
                file_present=False,
                filing_indicator="missing",
                error_count=0,
                warning_count=0,
                status="empty",
            )
            for tdef in DORA_TABLES
        )
        error_count = sum(1 for i in issues if i.severity == "error")
        warning_count = sum(1 for i in issues if i.severity == "warning")
        return ValidationReport(
            valid=False,
            score=0,
            error_count=error_count,
            warning_count=warning_count,
            info_count=0,
            total_rows=0,
            populated_tables=0,
            checks_evaluated=checks_evaluated,
            source_path=pkg.source_path,
            source_kind=pkg.source_kind,
            root_folder=pkg.root_folder,
            entity_id="",
            ref_period="",
            base_currency="",
            table_summaries=summaries,
            issues=tuple(issues),
            validated_at=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )

    meta = pkg.meta
    tables = pkg.tables

    # 1. Validate parameters.csv metadata (Error 714 & parameter rules)
    if pkg.has_parameters_csv:
        checks_evaluated += 6
        if not meta.entity_id_raw:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-ERR-714",
                    severity="error",
                    table="parameters.csv",
                    column="entityID",
                    message="parameters.csv is missing required 'entityID' parameter.",
                    hint="Add row 'entityID,rs:<20-char-LEI>.IND' (or .CON) matching B_01.01.c0010.",
                )
            )
        else:
            m_eid = ENTITY_ID_RE.match(meta.entity_id_raw)
            if not m_eid:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-ERR-714",
                        severity="error",
                        table="parameters.csv",
                        column="entityID",
                        value=meta.entity_id_raw,
                        message=f"parameters.csv entityID '{meta.entity_id_raw}' must match 'rs:<20-char-LEI>.<IND|CON>'.",
                        hint="Example: rs:529900N0RD1CPAY00144.CON",
                    )
                )
            else:
                lei_res = validate_lei(m_eid.group(1))
                if not lei_res.valid:
                    issues.append(
                        ValidationIssue(
                            rule_id="EBA-ERR-714",
                            severity="error",
                            table="parameters.csv",
                            column="entityID",
                            value=meta.entity_id_raw,
                            message=f"parameters.csv entityID LEI is invalid: {lei_res.reason}.",
                            hint="Set a valid 20-char ISO 17442 LEI matching B_01.01.c0010 to avoid NCA Error 714.",
                        )
                    )
                elif m_eid.group(1) != m_eid.group(1).upper():
                    issues.append(
                        ValidationIssue(
                            rule_id="EBA-ERR-714",
                            severity="error",
                            table="parameters.csv",
                            column="entityID",
                            value=meta.entity_id_raw,
                            message="parameters.csv entityID LEI must be uppercase.",
                        )
                    )

        if not meta.ref_period or not is_valid_iso_date(meta.ref_period):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-PARAM-03",
                    severity="error",
                    table="parameters.csv",
                    column="refPeriod",
                    value=meta.ref_period,
                    message=f"Invalid or missing refPeriod '{meta.ref_period}'.",
                    hint="For the 2027 EU NCA filing window, use ISO date '2026-12-31'.",
                )
            )

        m_cur = PARAM_CURRENCY_RE.match(meta.base_currency_raw)
        if not m_cur:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-PARAM-04",
                    severity="error",
                    table="parameters.csv",
                    column="baseCurrency",
                    value=meta.base_currency_raw,
                    message=f"Invalid or missing baseCurrency '{meta.base_currency_raw}' (expected 'iso4217:<ISO-4217>').",
                    hint="Example: iso4217:EUR",
                )
            )
        elif m_cur.group(1) not in ISO_4217_CURRENCIES:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-PARAM-04",
                    severity="error",
                    table="parameters.csv",
                    column="baseCurrency",
                    value=meta.base_currency_raw,
                    message=f"Unknown ISO 4217 currency '{m_cur.group(1)}' in parameters.csv baseCurrency.",
                )
            )

        if meta.decimals_integer and not SIGNED_INT_RE.match(meta.decimals_integer):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-PARAM-05",
                    severity="error",
                    table="parameters.csv",
                    column="decimalsInteger",
                    value=meta.decimals_integer,
                    message=f"Invalid decimalsInteger '{meta.decimals_integer}' (must be an integer, typically 0).",
                )
            )
        if meta.decimals_monetary and not SIGNED_INT_RE.match(meta.decimals_monetary):
            issues.append(
                ValidationIssue(
                    rule_id="EBA-PARAM-05",
                    severity="error",
                    table="parameters.csv",
                    column="decimalsMonetary",
                    value=meta.decimals_monetary,
                    message=f"Invalid decimalsMonetary '{meta.decimals_monetary}' (must be an integer, typically -3 or 0).",
                )
            )

    # 2. Validate FilingIndicators.csv (EBA Error 808)
    if pkg.has_filing_indicators_csv:
        for tid_raw, rep_val in pkg.filing_indicators.items():
            checks_evaluated += 1
            if tid_raw not in TABLE_BY_TEMPLATE_ID:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-ERR-808",
                        severity="error",
                        table="FilingIndicators.csv",
                        column="templateID",
                        value=tid_raw,
                        message=f"Unknown templateID '{tid_raw}' in FilingIndicators.csv.",
                        hint="Valid DORA templateIDs are uppercase B_01.01 through B_99.01.",
                    )
                )
            if rep_val not in {"true", "false"}:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-ERR-808",
                        severity="error",
                        table="FilingIndicators.csv",
                        column="reported",
                        value=rep_val,
                        message=f"FilingIndicators.csv reported flag for '{tid_raw}' must be lowercase 'true' or 'false', got '{rep_val}'.",
                    )
                )

        for tdef in DORA_TABLES:
            checks_evaluated += 2
            fi_val = pkg.filing_indicators.get(tdef.template_id)
            row_count = len(tables[tdef.id])
            file_present = tdef.id in pkg.present_table_files

            if fi_val is None:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-ERR-808",
                        severity="error",
                        table="FilingIndicators.csv",
                        column="templateID",
                        value=tdef.template_id,
                        message=f"Missing FilingIndicators.csv entry for template '{tdef.template_id}' (causes EBA Error 808).",
                        hint=f"Add row '{tdef.template_id},true' to reports/FilingIndicators.csv.",
                    )
                )
            elif fi_val == "false":
                if tdef.mandatory_table:
                    issues.append(
                        ValidationIssue(
                            rule_id="EBA-ERR-808",
                            severity="error",
                            table="FilingIndicators.csv",
                            column="reported",
                            value=f"{tdef.template_id}=false",
                            message=f"Mandatory template '{tdef.template_id}' is marked reported='false' in FilingIndicators.csv.",
                            hint=f"Set '{tdef.template_id},true' and populate reports/{tdef.file_name}.",
                        )
                    )
                elif row_count > 0:
                    issues.append(
                        ValidationIssue(
                            rule_id="EBA-ERR-808",
                            severity="error",
                            table="FilingIndicators.csv",
                            column="reported",
                            value=f"{tdef.template_id}=false",
                            message=(
                                f"Template '{tdef.template_id}' is marked reported='false' in FilingIndicators.csv "
                                f"but reports/{tdef.file_name} contains {row_count} data row(s)."
                            ),
                            hint=f"Set '{tdef.template_id},true' in FilingIndicators.csv.",
                        )
                    )
            elif fi_val == "true" and not file_present:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-ERR-808",
                        severity="error",
                        table=tdef.id,
                        message=(
                            f"Template '{tdef.template_id}' is marked reported='true' in FilingIndicators.csv "
                            f"but reports/{tdef.file_name} is missing from the package."
                        ),
                        hint=f"Include reports/{tdef.file_name} (at minimum with canonical header row).",
                    )
                )

    # 3. Primary key indexes & per-table mandatory/datatype/PK checks
    pk_sets: dict[str, set[str]] = {}

    for tdef in DORA_TABLES:
        rows = tables[tdef.id]
        checks_evaluated += 1

        if tdef.mandatory_table and len(rows) == 0:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-TBL-01",
                    severity="error",
                    table=tdef.id,
                    message=f"Mandatory template {tdef.template_id} ({tdef.title}) has 0 rows.",
                    hint=f"Populate at least 1 valid row in reports/{tdef.file_name}.",
                )
            )

        if tdef.id == "b_01.03" and len(rows) == 0:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-WARN-B0103",
                    severity="warning",
                    table="b_01.03",
                    message=(
                        "Optional template B_01.03 (List of Branches) has 0 rows "
                        "(expected non-blocking soft-warning for single-entity firms without cross-border branches)."
                    ),
                    hint=(
                        "Matches BaFin/EBA DPM 4.0 Errata 5 guidance: keep B_01.03=true in FilingIndicators.csv "
                        "with header-only b_01.03.csv if no branches exist."
                    ),
                )
            )

        if tdef.id == "b_01.01" and len(rows) > 1:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-001",
                    severity="error",
                    table="b_01.01",
                    message=f"Template B_01.01 must contain exactly 1 row (entity maintaining register), found {len(rows)}.",
                )
            )

        pk_col = next((c for c in tdef.columns if c.primary_key), None)
        seen_keys: set[str] = set()
        if pk_col is not None:
            pk_sets[f"{tdef.id}.{pk_col.code}"] = seen_keys

        for row_num, row in enumerate(rows, start=1):
            for col in tdef.columns:
                checks_evaluated += 1
                val = (row.get(col.code) or "").strip()

                if col.required and not val:
                    if col.primary_key:
                        issues.append(
                            ValidationIssue(
                                rule_id="EBA-ERR-805",
                                severity="error",
                                table=tdef.id,
                                row=row_num,
                                column=col.code,
                                message=(
                                    f"EBA Error 805: Blank primary key column {tdef.template_id}.{col.code} ({col.label}). "
                                    "Empty open-table keys cause NCA ingestion rejection and cascading Error 807 failures."
                                ),
                                hint=f"Populate unique key (e.g. {col.example})." if col.example else None,
                            )
                        )
                    else:
                        issues.append(
                            ValidationIssue(
                                rule_id="EBA-REQ-01",
                                severity="error",
                                table=tdef.id,
                                row=row_num,
                                column=col.code,
                                message=f"Missing mandatory field {tdef.template_id}.{col.code} ({col.label}).",
                                hint=f"Example: {col.example}" if col.example else None,
                            )
                        )
                    continue

                if val:
                    _validate_cell_type(col, val, tdef.id, row_num, issues)
                    if col.primary_key:
                        if val in seen_keys:
                            issues.append(
                                ValidationIssue(
                                    rule_id="EBA-PK-01",
                                    severity="error",
                                    table=tdef.id,
                                    row=row_num,
                                    column=col.code,
                                    value=val,
                                    message=f"Duplicate primary key '{val}' in {tdef.template_id}.{col.code}.",
                                    hint="Each row in this master table must have a unique primary key.",
                                )
                            )
                        else:
                            seen_keys.add(val)

    # 4. Generic Cross-Table Foreign Key Integrity Checks (EBA Error 807)
    for tdef in DORA_TABLES:
        rows = tables[tdef.id]
        for col in tdef.columns:
            if col.foreign_key is None:
                continue
            target_table = col.foreign_key.table
            target_col = col.foreign_key.column
            target_set = pk_sets.get(f"{target_table}.{target_col}", set())

            for row_num, row in enumerate(rows, start=1):
                val = (row.get(col.code) or "").strip()
                if not val:
                    continue
                checks_evaluated += 1
                if val not in target_set:
                    issues.append(
                        ValidationIssue(
                            rule_id="EBA-ERR-807",
                            severity="error",
                            table=tdef.id,
                            row=row_num,
                            column=col.code,
                            value=val,
                            message=(
                                f"Broken foreign key in {tdef.template_id}.{col.code}: '{val}' does not exist in "
                                f"{TABLE_BY_ID[target_table].template_id}.{target_col}."
                            ),
                            hint=f"Add '{val}' to {target_table} or correct the reference.",
                        )
                    )

    # 5. Deep EBA Cross-Table & Conditional Business Rules (VR_01 .. VR_12)
    b0101 = tables["b_01.01"]
    b0102 = tables["b_01.02"]
    b0201 = tables["b_02.01"]
    b0202 = tables["b_02.02"]
    b0301 = tables["b_03.01"]
    b0302 = tables["b_03.02"]
    b0401 = tables["b_04.01"]
    b0501 = tables["b_05.01"]
    b0502 = tables["b_05.02"]
    b0601 = tables["b_06.01"]
    b0701 = tables["b_07.01"]

    # Error 714 & VR_01: B_01.01 LEI must match parameters.csv entityID AND exist in B_01.02
    if b0101:
        checks_evaluated += 2
        main_lei = (b0101[0].get("c0010") or "").strip().upper()
        if main_lei and meta.entity_lei and main_lei != meta.entity_lei.strip().upper():
            issues.append(
                ValidationIssue(
                    rule_id="EBA-ERR-714",
                    severity="error",
                    table="b_01.01",
                    row=1,
                    column="c0010",
                    value=main_lei,
                    message=(
                        f"B_01.01.c0010 ({main_lei}) does not match parameters.csv "
                        f"entityID LEI ({meta.entity_lei})."
                    ),
                    hint="Align parameters.csv entityID LEI with B_01.01.c0010 to avoid instant NCA Error 714.",
                )
            )
        entity_leis = pk_sets.get("b_01.02.c0010", set())
        if main_lei and main_lei not in entity_leis:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-01",
                    severity="error",
                    table="b_01.01",
                    row=1,
                    column="c0010",
                    value=main_lei,
                    message=f"Entity maintaining register ({main_lei}) must also appear in B_01.02 (scope of consolidation).",
                )
            )

    # EBA Error 805 entity-scope consistency: IND filing cannot declare multiple entities in B_01.02
    if meta.scope == "IND" and len(b0102) > 1:
        checks_evaluated += 1
        issues.append(
            ValidationIssue(
                rule_id="EBA-ERR-805",
                severity="error",
                table="b_01.02",
                column="c0010",
                value=f"{len(b0102)} entities (scope=IND)",
                message=(
                    f"EBA Error 805: Entity scope inconsistency — parameters.csv declares Individual scope (.IND), "
                    f"but B_01.02 contains {len(b0102)} entities."
                ),
                hint="Switch parameters.csv Scope to .CON (Consolidated) or limit B_01.02 to the single reporting entity.",
            )
        )

    # VR_02: B_01.02 deletion date (c0090) >= integration date (c0080)
    for row_num, r in enumerate(b0102, start=1):
        start = (r.get("c0080") or "").strip()
        end = (r.get("c0090") or "").strip()
        if start and end and is_valid_iso_date(start) and is_valid_iso_date(end) and end < start:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-02",
                    severity="error",
                    table="b_01.02",
                    row=row_num,
                    column="c0090",
                    value=end,
                    message=f"Deletion date ({end}) cannot precede integration date ({start}).",
                )
            )

    # VR_03: B_02.01 subsequent contract (eba_CO:x3) requires overarching ref in c0030
    contract_type_map = {
        (r.get("c0010") or "").strip(): (r.get("c0020") or "").strip()
        for r in b0201
        if (r.get("c0010") or "").strip()
    }
    for row_num, r in enumerate(b0201, start=1):
        ctype = (r.get("c0020") or "").strip()
        overarching = (r.get("c0030") or "").strip()
        checks_evaluated += 1
        if ctype == "eba_CO:x3":
            if not overarching:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-03",
                        severity="error",
                        table="b_02.01",
                        row=row_num,
                        column="c0030",
                        message=f"Subsequent/associated contract '{r.get('c0010', '')}' (eba_CO:x3) requires overarching reference in c0030.",
                    )
                )
            elif contract_type_map.get(overarching) and contract_type_map.get(overarching) != "eba_CO:x2":
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-03B",
                        severity="warning",
                        table="b_02.01",
                        row=row_num,
                        column="c0030",
                        value=overarching,
                        message=f"Referenced overarching contract '{overarching}' is not typed as Overarching (eba_CO:x2).",
                    )
                )

    # VR_04 & VR_05: B_02.02 date order, provider LEI check, conditional data storage fields
    for row_num, r in enumerate(b0202, start=1):
        checks_evaluated += 3
        start = (r.get("c0070") or "").strip()
        end = (r.get("c0080") or "").strip()
        if start and end and is_valid_iso_date(start) and is_valid_iso_date(end) and end < start:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-04",
                    severity="error",
                    table="b_02.02",
                    row=row_num,
                    column="c0080",
                    value=end,
                    message=f"Contract end date ({end}) precedes start date ({start}).",
                )
            )
        if (r.get("c0040") or "").strip() == "eba_qCO:qx2000" and (r.get("c0030") or "").strip():
            check = validate_lei(r["c0030"])
            if not check.valid:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-LEI-03",
                        severity="error",
                        table="b_02.02",
                        row=row_num,
                        column="c0030",
                        value=r["c0030"],
                        message=f"Provider ID marked as LEI (eba_qCO:qx2000) failed ISO 17442 checksum: {check.reason}.",
                    )
                )
        if (r.get("c0140") or "").strip() == "eba_BT:x28":
            if not (r.get("c0150") or "").strip():
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-05A",
                        severity="error",
                        table="b_02.02",
                        row=row_num,
                        column="c0150",
                        message="Data storage = Yes (eba_BT:x28) requires Location of data at rest (c0150).",
                    )
                )
            if not (r.get("c0160") or "").strip():
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-05B",
                        severity="error",
                        table="b_02.02",
                        row=row_num,
                        column="c0160",
                        message="Data storage = Yes (eba_BT:x28) requires Location of data management (c0160).",
                    )
                )
            if not (r.get("c0170") or "").strip():
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-05C",
                        severity="error",
                        table="b_02.02",
                        row=row_num,
                        column="c0170",
                        message="Data storage = Yes (eba_BT:x28) requires Sensitiveness of stored data (c0170).",
                    )
                )

    # VR_06: B_04.01 branch requires c0040 branch code
    for row_num, r in enumerate(b0401, start=1):
        checks_evaluated += 1
        if (r.get("c0030") or "").strip() == "eba_ZZ:x981" and not (r.get("c0040") or "").strip():
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-06",
                    severity="error",
                    table="b_04.01",
                    row=row_num,
                    column="c0040",
                    message="Consuming entity nature is Branch (eba_ZZ:x981), so branch code (c0040) is mandatory.",
                )
            )

    # VR_07: B_05.01 provider LEI MOD-97 & ultimate parent conditional check
    for row_num, r in enumerate(b0501, start=1):
        checks_evaluated += 2
        _check_code_type_consistency(
            r.get("c0010") or "", r.get("c0020") or "", "b_05.01", row_num, "c0010", "c0020", issues
        )
        if (r.get("c0020") or "").strip() == "eba_qCO:qx2000" and (r.get("c0010") or "").strip():
            check = validate_lei(r["c0010"])
            if not check.valid:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-LEI-04",
                        severity="error",
                        table="b_05.01",
                        row=row_num,
                        column="c0010",
                        value=r["c0010"],
                        message=f"ICT Provider LEI '{r['c0010']}' failed ISO 17442 MOD 97-10: {check.reason}.",
                        hint="Verify active provider LEIs via Live GLEIF Lookup at https://doraroi.cuhuuhoang.com/#gleif-section.",
                    )
                )
        parent_id = (r.get("c0110") or "").strip()
        if parent_id:
            parent_type = (r.get("c0120") or "").strip()
            if not parent_type:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-07",
                        severity="error",
                        table="b_05.01",
                        row=row_num,
                        column="c0120",
                        message="Ultimate parent ID (c0110) is set, so its code type (c0120) is mandatory.",
                    )
                )
            elif parent_type == "eba_qCO:qx2000":
                pcheck = validate_lei(parent_id)
                if not pcheck.valid:
                    issues.append(
                        ValidationIssue(
                            rule_id="EBA-LEI-05",
                            severity="error",
                            table="b_05.01",
                            row=row_num,
                            column="c0110",
                            value=parent_id,
                            message=f"Ultimate parent LEI '{parent_id}' failed ISO 17442 checksum: {pcheck.reason}.",
                        )
                    )

    # VR_08: B_05.02 supply chain rank >= 1, subcontractor recipient fields & LEI checks
    rank1_contracts: set[str] = set()
    for row_num, r in enumerate(b0502, start=1):
        checks_evaluated += 2
        rank_raw = (r.get("c0050") or "").strip()
        try:
            rank = int(rank_raw)
        except ValueError:
            rank = 0
        if rank < 1:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-08A",
                    severity="error",
                    table="b_05.02",
                    row=row_num,
                    column="c0050",
                    value=rank_raw,
                    message="Supply chain rank (c0050) must be >= 1 (1 = direct ICT provider, 2+ = subcontractor).",
                )
            )
        elif rank == 1 and (r.get("c0010") or "").strip():
            rank1_contracts.add(r["c0010"].strip())
        elif rank >= 2:
            if not (r.get("c0060") or "").strip() or not (r.get("c0070") or "").strip():
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-08B",
                        severity="error",
                        table="b_05.02",
                        row=row_num,
                        column="c0060",
                        message=f"Subcontractor row at rank {rank} requires recipient ID (c0060) and recipient code type (c0070).",
                    )
                )

        if (r.get("c0040") or "").strip() == "eba_qCO:qx2000" and (r.get("c0030") or "").strip():
            check = validate_lei(r["c0030"])
            if not check.valid:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-LEI-04",
                        severity="error",
                        table="b_05.02",
                        row=row_num,
                        column="c0030",
                        value=r["c0030"],
                        message=f"Supply chain provider LEI '{r['c0030']}' failed ISO 17442 checksum: {check.reason}.",
                    )
                )
        if (r.get("c0070") or "").strip() == "eba_qCO:qx2000" and (r.get("c0060") or "").strip():
            check = validate_lei(r["c0060"])
            if not check.valid:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-LEI-04",
                        severity="error",
                        table="b_05.02",
                        row=row_num,
                        column="c0060",
                        value=r["c0060"],
                        message=f"Supply chain recipient LEI '{r['c0060']}' failed ISO 17442 checksum: {check.reason}.",
                    )
                )

    # B_03.02 signing provider LEI check
    for row_num, r in enumerate(b0302, start=1):
        if (r.get("c0030") or "").strip() == "eba_qCO:qx2000" and (r.get("c0020") or "").strip():
            check = validate_lei(r["c0020"])
            if not check.valid:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-LEI-06",
                        severity="error",
                        table="b_03.02",
                        row=row_num,
                        column="c0020",
                        value=r["c0020"],
                        message=f"Signing provider LEI '{r['c0020']}' failed ISO 17442 checksum: {check.reason}.",
                    )
                )

    # VR_09: B_06.01 Critical/Important Function requires reason in c0060
    critical_functions: set[str] = set()
    for row_num, r in enumerate(b0601, start=1):
        checks_evaluated += 1
        if (r.get("c0050") or "").strip() == "eba_BT:x28":
            fn_id = (r.get("c0010") or "").strip()
            if fn_id:
                critical_functions.add(fn_id)
            if not (r.get("c0060") or "").strip():
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-VR-09",
                        severity="error",
                        table="b_06.01",
                        row=row_num,
                        column="c0060",
                        message=f"Function '{fn_id}' is marked Critical/Important (eba_BT:x28) and requires a reason in c0060.",
                    )
                )

    # VR_10: Every contract in B_02.02 supporting a Critical/Important Function must have B_07.01 assessment
    assessed_contracts = {(r.get("c0010") or "").strip() for r in b0701 if (r.get("c0010") or "").strip()}
    for row_num, r in enumerate(b0202, start=1):
        fn_id = (r.get("c0050") or "").strip()
        ctr = (r.get("c0010") or "").strip()
        checks_evaluated += 1
        if fn_id and fn_id in critical_functions and ctr and ctr not in assessed_contracts:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-10",
                    severity="error",
                    table="b_07.01",
                    row=row_num,
                    column="c0010",
                    value=ctr,
                    message=f"Contract '{ctr}' supports Critical/Important Function '{fn_id}' (B_02.02 row {row_num}) but has no assessment in B_07.01.",
                    hint="Add a resilience/substitutability assessment row in B_07.01 for this contract.",
                )
            )

    # VR_11: B_07.01 non/hardly substitutable requires explanation in c0060 + provider LEI check
    for row_num, r in enumerate(b0701, start=1):
        checks_evaluated += 1
        sub = (r.get("c0050") or "").strip()
        if sub in {"eba_ZZ:x959", "eba_ZZ:x960"} and not (r.get("c0060") or "").strip():
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-11",
                    severity="error",
                    table="b_07.01",
                    row=row_num,
                    column="c0060",
                    message=f"Provider marked '{sub}' (Not/Hardly substitutable) requires explanation in c0060.",
                )
            )
        if (r.get("c0030") or "").strip() == "eba_qCO:qx2000" and (r.get("c0020") or "").strip():
            check = validate_lei(r["c0020"])
            if not check.valid:
                issues.append(
                    ValidationIssue(
                        rule_id="EBA-LEI-04",
                        severity="error",
                        table="b_07.01",
                        row=row_num,
                        column="c0020",
                        value=r["c0020"],
                        message=f"Assessed provider LEI '{r['c0020']}' failed ISO 17442 checksum: {check.reason}.",
                    )
                )

    # VR_12: Completeness warnings across B_02.01 -> B_03.01, B_04.01, B_05.02 rank 1
    signed_receiving = {(r.get("c0010") or "").strip() for r in b0301 if (r.get("c0010") or "").strip()}
    consumed_contracts = {(r.get("c0010") or "").strip() for r in b0401 if (r.get("c0010") or "").strip()}
    b0202_contracts = {(r.get("c0010") or "").strip() for r in b0202 if (r.get("c0010") or "").strip()}

    for row_num, r in enumerate(b0201, start=1):
        ctr = (r.get("c0010") or "").strip()
        if not ctr:
            continue
        checks_evaluated += 3
        if ctr not in signed_receiving:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-12A",
                    severity="warning",
                    table="b_03.01",
                    row=row_num,
                    column="c0010",
                    value=ctr,
                    message=f"Contract '{ctr}' from B_02.01 has no receiving signatory in B_03.01.",
                )
            )
        if ctr not in consumed_contracts:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-12B",
                    severity="warning",
                    table="b_04.01",
                    row=row_num,
                    column="c0010",
                    value=ctr,
                    message=f"Contract '{ctr}' from B_02.01 has no consuming entity in B_04.01.",
                )
            )
        if ctr in b0202_contracts and ctr not in rank1_contracts:
            issues.append(
                ValidationIssue(
                    rule_id="EBA-VR-12C",
                    severity="warning",
                    table="b_05.02",
                    row=row_num,
                    column="c0010",
                    value=ctr,
                    message=f"Contract '{ctr}' has services in B_02.02 but no Rank 1 direct provider row in B_05.02.",
                )
            )

    # Summarize per table
    errors_by_table: dict[str, int] = {}
    warns_by_table: dict[str, int] = {}
    for iss in issues:
        # Map file paths like reports/b_01.01.csv back to b_01.01 for table summary rollup
        bucket = iss.table
        if bucket.startswith("reports/") and bucket.endswith(".csv"):
            stem = bucket[len("reports/") : -4].lower()
            if stem in TABLE_BY_ID:
                bucket = stem
        if iss.severity == "error":
            errors_by_table[bucket] = errors_by_table.get(bucket, 0) + 1
        elif iss.severity == "warning":
            warns_by_table[bucket] = warns_by_table.get(bucket, 0) + 1

    total_rows = 0
    populated_tables = 0
    summaries: list[TableValidationSummary] = []

    for tid in ALL_TABLE_IDS:
        tdef = TABLE_BY_ID[tid]
        rc = len(tables[tid])
        total_rows += rc
        if rc > 0:
            populated_tables += 1
        ec = errors_by_table.get(tid, 0)
        wc = warns_by_table.get(tid, 0)
        fi_val = pkg.filing_indicators.get(tdef.template_id, "missing")
        if ec > 0:
            status = "fail"
        elif wc > 0:
            status = "warn"
        elif rc == 0:
            status = "empty"
        else:
            status = "pass"
        summaries.append(
            TableValidationSummary(
                table_id=tid,
                template_id=tdef.template_id,
                file_name=tdef.file_name,
                title=tdef.title,
                row_count=rc,
                file_present=tid in pkg.present_table_files,
                filing_indicator=fi_val,
                error_count=ec,
                warning_count=wc,
                status=status,
            )
        )

    error_count = sum(1 for i in issues if i.severity == "error")
    warning_count = sum(1 for i in issues if i.severity == "warning")
    info_count = sum(1 for i in issues if i.severity == "info")
    score = max(0, min(100, 100 - error_count * 10 - warning_count * 2))

    return ValidationReport(
        valid=(error_count == 0),
        score=score,
        error_count=error_count,
        warning_count=warning_count,
        info_count=info_count,
        total_rows=total_rows,
        populated_tables=populated_tables,
        checks_evaluated=checks_evaluated,
        source_path=pkg.source_path,
        source_kind=pkg.source_kind,
        root_folder=pkg.root_folder,
        entity_id=meta.entity_id_raw,
        ref_period=meta.ref_period,
        base_currency=meta.base_currency_raw,
        table_summaries=tuple(summaries),
        issues=tuple(issues),
        validated_at=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def validate_path(path: str | Path) -> ValidationReport:
    """Load and validate an EBA DPM 4.0 xBRL-CSV `.zip` archive or unpacked directory."""
    return validate_package(load_package(path))
