"""EBA DPM 4.0 DORA Register of Information (RoI) xBRL-CSV Validator.

Zero-dependency Python 3.10+ library and CLI for validating EU DORA Register of
Information (Commission Implementing Regulation (EU) 2024/2956) xBRL-CSV report
packages before NCA submission.
"""

from .demo import build_demo_package_bytes, create_demo_dataset, write_demo_package
from .formatter import (
    format_report_json,
    format_report_markdown,
    format_report_sarif,
    format_report_table,
)
from .lei import LeiValidationResult, compute_valid_lei, mod97_alphanumeric, validate_lei
from .loader import LoadedPackage, load_package, load_package_bytes
from .schema import ALL_TABLE_IDS, DORA_TABLES, TABLE_BY_ID
from .validator import (
    TableValidationSummary,
    ValidationIssue,
    ValidationReport,
    validate_package,
    validate_path,
)

__version__ = "0.2.0"

__all__ = [
    "ALL_TABLE_IDS",
    "DORA_TABLES",
    "TABLE_BY_ID",
    "LeiValidationResult",
    "LoadedPackage",
    "TableValidationSummary",
    "ValidationIssue",
    "ValidationReport",
    "__version__",
    "build_demo_package_bytes",
    "compute_valid_lei",
    "create_demo_dataset",
    "format_report_json",
    "format_report_markdown",
    "format_report_sarif",
    "format_report_table",
    "load_package",
    "load_package_bytes",
    "mod97_alphanumeric",
    "validate_lei",
    "validate_package",
    "validate_path",
    "write_demo_package",
]
