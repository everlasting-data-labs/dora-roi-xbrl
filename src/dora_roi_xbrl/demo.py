"""Synthetic 15-Table EU Financial Entity EBA DPM 4.0 xBRL-CSV Demo Generator.

Produces a standards-compliant, 0-error, UTF-8 (no BOM), CRLF 15-table DORA RoI
xBRL-CSV report package with mathematically valid synthetic ISO 17442 MOD 97-10 LEIs.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import zipfile
from pathlib import Path

from .lei import compute_valid_lei
from .schema import (
    DORA_TABLES,
    EBA_DORA_4_0_EXTENDS_URL,
    EBA_DORA_REPORT_PACKAGE_DOC_TYPE,
    EBA_DORA_XBRL_CSV_DOC_TYPE,
)

SYNTHETIC_LEIS: dict[str, str] = {
    "parent_bank": compute_valid_lei("529900N0RD1CPAY001"),
    "payment_sub": compute_valid_lei("529900N0RD1CPAY002"),
    "intra_group_ict": compute_valid_lei("529900N0RD1CTECH03"),
    "cloud_provider": compute_valid_lei("529900EUR0CL0UD101"),
    "core_banking_vendor": compute_valid_lei("529900C0REBANK0202"),
    "cyber_sec_vendor": compute_valid_lei("529900CYBERSEC0303"),
    "cloud_subcontractor": compute_valid_lei("529900SUBC0LO00404"),
}


def create_demo_dataset() -> tuple[dict[str, str], dict[str, list[dict[str, str]]]]:
    """Return synthetic (meta, tables) covering all 15 EBA DPM 4.0 DORA RoI templates."""
    L = SYNTHETIC_LEIS
    meta = {
        "entity_lei": L["parent_bank"],
        "scope": "CON",
        "country": "LU",
        "ref_period": "2026-12-31",
        "base_currency": "EUR",
        "decimals_integer": "0",
        "decimals_monetary": "-3",
    }
    tables: dict[str, list[dict[str, str]]] = {
        "b_01.01": [
            {
                "c0010": L["parent_bank"],
                "c0020": "NordicPay Digital Bank S.A. (Synthetic Demo)",
                "c0030": "eba_GA:LU",
                "c0040": "eba_CT:x12",
                "c0050": "CSSF",
                "c0060": "2026-12-31",
            }
        ],
        "b_01.02": [
            {
                "c0010": L["parent_bank"],
                "c0020": "NordicPay Digital Bank S.A. (Synthetic Demo)",
                "c0030": "eba_GA:LU",
                "c0040": "eba_CT:x12",
                "c0050": "eba_CO:x1",
                "c0060": "",
                "c0070": "2026-12-31",
                "c0080": "2025-01-17",
                "c0090": "9999-12-31",
                "c0100": "eba_CU:EUR",
                "c0110": "1845000000",
            },
            {
                "c0010": L["payment_sub"],
                "c0020": "NordicPay Payments B.V. (Synthetic Subsidiary)",
                "c0030": "eba_GA:NL",
                "c0040": "eba_CT:x13",
                "c0050": "eba_CO:x3",
                "c0060": L["parent_bank"],
                "c0070": "2026-12-31",
                "c0080": "2025-01-17",
                "c0090": "9999-12-31",
                "c0100": "eba_CU:EUR",
                "c0110": "215000000",
            },
            {
                "c0010": L["intra_group_ict"],
                "c0020": "NordicPay Shared Tech Services S.a r.l.",
                "c0030": "eba_GA:LU",
                "c0040": "eba_CT:x26",
                "c0050": "eba_CO:x3",
                "c0060": L["parent_bank"],
                "c0070": "2026-12-31",
                "c0080": "2025-01-17",
                "c0090": "9999-12-31",
                "c0100": "eba_CU:EUR",
                "c0110": "18500000",
            },
        ],
        "b_01.03": [
            {
                "c0010": "BR-DE-FRA-01",
                "c0020": L["parent_bank"],
                "c0030": "NordicPay Digital Bank - Frankfurt Branch",
                "c0040": "eba_GA:DE",
            }
        ],
        "b_02.01": [
            {
                "c0010": "CTR-2026-MSA-CLOUD",
                "c0020": "eba_CO:x2",
                "c0030": "",
                "c0040": "eba_CU:EUR",
                "c0050": "680000",
            },
            {
                "c0010": "CTR-2026-SUB-IAAS",
                "c0020": "eba_CO:x3",
                "c0030": "CTR-2026-MSA-CLOUD",
                "c0040": "eba_CU:EUR",
                "c0050": "420000",
            },
            {
                "c0010": "CTR-2026-CORE-01",
                "c0020": "eba_CO:x1",
                "c0030": "",
                "c0040": "eba_CU:EUR",
                "c0050": "950000",
            },
            {
                "c0010": "CTR-2026-SOC-01",
                "c0020": "eba_CO:x1",
                "c0030": "",
                "c0040": "eba_CU:EUR",
                "c0050": "185000",
            },
            {
                "c0010": "CTR-2026-IG-TECH",
                "c0020": "eba_CO:x1",
                "c0030": "",
                "c0040": "eba_CU:EUR",
                "c0050": "310000",
            },
        ],
        "b_02.02": [
            {
                "c0010": "CTR-2026-SUB-IAAS",
                "c0020": L["parent_bank"],
                "c0030": L["cloud_provider"],
                "c0040": "eba_qCO:qx2000",
                "c0050": "FN-SEPA-PAY-01",
                "c0060": "eba_TA:S17",
                "c0070": "2024-03-01",
                "c0080": "2028-02-28",
                "c0090": "",
                "c0100": "90",
                "c0110": "180",
                "c0120": "eba_GA:LU",
                "c0130": "eba_GA:DE",
                "c0140": "eba_BT:x28",
                "c0150": "eba_GA:DE",
                "c0160": "eba_GA:LU",
                "c0170": "eba_ZZ:x793",
                "c0180": "eba_ZZ:x797",
            },
            {
                "c0010": "CTR-2026-CORE-01",
                "c0020": L["parent_bank"],
                "c0030": L["core_banking_vendor"],
                "c0040": "eba_qCO:qx2000",
                "c0050": "FN-CORE-LEDGER-01",
                "c0060": "eba_TA:S19",
                "c0070": "2023-07-01",
                "c0080": "2029-06-30",
                "c0090": "",
                "c0100": "180",
                "c0110": "365",
                "c0120": "eba_GA:DE",
                "c0130": "eba_GA:DE",
                "c0140": "eba_BT:x28",
                "c0150": "eba_GA:DE",
                "c0160": "eba_GA:DE",
                "c0170": "eba_ZZ:x793",
                "c0180": "eba_ZZ:x797",
            },
            {
                "c0010": "CTR-2026-SOC-01",
                "c0020": L["payment_sub"],
                "c0030": L["cyber_sec_vendor"],
                "c0040": "eba_qCO:qx2000",
                "c0050": "FN-FRAUD-MON-02",
                "c0060": "eba_TA:S04",
                "c0070": "2025-01-01",
                "c0080": "2027-12-31",
                "c0090": "",
                "c0100": "60",
                "c0110": "90",
                "c0120": "eba_GA:NL",
                "c0130": "eba_GA:CH",
                "c0140": "eba_BT:x28",
                "c0150": "eba_GA:NL",
                "c0160": "eba_GA:CH",
                "c0170": "eba_ZZ:x792",
                "c0180": "eba_ZZ:x796",
            },
        ],
        "b_02.03": [
            {
                "c0010": "CTR-2026-IG-TECH",
                "c0020": "CTR-2026-MSA-CLOUD",
            }
        ],
        "b_03.01": [
            {"c0010": "CTR-2026-MSA-CLOUD", "c0020": L["parent_bank"]},
            {"c0010": "CTR-2026-SUB-IAAS", "c0020": L["parent_bank"]},
            {"c0010": "CTR-2026-CORE-01", "c0020": L["parent_bank"]},
            {"c0010": "CTR-2026-SOC-01", "c0020": L["payment_sub"]},
            {"c0010": "CTR-2026-IG-TECH", "c0020": L["payment_sub"]},
        ],
        "b_03.02": [
            {"c0010": "CTR-2026-MSA-CLOUD", "c0020": L["cloud_provider"], "c0030": "eba_qCO:qx2000"},
            {"c0010": "CTR-2026-SUB-IAAS", "c0020": L["cloud_provider"], "c0030": "eba_qCO:qx2000"},
            {"c0010": "CTR-2026-CORE-01", "c0020": L["core_banking_vendor"], "c0030": "eba_qCO:qx2000"},
            {"c0010": "CTR-2026-SOC-01", "c0020": L["cyber_sec_vendor"], "c0030": "eba_qCO:qx2000"},
        ],
        "b_03.03": [
            {"c0010": "CTR-2026-IG-TECH", "c0020": L["intra_group_ict"]}
        ],
        "b_04.01": [
            {"c0010": "CTR-2026-MSA-CLOUD", "c0020": L["parent_bank"], "c0030": "eba_ZZ:x980", "c0040": ""},
            {"c0010": "CTR-2026-SUB-IAAS", "c0020": L["parent_bank"], "c0030": "eba_ZZ:x981", "c0040": "BR-DE-FRA-01"},
            {"c0010": "CTR-2026-CORE-01", "c0020": L["parent_bank"], "c0030": "eba_ZZ:x980", "c0040": ""},
            {"c0010": "CTR-2026-SOC-01", "c0020": L["payment_sub"], "c0030": "eba_ZZ:x980", "c0040": ""},
            {"c0010": "CTR-2026-IG-TECH", "c0020": L["payment_sub"], "c0030": "eba_ZZ:x980", "c0040": ""},
        ],
        "b_05.01": [
            {
                "c0010": L["cloud_provider"],
                "c0020": "eba_qCO:qx2000",
                "c0030": "DEHRB112233",
                "c0040": "eba_qCO:qx2001",
                "c0050": "EuroCloud Sovereign Infrastructure GmbH",
                "c0060": "EuroCloud Sovereign Infrastructure GmbH",
                "c0070": "eba_CT:x212",
                "c0080": "eba_GA:DE",
                "c0090": "eba_CU:EUR",
                "c0100": "680000",
                "c0110": "",
                "c0120": "",
            },
            {
                "c0010": L["core_banking_vendor"],
                "c0020": "eba_qCO:qx2000",
                "c0030": "",
                "c0040": "",
                "c0050": "CoreLedger Banking Systems AG",
                "c0060": "CoreLedger Banking Systems AG",
                "c0070": "eba_CT:x212",
                "c0080": "eba_GA:DE",
                "c0090": "eba_CU:EUR",
                "c0100": "950000",
                "c0110": "",
                "c0120": "",
            },
            {
                "c0010": L["cyber_sec_vendor"],
                "c0020": "eba_qCO:qx2000",
                "c0030": "",
                "c0040": "",
                "c0050": "Helvetia CyberDefense AG",
                "c0060": "Helvetia CyberDefense AG",
                "c0070": "eba_CT:x212",
                "c0080": "eba_GA:CH",
                "c0090": "eba_CU:EUR",
                "c0100": "185000",
                "c0110": "",
                "c0120": "",
            },
            {
                "c0010": L["cloud_subcontractor"],
                "c0020": "eba_qCO:qx2000",
                "c0030": "",
                "c0040": "",
                "c0050": "RheinMain Tier-IV Datacenter GmbH",
                "c0060": "RheinMain Tier-IV Datacenter GmbH",
                "c0070": "eba_CT:x212",
                "c0080": "eba_GA:DE",
                "c0090": "eba_CU:EUR",
                "c0100": "0",
                "c0110": L["cloud_provider"],
                "c0120": "eba_qCO:qx2000",
            },
        ],
        "b_05.02": [
            {
                "c0010": "CTR-2026-SUB-IAAS",
                "c0020": "eba_TA:S17",
                "c0030": L["cloud_provider"],
                "c0040": "eba_qCO:qx2000",
                "c0050": "1",
                "c0060": "",
                "c0070": "",
            },
            {
                "c0010": "CTR-2026-SUB-IAAS",
                "c0020": "eba_TA:S07",
                "c0030": L["cloud_subcontractor"],
                "c0040": "eba_qCO:qx2000",
                "c0050": "2",
                "c0060": L["cloud_provider"],
                "c0070": "eba_qCO:qx2000",
            },
            {
                "c0010": "CTR-2026-CORE-01",
                "c0020": "eba_TA:S19",
                "c0030": L["core_banking_vendor"],
                "c0040": "eba_qCO:qx2000",
                "c0050": "1",
                "c0060": "",
                "c0070": "",
            },
            {
                "c0010": "CTR-2026-SOC-01",
                "c0020": "eba_TA:S04",
                "c0030": L["cyber_sec_vendor"],
                "c0040": "eba_qCO:qx2000",
                "c0050": "1",
                "c0060": "",
                "c0070": "",
            },
        ],
        "b_06.01": [
            {
                "c0010": "FN-SEPA-PAY-01",
                "c0020": "SEPA Instant & Core Payment Clearing",
                "c0030": "Retail & Corporate Payment Execution",
                "c0040": L["parent_bank"],
                "c0050": "eba_BT:x28",
                "c0060": "Directly supports payment settlement obligations under PSD2 and DORA Art. 3(22).",
                "c0070": "2026-11-15",
                "c0080": "60",
                "c0090": "5",
                "c0100": "eba_ZZ:x793",
            },
            {
                "c0010": "FN-CORE-LEDGER-01",
                "c0020": "Deposit Taking & Account Bookkeeping",
                "c0030": "Core Banking General Ledger",
                "c0040": L["parent_bank"],
                "c0050": "eba_BT:x28",
                "c0060": "Disruption impairs statutory balance recording, liquidity reporting, and customer access.",
                "c0070": "2026-11-15",
                "c0080": "120",
                "c0090": "15",
                "c0100": "eba_ZZ:x793",
            },
            {
                "c0010": "FN-FRAUD-MON-02",
                "c0020": "Payment Fraud & AML Transaction Screening",
                "c0030": "Real-Time Transaction Monitoring",
                "c0040": L["payment_sub"],
                "c0050": "eba_BT:x29",
                "c0060": "",
                "c0070": "2026-10-20",
                "c0080": "240",
                "c0090": "30",
                "c0100": "eba_ZZ:x792",
            },
        ],
        "b_07.01": [
            {
                "c0010": "CTR-2026-SUB-IAAS",
                "c0020": L["cloud_provider"],
                "c0030": "eba_qCO:qx2000",
                "c0040": "eba_TA:S17",
                "c0050": "eba_ZZ:x961",
                "c0060": "",
                "c0070": "2026-09-18",
                "c0080": "eba_BT:x28",
                "c0090": "eba_ZZ:x964",
                "c0100": "eba_ZZ:x793",
                "c0110": "eba_BT:x28",
                "c0120": "Two EEA-sovereign IaaS alternatives benchmarked in Q3 2026 exit drill.",
            },
            {
                "c0010": "CTR-2026-CORE-01",
                "c0020": L["core_banking_vendor"],
                "c0030": "eba_qCO:qx2000",
                "c0040": "eba_TA:S19",
                "c0050": "eba_ZZ:x960",
                "c0060": "Deep core-ledger schema coupling requires 9-month staged migration runbook.",
                "c0070": "2026-10-05",
                "c0080": "eba_BT:x28",
                "c0090": "eba_ZZ:x965",
                "c0100": "eba_ZZ:x793",
                "c0110": "eba_BT:x28",
                "c0120": "Escrow source-code agreement + shortlisted EU core banking fallback vendor.",
            },
        ],
        "b_99.01": [
            {
                "c0010": "DEF-IMP-HIGH",
                "c0020": "B_06.01.c0100",
                "c0030": "High Impact",
                "c0040": "Service interruption exceeding 60 minutes causing material payment settlement delay or regulatory breach.",
            },
            {
                "c0010": "DEF-IMP-MED",
                "c0020": "B_06.01.c0100",
                "c0030": "Medium Impact",
                "c0040": "Service degradation between 1 and 4 hours contained via documented manual fallback procedures.",
            },
            {
                "c0010": "DEF-SENS-HIGH",
                "c0020": "B_02.02.c0170",
                "c0030": "High Data Sensitiveness",
                "c0040": "Personal customer PII, IBAN/payment credentials, or cryptographic signing keys subject to GDPR and DORA Art. 9.",
            },
        ],
    }
    return meta, tables


def _serialize_csv(headers: list[str], rows: list[dict[str, str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([row.get(h, "") for h in headers])
    return buf.getvalue().encode("utf-8")


def build_demo_files(created_at: dt.datetime | None = None) -> tuple[str, dict[str, bytes]]:
    """Return (root_folder_name, {relative_path: utf8_bytes}) for the 15-table synthetic demo."""
    ts = (created_at or dt.datetime(2026, 12, 31, 12, 0, 0, tzinfo=dt.timezone.utc)).strftime(
        "%Y%m%d%H%M%S000"
    )
    meta, tables = create_demo_dataset()
    root_folder = (
        f"{meta['entity_lei']}.{meta['scope']}_{meta['country']}_"
        f"DORA010100_DORA_{meta['ref_period']}_{ts}"
    )

    files: dict[str, bytes] = {}
    files["META-INF/reportPackage.json"] = (
        json.dumps(
            {"documentInfo": {"documentType": EBA_DORA_REPORT_PACKAGE_DOC_TYPE}},
            indent=2,
        )
        + "\n"
    ).encode("utf-8")

    files["reports/report.json"] = (
        json.dumps(
            {
                "documentInfo": {
                    "documentType": EBA_DORA_XBRL_CSV_DOC_TYPE,
                    "extends": [EBA_DORA_4_0_EXTENDS_URL],
                }
            },
            indent=2,
        )
        + "\n"
    ).encode("utf-8")

    files["reports/parameters.csv"] = _serialize_csv(
        ["name", "value"],
        [
            {"name": "entityID", "value": f"rs:{meta['entity_lei']}.{meta['scope']}"},
            {"name": "refPeriod", "value": meta["ref_period"]},
            {"name": "baseCurrency", "value": f"iso4217:{meta['base_currency']}"},
            {"name": "decimalsInteger", "value": meta["decimals_integer"]},
            {"name": "decimalsMonetary", "value": meta["decimals_monetary"]},
        ],
    )

    files["reports/FilingIndicators.csv"] = _serialize_csv(
        ["templateID", "reported"],
        [{"templateID": tdef.template_id, "reported": "true"} for tdef in DORA_TABLES],
    )

    for tdef in DORA_TABLES:
        headers = [c.code for c in tdef.columns]
        files[f"reports/{tdef.file_name}"] = _serialize_csv(headers, tables[tdef.id])

    return root_folder, files


def build_demo_package_bytes(created_at: dt.datetime | None = None) -> tuple[str, bytes]:
    """Build a valid 15-table EBA DPM 4.0 xBRL-CSV demo ZIP archive in memory."""
    root_folder, files = build_demo_files(created_at=created_at)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path, content in files.items():
            zf.writestr(f"{root_folder}/{rel_path}", content)
    return root_folder, buf.getvalue()


def write_demo_package(
    output_path: str | Path,
    as_dir: bool = False,
    created_at: dt.datetime | None = None,
) -> Path:
    """Write the synthetic 15-table EBA DPM 4.0 demo package to a `.zip` file or directory."""
    target = Path(output_path)
    if as_dir:
        root_folder, files = build_demo_files(created_at=created_at)
        pkg_root = target / root_folder
        for rel_path, content in files.items():
            dest = pkg_root / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
        return pkg_root

    _, zip_bytes = build_demo_package_bytes(created_at=created_at)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(zip_bytes)
    return target
