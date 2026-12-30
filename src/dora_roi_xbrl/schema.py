"""Authoritative EBA Reporting Framework 4.0 (DPM 2.0 / ITS (EU) 2024/2956)
DORA Register of Information (RoI) 15-Table Technical Schema.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

EBA_DORA_REPORT_PACKAGE_DOC_TYPE = "https://xbrl.org/report-package/2023"
EBA_DORA_XBRL_CSV_DOC_TYPE = "https://xbrl.org/2021/xbrl-csv"
EBA_DORA_4_0_EXTENDS_URL = (
    "http://www.eba.europa.eu/eu/fr/xbrl/crr/fws/dora/4.0/mod/dora.json"
)

ISO_3166_ALPHA2: frozenset[str] = frozenset(
    {
        "AD", "AE", "AF", "AG", "AI", "AL", "AM", "AO", "AQ", "AR", "AS", "AT", "AU", "AW", "AX", "AZ",
        "BA", "BB", "BD", "BE", "BF", "BG", "BH", "BI", "BJ", "BL", "BM", "BN", "BO", "BQ", "BR", "BS", "BT", "BV", "BW", "BY", "BZ",
        "CA", "CC", "CD", "CF", "CG", "CH", "CI", "CK", "CL", "CM", "CN", "CO", "CR", "CU", "CV", "CW", "CX", "CY", "CZ",
        "DE", "DJ", "DK", "DM", "DO", "DZ", "EC", "EE", "EG", "EH", "ER", "ES", "ET", "FI", "FJ", "FK", "FM", "FO", "FR",
        "GA", "GB", "GD", "GE", "GF", "GG", "GH", "GI", "GL", "GM", "GN", "GP", "GQ", "GR", "GS", "GT", "GU", "GW", "GY",
        "HK", "HM", "HN", "HR", "HT", "HU", "ID", "IE", "IL", "IM", "IN", "IO", "IQ", "IR", "IS", "IT", "JE", "JM", "JO", "JP",
        "KE", "KG", "KH", "KI", "KM", "KN", "KP", "KR", "KW", "KY", "KZ", "LA", "LB", "LC", "LI", "LK", "LR", "LS", "LT", "LU", "LV", "LY",
        "MA", "MC", "MD", "ME", "MF", "MG", "MH", "MK", "ML", "MM", "MN", "MO", "MP", "MQ", "MR", "MS", "MT", "MU", "MV", "MW", "MX", "MY", "MZ",
        "NA", "NC", "NE", "NF", "NG", "NI", "NL", "NO", "NP", "NR", "NU", "NZ", "OM",
        "PA", "PE", "PF", "PG", "PH", "PK", "PL", "PM", "PN", "PR", "PS", "PT", "PW", "PY", "QA",
        "RE", "RO", "RS", "RU", "RW", "SA", "SB", "SC", "SD", "SE", "SG", "SH", "SI", "SJ", "SK", "SL", "SM", "SN", "SO", "SR", "SS", "ST", "SV", "SX", "SY", "SZ",
        "TC", "TD", "TF", "TG", "TH", "TJ", "TK", "TL", "TM", "TN", "TO", "TR", "TT", "TV", "TW", "TZ",
        "UA", "UG", "UM", "US", "UY", "UZ", "VA", "VC", "VE", "VG", "VI", "VN", "VU", "WF", "WS", "XK", "YE", "YT", "ZA", "ZM", "ZW",
    }
)

ISO_4217_CURRENCIES: frozenset[str] = frozenset(
    {
        "EUR", "USD", "GBP", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON", "BGN", "ISK", "JPY", "CAD", "AUD", "NZD",
        "SGD", "HKD", "CNY", "INR", "BRL", "MXN", "ZAR", "TRY", "KRW", "TWD", "THB", "MYR", "IDR", "PHP", "VND", "AED", "SAR",
        "ILS", "CLP", "COP", "PEN", "ARS", "UAH", "RSD", "BAM", "ALL", "MKD", "MDL", "GEL", "KZT", "QAR", "KWD", "BHD", "OMR",
    }
)

EBA_ICT_SERVICES: dict[str, str] = {
    "eba_TA:S01": "ICT project management",
    "eba_TA:S02": "ICT development",
    "eba_TA:S03": "ICT help desk and first level support",
    "eba_TA:S04": "ICT security management services",
    "eba_TA:S05": "Provision of data",
    "eba_TA:S06": "Data analysis",
    "eba_TA:S07": "ICT, facilities and hosting services (excl. Cloud)",
    "eba_TA:S08": "Computation",
    "eba_TA:S09": "Non-Cloud Data storage",
    "eba_TA:S10": "Telecom carrier",
    "eba_TA:S11": "Network infrastructure",
    "eba_TA:S12": "Hardware and physical devices",
    "eba_TA:S13": "Software licensing (excl. SaaS)",
    "eba_TA:S14": "ICT operation management (incl. maintenance)",
    "eba_TA:S15": "ICT consulting",
    "eba_TA:S16": "ICT risk management",
    "eba_TA:S17": "Cloud services: IaaS",
    "eba_TA:S18": "Cloud services: PaaS",
    "eba_TA:S19": "Cloud services: SaaS",
}

EBA_ENTITY_TYPES: dict[str, str] = {
    "eba_CT:x12": "Credit institution",
    "eba_CT:x13": "Payment institution",
    "eba_CT:x14": "Electronic money institution",
    "eba_CT:x15": "Investment firm",
    "eba_CT:x16": "Crypto-asset service provider (MiCA CASP)",
    "eba_CT:x17": "Central securities depository",
    "eba_CT:x18": "Central counterparty (CCP)",
    "eba_CT:x19": "Trading venue",
    "eba_CT:x20": "Alternative investment fund manager (AIFM)",
    "eba_CT:x21": "Management company (UCITS)",
    "eba_CT:x22": "Insurance or reinsurance undertaking",
    "eba_CT:x23": "Institution for occupational retirement provision (IORP)",
    "eba_CT:x24": "Account information service provider (AISP)",
    "eba_CT:x25": "Crowdfunding service provider",
    "eba_CT:x26": "Non-financial entity / intra-group ICT provider",
    "eba_CT:x212": "Legal person",
    "eba_CT:x213": "Natural person acting in business capacity",
}

EBA_CONTRACT_TYPES: dict[str, str] = {
    "eba_CO:x1": "Standalone arrangement",
    "eba_CO:x2": "Overarching / Master arrangement",
    "eba_CO:x3": "Subsequent or associated arrangement",
}

EBA_GROUP_HIERARCHY: dict[str, str] = {
    "eba_CO:x1": "Ultimate parent undertaking",
    "eba_CO:x2": "Parent undertaking",
    "eba_CO:x3": "Subsidiary",
    "eba_CO:x4": "Not part of a group / Standalone",
}

EBA_CODE_TYPES: dict[str, str] = {
    "eba_qCO:qx2000": "LEI (ISO 17442)",
    "eba_qCO:qx2001": "EUID (European Unique Identifier)",
    "eba_qCO:qx2002": "CRN (Corporate Registration Number)",
    "eba_qCO:qx2003": "VAT Number",
    "eba_qCO:qx2004": "PNR (Passport / National ID - Natural Person)",
    "eba_qCO:qx2005": "NIN (National Identification Number)",
}

EBA_BOOLEANS: dict[str, str] = {
    "eba_BT:x28": "Yes",
    "eba_BT:x29": "No",
    "eba_BT:x21": "Assessment not performed",
}

EBA_QUALITATIVE_CODES: dict[str, str] = {
    "eba_ZZ:x791": "Low",
    "eba_ZZ:x792": "Medium",
    "eba_ZZ:x793": "High",
    "eba_ZZ:x794": "Not significant",
    "eba_ZZ:x795": "Low reliance",
    "eba_ZZ:x796": "Material reliance",
    "eba_ZZ:x797": "Full reliance",
    "eba_ZZ:x959": "Not substitutable",
    "eba_ZZ:x960": "Highly complex substitutability",
    "eba_ZZ:x961": "Medium complexity substitutability",
    "eba_ZZ:x962": "Easily substitutable",
    "eba_ZZ:x963": "Easy reintegration",
    "eba_ZZ:x964": "Difficult reintegration",
    "eba_ZZ:x965": "Highly complex reintegration",
    "eba_ZZ:x980": "Financial entity",
    "eba_ZZ:x981": "Branch of financial entity",
    "eba_ZZ:x982": "Non-financial entity in scope",
}


@dataclass(frozen=True)
class ForeignKeyRef:
    table: str
    column: str
    conditional: bool = False


@dataclass(frozen=True)
class ColumnDef:
    code: str
    label: str
    col_type: str
    required: bool
    primary_key: bool = False
    foreign_key: ForeignKeyRef | None = None
    example: str | None = None


@dataclass(frozen=True)
class TableDef:
    id: str
    template_id: str
    file_name: str
    title: str
    group: str
    mandatory_table: bool
    description: str
    columns: tuple[ColumnDef, ...]


DORA_TABLES: tuple[TableDef, ...] = (
    TableDef(
        id="b_01.01",
        template_id="B_01.01",
        file_name="b_01.01.csv",
        title="Entity Maintaining the Register",
        group="01 - Entity Scope",
        mandatory_table=True,
        description="Master record of the regulated EU financial entity compiling and submitting the DORA RoI.",
        columns=(
            ColumnDef("c0010", "LEI of entity maintaining register", "lei", True, primary_key=True, example="529900N0RD1CPAY00144"),
            ColumnDef("c0020", "Name of the entity", "string", True, example="NordicPay Digital Bank S.A."),
            ColumnDef("c0030", "Country of the entity", "country", True, example="eba_GA:LU"),
            ColumnDef("c0040", "Type of entity", "entityType", True, example="eba_CT:x12"),
            ColumnDef("c0050", "Competent authority", "string", True, example="CSSF"),
            ColumnDef("c0060", "Date of the reporting", "date", True, example="2026-12-31"),
        ),
    ),
    TableDef(
        id="b_01.02",
        template_id="B_01.02",
        file_name="b_01.02.csv",
        title="Entities Within Scope of Consolidation",
        group="01 - Entity Scope",
        mandatory_table=True,
        description="All financial entities, subsidiaries, and intra-group ICT entities covered by this Register of Information.",
        columns=(
            ColumnDef("c0010", "LEI of the entity", "lei", True, primary_key=True, example="529900N0RD1CPAY00144"),
            ColumnDef("c0020", "Name of the entity", "string", True, example="NordicPay Digital Bank S.A."),
            ColumnDef("c0030", "Country of the entity", "country", True, example="eba_GA:LU"),
            ColumnDef("c0040", "Type of entity", "entityType", True, example="eba_CT:x12"),
            ColumnDef("c0050", "Hierarchy of the entity in group", "ebaAny", True, example="eba_CO:x1"),
            ColumnDef("c0060", "LEI of direct parent undertaking", "lei", False, foreign_key=ForeignKeyRef("b_01.02", "c0010", True)),
            ColumnDef("c0070", "Date of last update", "date", True, example="2026-12-31"),
            ColumnDef("c0080", "Date of integration in RoI", "date", True, example="2025-01-17"),
            ColumnDef("c0090", "Date of deletion in RoI", "date", False, example="9999-12-31"),
            ColumnDef("c0100", "Currency", "currency", True, example="eba_CU:EUR"),
            ColumnDef("c0110", "Value of total assets", "decimal", False, example="1845000000"),
        ),
    ),
    TableDef(
        id="b_01.03",
        template_id="B_01.03",
        file_name="b_01.03.csv",
        title="List of Branches",
        group="01 - Entity Scope",
        mandatory_table=False,
        description="Foreign or cross-border branches operated by entities declared in B_01.02.",
        columns=(
            ColumnDef("c0010", "Identification code of the branch", "string", True, primary_key=True, example="BR-DE-001"),
            ColumnDef("c0020", "LEI of head office entity", "lei", True, foreign_key=ForeignKeyRef("b_01.02", "c0010")),
            ColumnDef("c0030", "Name of the branch", "string", True, example="NordicPay Frankfurt Branch"),
            ColumnDef("c0040", "Country of the branch", "country", True, example="eba_GA:DE"),
        ),
    ),
    TableDef(
        id="b_02.01",
        template_id="B_02.01",
        file_name="b_02.01.csv",
        title="Contractual Arrangements - General",
        group="02 - Contracts",
        mandatory_table=True,
        description="Central hub listing all ICT contractual arrangements, overarching relationships, and annual spend.",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, primary_key=True, example="CTR-2026-CLOUD-001"),
            ColumnDef("c0020", "Type of contractual arrangement", "contractType", True, example="eba_CO:x2"),
            ColumnDef("c0030", "Overarching contract reference", "string", False, foreign_key=ForeignKeyRef("b_02.01", "c0010", True)),
            ColumnDef("c0040", "Currency of annual cost", "currency", True, example="eba_CU:EUR"),
            ColumnDef("c0050", "Annual expense / estimated cost", "decimal", True, example="420000"),
        ),
    ),
    TableDef(
        id="b_02.02",
        template_id="B_02.02",
        file_name="b_02.02.csv",
        title="Contractual Arrangements - Specific",
        group="02 - Contracts",
        mandatory_table=True,
        description="Granular ICT service mappings, dates, notice periods, governing law, data residency, and reliance level.",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "LEI of entity using ICT service", "lei", True, foreign_key=ForeignKeyRef("b_01.02", "c0010")),
            ColumnDef("c0030", "ICT provider identification code", "string", True, foreign_key=ForeignKeyRef("b_05.01", "c0010")),
            ColumnDef("c0040", "Type of provider ID code", "codeType", True, example="eba_qCO:qx2000"),
            ColumnDef("c0050", "Function identifier", "string", True, foreign_key=ForeignKeyRef("b_06.01", "c0010")),
            ColumnDef("c0060", "Type of ICT services (S01-S19)", "ictService", True, example="eba_TA:S17"),
            ColumnDef("c0070", "Start date of contract", "date", True, example="2024-03-01"),
            ColumnDef("c0080", "End date of contract", "date", False, example="2028-02-28"),
            ColumnDef("c0090", "Reason for termination", "ebaAny", False),
            ColumnDef("c0100", "Notice period - financial entity (days)", "integer", False, example="90"),
            ColumnDef("c0110", "Notice period - ICT provider (days)", "integer", False, example="180"),
            ColumnDef("c0120", "Country of governing law", "country", True, example="eba_GA:LU"),
            ColumnDef("c0130", "Country of provision of ICT service", "country", True, example="eba_GA:DE"),
            ColumnDef("c0140", "Storage of data (Yes/No)", "booleanEba", True, example="eba_BT:x28"),
            ColumnDef("c0150", "Location of data at rest", "country", False, example="eba_GA:DE"),
            ColumnDef("c0160", "Location of data management", "country", False, example="eba_GA:LU"),
            ColumnDef("c0170", "Sensitiveness of stored data", "qualitative", False, example="eba_ZZ:x793"),
            ColumnDef("c0180", "Level of reliance on ICT service", "qualitative", True, example="eba_ZZ:x797"),
        ),
    ),
    TableDef(
        id="b_02.03",
        template_id="B_02.03",
        file_name="b_02.03.csv",
        title="Intra-Group Contractual Links",
        group="02 - Contracts",
        mandatory_table=False,
        description="Links intra-group ICT arrangements to upstream external third-party ICT contracts.",
        columns=(
            ColumnDef("c0010", "Intra-group contract reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "Linked external contract reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
        ),
    ),
    TableDef(
        id="b_03.01",
        template_id="B_03.01",
        file_name="b_03.01.csv",
        title="Entities Signing Contracts (Receiving)",
        group="03 - Signatories",
        mandatory_table=True,
        description="Financial entities signing contractual arrangements to receive ICT services.",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "LEI of signing financial entity", "lei", True, foreign_key=ForeignKeyRef("b_01.02", "c0010")),
        ),
    ),
    TableDef(
        id="b_03.02",
        template_id="B_03.02",
        file_name="b_03.02.csv",
        title="ICT Providers Signing Contracts",
        group="03 - Signatories",
        mandatory_table=True,
        description="Direct ICT third-party service providers signing each contractual arrangement.",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "ICT provider identification code", "string", True, foreign_key=ForeignKeyRef("b_05.01", "c0010")),
            ColumnDef("c0030", "Type of provider ID code", "codeType", True, example="eba_qCO:qx2000"),
        ),
    ),
    TableDef(
        id="b_03.03",
        template_id="B_03.03",
        file_name="b_03.03.csv",
        title="Intra-Group Providing Signatories",
        group="03 - Signatories",
        mandatory_table=False,
        description="Group entities signing contractual arrangements to provide ICT services internally.",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "LEI of intra-group ICT provider", "lei", True, foreign_key=ForeignKeyRef("b_01.02", "c0010")),
        ),
    ),
    TableDef(
        id="b_04.01",
        template_id="B_04.01",
        file_name="b_04.01.csv",
        title="Entities Making Use of ICT Services",
        group="04 - Consumption",
        mandatory_table=True,
        description="Financial entities and branches consuming ICT services under each contractual arrangement.",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "LEI of consuming entity", "lei", True, foreign_key=ForeignKeyRef("b_01.02", "c0010")),
            ColumnDef("c0030", "Nature of entity using service", "qualitative", True, example="eba_ZZ:x980"),
            ColumnDef("c0040", "Branch identification code", "string", False, foreign_key=ForeignKeyRef("b_01.03", "c0010", True)),
        ),
    ),
    TableDef(
        id="b_05.01",
        template_id="B_05.01",
        file_name="b_05.01.csv",
        title="ICT Third-Party Service Providers",
        group="05 - Providers & Chain",
        mandatory_table=True,
        description="Master directory of direct ICT providers, subcontractors, and ultimate parent undertakings.",
        columns=(
            ColumnDef("c0010", "Provider identification code", "string", True, primary_key=True, example="529900EUR0CL0UD10156"),
            ColumnDef("c0020", "Type of provider ID code", "codeType", True, example="eba_qCO:qx2000"),
            ColumnDef("c0030", "Additional identification code", "string", False),
            ColumnDef("c0040", "Type of additional ID code", "codeType", False),
            ColumnDef("c0050", "Legal name of provider", "string", True, example="EuroCloud Sovereign Infrastructure GmbH"),
            ColumnDef("c0060", "Name in Latin alphabet", "string", True, example="EuroCloud Sovereign Infrastructure GmbH"),
            ColumnDef("c0070", "Type of person", "entityType", True, example="eba_CT:x212"),
            ColumnDef("c0080", "Country of headquarters", "country", True, example="eba_GA:DE"),
            ColumnDef("c0090", "Currency", "currency", True, example="eba_CU:EUR"),
            ColumnDef("c0100", "Total annual expense for provider", "decimal", True, example="420000"),
            ColumnDef("c0110", "Ultimate parent ID code", "string", False, foreign_key=ForeignKeyRef("b_05.01", "c0010", True)),
            ColumnDef("c0120", "Type of ultimate parent ID code", "codeType", False, example="eba_qCO:qx2000"),
        ),
    ),
    TableDef(
        id="b_05.02",
        template_id="B_05.02",
        file_name="b_05.02.csv",
        title="ICT Service Supply Chains",
        group="05 - Providers & Chain",
        mandatory_table=True,
        description="Hierarchical mapping of direct providers (rank 1) and fourth-party subcontractors (rank 2+).",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "Type of ICT services (S01-S19)", "ictService", True, example="eba_TA:S17"),
            ColumnDef("c0030", "Provider / subcontractor ID code", "string", True, foreign_key=ForeignKeyRef("b_05.01", "c0010")),
            ColumnDef("c0040", "Type of provider ID code", "codeType", True, example="eba_qCO:qx2000"),
            ColumnDef("c0050", "Rank in supply chain (1=direct)", "integer", True, example="1"),
            ColumnDef("c0060", "Recipient of subcontracted service ID", "string", False, foreign_key=ForeignKeyRef("b_05.01", "c0010", True)),
            ColumnDef("c0070", "Type of recipient ID code", "codeType", False, example="eba_qCO:qx2000"),
        ),
    ),
    TableDef(
        id="b_06.01",
        template_id="B_06.01",
        file_name="b_06.01.csv",
        title="Functions Identification",
        group="06 - Functions & Risk",
        mandatory_table=True,
        description="Licensed business functions, criticality or importance assessment, RTO/RPO, and discontinuation impact.",
        columns=(
            ColumnDef("c0010", "Function identifier", "string", True, primary_key=True, example="FN-SEPA-PAY-01"),
            ColumnDef("c0020", "Licensed activity", "string", True, example="SEPA Instant & Core Payment Clearing"),
            ColumnDef("c0030", "Function name", "string", True, example="Retail & Corporate Payment Execution"),
            ColumnDef("c0040", "LEI of financial entity", "lei", True, foreign_key=ForeignKeyRef("b_01.02", "c0010")),
            ColumnDef("c0050", "Criticality or importance assessment", "booleanEba", True, example="eba_BT:x28"),
            ColumnDef("c0060", "Reasons for criticality or importance", "string", False),
            ColumnDef("c0070", "Date of last criticality assessment", "date", True, example="2026-11-15"),
            ColumnDef("c0080", "Recovery time objective - RTO (min)", "integer", True, example="60"),
            ColumnDef("c0090", "Recovery point objective - RPO (min)", "integer", True, example="5"),
            ColumnDef("c0100", "Impact of discontinuing function", "qualitative", True, example="eba_ZZ:x793"),
        ),
    ),
    TableDef(
        id="b_07.01",
        template_id="B_07.01",
        file_name="b_07.01.csv",
        title="Assessments of ICT Services",
        group="06 - Functions & Risk",
        mandatory_table=True,
        description="Substitutability, exit strategy, audit dates, reintegration feasibility, and alternative providers for CIF services.",
        columns=(
            ColumnDef("c0010", "Contractual arrangement reference", "string", True, foreign_key=ForeignKeyRef("b_02.01", "c0010")),
            ColumnDef("c0020", "ICT provider identification code", "string", True, foreign_key=ForeignKeyRef("b_05.01", "c0010")),
            ColumnDef("c0030", "Type of provider ID code", "codeType", True, example="eba_qCO:qx2000"),
            ColumnDef("c0040", "Type of ICT services (S01-S19)", "ictService", True, example="eba_TA:S17"),
            ColumnDef("c0050", "Substitutability of provider", "qualitative", True, example="eba_ZZ:x961"),
            ColumnDef("c0060", "Reason if not / hardly substitutable", "string", False),
            ColumnDef("c0070", "Date of last audit on provider", "date", False, example="2026-10-10"),
            ColumnDef("c0080", "Existence of an exit plan", "booleanEba", True, example="eba_BT:x28"),
            ColumnDef("c0090", "Possibility of service reintegration", "qualitative", True, example="eba_ZZ:x964"),
            ColumnDef("c0100", "Impact of discontinuing ICT service", "qualitative", True, example="eba_ZZ:x793"),
            ColumnDef("c0110", "Alternative providers identified", "booleanEba", True, example="eba_BT:x28"),
            ColumnDef("c0120", "Alternative provider / transition notes", "string", False),
        ),
    ),
    TableDef(
        id="b_99.01",
        template_id="B_99.01",
        file_name="b_99.01.csv",
        title="Entity Internal Definitions",
        group="99 - Definitions",
        mandatory_table=True,
        description="Entity-specific definitions for qualitative risk scales (Low/Medium/High impact & sensitivity thresholds).",
        columns=(
            ColumnDef("c0010", "Definition code", "string", True, primary_key=True, example="DEF-IMP-HIGH"),
            ColumnDef("c0020", "Referenced template & column", "string", True, example="B_06.01.c0100"),
            ColumnDef("c0030", "Internal classification label", "string", True, example="High Impact"),
            ColumnDef("c0040", "Detailed entity definition", "string", True),
        ),
    ),
)

TABLE_BY_ID: dict[str, TableDef] = {t.id: t for t in DORA_TABLES}
TABLE_BY_TEMPLATE_ID: dict[str, TableDef] = {t.template_id: t for t in DORA_TABLES}
ALL_TABLE_IDS: tuple[str, ...] = tuple(t.id for t in DORA_TABLES)

_TABLE_MATCH_RE = re.compile(r"^b[_-]?(\d{2})[._-](\d{2})$", re.IGNORECASE)


def match_table_id(path_or_name: str) -> str | None:
    """Normalize a filename (e.g. 'reports/b_01.01.csv', 'B_01.01.CSV') to canonical TableId."""
    base = path_or_name.replace("\\", "/").rsplit("/", 1)[-1]
    if base.lower().endswith(".csv"):
        base = base[:-4]
    m = _TABLE_MATCH_RE.match(base.strip())
    if not m:
        return None
    candidate = f"b_{m.group(1)}.{m.group(2)}"
    return candidate if candidate in TABLE_BY_ID else None
