# 2027 EU DORA Register of Information (RoI) — EBA DPM 4.0 Error Codes & Remediation Guide

Technical reference for fixing the most common **EBA Reporting Framework 4.0 (Errata 5)** `xBRL-CSV` validation rejections (`Error 714`, `Error 805`, `Error 807`, `Error 808`, `v4701_m`, GLEIF `LAPSED` LEI status, UTF-8 BOM, and `B_01.01`–`B_99.01` referential integrity errors) ahead of the **January 18 – March 31, 2027** EU National Competent Authority (NCA) filing window (`refPeriod: 2026-12-31`).

> **100% Browser-Local Excel (`.xlsx`) → `xBRL-CSV` Converter & Live GLEIF LEI Bulk Auditor (0 bytes uploaded):** [https://doraroi.cuhuuhoang.com/](https://doraroi.cuhuuhoang.com/) · **Open-Source CLI:** `pip install dora-roi-xbrl`

---

## 1. 2027 EU NCA Filing Calendar (`2026-12-31` Reference Date)

Under Commission Implementing Regulation (EU) 2024/2956, financial entities submit their annual DORA Register of Information (`DORA010100`) to national portals before the April 30 EBA consolidation deadline:

| Member State / NCA | Submission Portal | 2027 Window / Statutory Deadline | Portal Filing Guide |
| :--- | :--- | :--- | :--- |
| **Luxembourg (CSSF)** | CSSF eDesk | **Opens Jan 18, 2027** · Due Mar 31, 2027 | [CSSF eDesk Guide](https://doraroi.cuhuuhoang.com/guides/cssf-edesk.html) |
| **Netherlands (DNB / AFM)** | Mijn DNB / AFM Portal | **Feb 1 – Mar 1, 2027** | [DNB / AFM Guide](https://doraroi.cuhuuhoang.com/guides/dnb-afm.html) |
| **Sweden (Finansinspektionen)** | FI Reporting Portal | **Due Feb 28, 2027** | [DORA RoI Studio](https://doraroi.cuhuuhoang.com/) |
| **Germany (BaFin)** | BaFin MVP Portal | **Due Mar 31, 2027** | [BaFin MVP Guide](https://doraroi.cuhuuhoang.com/guides/bafin-mvp.html) |
| **France (ACPR / AMF)** | ACPR ONEGATE (`DRB`/`DRA`) | **Due Mar 31, 2027** | [ACPR ONEGATE Guide](https://doraroi.cuhuuhoang.com/guides/acpr-onegate.html) |
| **Ireland (CBI)** | CBI ONR Portal | **Due Mar 31, 2027** | [CBI ONR Guide](https://doraroi.cuhuuhoang.com/guides/cbi-onr.html) |

---

## 2. High-Frequency Blocking EBA DPM 4.0 Error Codes

### 2.1 `Error 714` (`EBA-ERR-714`) — `parameters.csv` `entityID` Mismatch

- **Portal Error:** `Entity identifier mismatch between package parameters and B_01.01` or malformed `entityID`.
- **Root Cause:** `reports/parameters.csv` `entityID` must strictly follow `rs:<20-char-UPPERCASE-LEI>.<IND|CON>`, pass ISO 17442 MOD 97-10 checksum verification, AND match `b_01.01.csv` column `c0010` byte-for-byte.
- **Fix:**

```csv
name,value
entityID,rs:529900N0RD1CPAY00144.CON
refPeriod,2026-12-31
baseCurrency,iso4217:EUR
decimalsInteger,0
decimalsMonetary,-3
```

### 2.2 `Error 805` (`EBA-ERR-805`) — Blank Open-Table Primary Keys & `.IND` vs `.CON` Scope

- **Portal Error:** Empty primary-key dimension in an open table (`c0010`, etc.) OR reporting scope contradiction.
- **Root Cause:** Under EBA DPM 4.0 Errata 5, leaving a trailing empty row or blank primary-key column in any populated `b_*.csv` table triggers Error 805. Similarly, declaring `.IND` (individual scope) in `parameters.csv` while listing multiple distinct entities in `b_01.02.csv` triggers a scope mismatch.
- **Fix:** Strip blank rows from every CSV, verify every row has a non-empty primary key, and use `.CON` in `parameters.csv` whenever `b_01.02.csv` includes subsidiary entities.

### 2.3 `Error 807` (`EBA-ERR-807`) — Cross-Table Foreign Key Referential Integrity (`B_01.01`–`B_99.01`)

- **Portal Error:** Orphaned contract reference, entity LEI, ICT provider code, or function ID across the 15 DORA templates.
- **Canonical Foreign Key Dependency Map:**

| Child Table.Column | Must Exist In Parent Table.Column | Common Mistake |
| :--- | :--- | :--- |
| `b_01.01.c0010` | `b_01.02.c0010` (`VR_01`) | Maintaining entity omitted from `B_01.02` (Entity Scope). |
| `b_01.03.c0020` | `b_01.02.c0010` | Branch head-office LEI not declared in `B_01.02`. |
| `b_02.02.c0010` | `b_02.01.c0010` | Specific contractual arrangement references missing master contract ID. |
| `b_02.03.c0010` / `c0020` | `b_02.01.c0010` | Linked/overarching contract ID not present in `B_02.01`. |
| `b_03.01.c0010` / `c0020` | `b_02.01.c0010` & `b_01.02.c0010` | Signatory contract or entity LEI mismatch (trailing spaces or case diff). |
| `b_03.02.c0010` / `c0020` | `b_02.01.c0010` & `b_05.01.c0010` | Provider signatory references provider ID missing from `B_05.01`. |
| `b_04.01.c0010` / `c0020` | `b_02.01.c0010` & `b_01.02.c0010` | Service-receiving entity missing from `B_01.02`. |
| `b_05.02.c0010` / `c0030` | `b_02.01.c0010` & `b_05.01.c0010` | Subcontractor rank `>= 2` omits recipient provider (`VR_08B`) or provider not in `B_05.01`. |
| `b_06.01.c0040` | `b_01.02.c0010` | Licensed entity LEI for function not declared in `B_01.02`. |
| `b_07.01.c0010` / `c0020` | `b_02.01.c0010` & `b_05.01.c0010` | Critical/Important Function (`B_06.01`) lacks mandatory assessment row in `B_07.01` (`VR_10`). |

### 2.4 `Error 808` (`EBA-ERR-808`) & `B_01.03` Soft Warning (`EBA-WARN-B0103`)

- **Portal Error:** Missing or inconsistent template flags in `reports/FilingIndicators.csv`.
- **Rules:**
  - All 15 template IDs (`B_01.01` through `B_99.01`, **uppercase `B_`**) must appear in `reports/FilingIndicators.csv` with lowercase `true` or `false`.
  - Any table marked `reported=true` MUST have a corresponding lowercase CSV file (`reports/b_01.01.csv` … `reports/b_99.01.csv`) in the archive (at least the header row).
  - **Errata 5 `B_01.03` Guidance:** Single-entity firms without cross-border branches should keep `B_01.03,true` with a header-only `reports/b_01.03.csv` — `dora-roi-xbrl` emits a non-blocking soft warning (`EBA-WARN-B0103`) matching BaFin/EBA acceptance behavior.

### 2.5 `v4701_m`, LEI Status (`GLEIF LAPSED`) & `EBA-QCO-02` Identifier Pairing

- **EBA Rule `v4701_m` / `EBA-LEI-01..06` / `EBA-QCO-02`:**
  - Every LEI in `B_01.01`, `B_01.02`, `B_03.01`, `B_04.01`, `B_05.01` (when `c0020 = eba_qCO:qx2000`), `B_05.02`, and `B_07.01` must be a 20-character uppercase ISO 17442 code passing **ISO 7064 MOD 97-10**.
  - **GLEIF `LAPSED` / `INACTIVE` / `NOT_FOUND` Rejections:** Even when a 20-character LEI passes mathematical MOD 97-10, EU NCA portals cross-check the **GLEIF Global LEI Index**. Vendors whose LEI status is `LAPSED`, `RETIRED`, or `MERGED` (or whose legal name / HQ country drifted from GLEIF) trigger NCA validation errors (`v4701_m` / `EBA-GLEIF-LAPSED`).
  - **LEI vs. EUID/CRN/VAT Mismatch (`EBA-QCO-02`):** Do not put an EUID, national company registration number (CRN), or VAT ID in `b_05.01.c0010` while leaving `b_05.01.c0020` set to `eba_qCO:qx2000` (LEI). Switch `c0020` to `eba_qCO:qx2001` (EUID), `eba_qCO:qx2002` (CRN), or `eba_qCO:qx2003` (VAT) — or look up the vendor's active LEI via **[DORA RoI Studio's live GLEIF bulk auditor](https://doraroi.cuhuuhoang.com/)**.

### 2.6 Package Encoding, Manifests & Closed-List Prefix Rules

| Rule ID | Trigger | Exact Fix |
| :--- | :--- | :--- |
| `EBA-PKG-ROOT` | Files zipped flat without a single top-level folder | Wrap `META-INF/` and `reports/` inside `{LEI}.{IND\|CON}_{CC}_DORA010100_DORA_2026-12-31_{TS}/`. |
| `EBA-PKG-BOM` | UTF-8 BOM (`0xEF 0xBB 0xBF`) saved by Excel `"CSV UTF-8"` | Re-save all CSV and JSON files as strict **UTF-8 without BOM** and CRLF line endings. |
| `EBA-PKG-01` / `02` | Wrong `META-INF/reportPackage.json` or `reports/report.json` | Ensure `reportPackage.json` uses `https://xbrl.org/report-package/2023` and `report.json` extends `http://www.eba.europa.eu/eu/fr/xbrl/crr/fws/dora/4.0/mod/dora.json`. |
| `EBA-GA-01` / `CU-01` | Bare `DE` or `EUR` instead of EBA DPM prefixes | Prefix countries as `eba_GA:DE` (or `eba_GA:qx2007` N/A) and currencies as `eba_CU:EUR`. |
| `EBA-BT-01` | Raw `Yes` / `No` / `true` in boolean columns | Use EBA closed-list codes: `eba_BT:x28` (Yes), `eba_BT:x29` (No), `eba_BT:x21` (Not assessed). |
| `EBA-TA-01` | Free-text service name instead of Annex III code | Use `eba_TA:S01` through `eba_TA:S19` (e.g., `eba_TA:S17` IaaS, `eba_TA:S19` SaaS). |
| `EBA-VR-05A..C` | Data storage `c0140 = eba_BT:x28` with blank `c0150/c0160/c0170` | Populate storage location country, processing country, and data sensitivity whenever data is stored. |

---

## 3. Fast CLI Pre-Submission Verification Workflow

```bash
# Install pure-stdlib offline validator
pip install dora-roi-xbrl

# Validate full ZIP or unpacked xBRL-CSV directory + emit GitHub Code Scanning SARIF 2.1.0
dora-roi validate ./529900N0RD1CPAY00144.CON_LU_DORA010100_DORA_2026-12-31_20270115120000000.zip \
  --sarif dora-roi.sarif \
  --summary-out dora-summary.md

# Verify ISO 17442 MOD 97-10 LEI checksums offline
dora-roi lei 7LTWFZYICNSX8D621K86 2549000I2PRQGGIGCA75

# Generate & inspect a clean 15-table reference ZIP (score 100/100)
dora-roi demo -o ./reference-15-tables.zip
dora-roi validate ./reference-15-tables.zip --strict
```

---

## 4. Browser-Local Excel Auto-Mapper, Live GLEIF Bulk Audit & 15-Table ZIP Builder

Need to fix `LAPSED` vendor LEIs, auto-map EN/DE/FR Excel spreadsheets into canonical `c0010`–`c0180` columns, or generate a UTF-8 no-BOM 15-table `xBRL-CSV` `.zip` without uploading your vendor register to a cloud portal?

Open **[DORA RoI xBRL-CSV Studio](https://doraroi.cuhuuhoang.com/)** (100% browser-local, zero upload):
- **Free:** Unlimited 15-table validation, EN/DE/FR Excel/CSV auto-mapper, live GLEIF `ISSUED`/`LAPSED`/`INACTIVE` & legal-name drift audit, and Print-to-PDF Readiness Scorecard.
- **Commercial Filing Packs (one-time):** **`$89`** Single Entity · **`$199`** Multi-Entity Group · **`$399`** Consultant Unlimited.
