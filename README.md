# dora-roi-xbrl

[![PyPI version](https://img.shields.io/pypi/v/dora-roi-xbrl.svg)](https://pypi.org/project/dora-roi-xbrl/)
[![GHCR Container](https://img.shields.io/badge/GHCR-ghcr.io%2Feverlasting--data--labs%2Fdora--roi--xbrl-2496ED?logo=docker&logoColor=white)](https://github.com/everlasting-data-labs/dora-roi-xbrl/pkgs/container/dora-roi-xbrl)
[![GitHub Actions Marketplace](https://img.shields.io/badge/GitHub%20Marketplace-DORA%20RoI%20xBRL--CSV%20Validator-2088FF?logo=githubactions&logoColor=white)](https://github.com/marketplace/actions/dora-roi-xbrl-csv-validator-eba-dpm-4-0)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Zero-dependency Python 3.10+ pre-submission validator CLI & GitHub Action for EU DORA Register of Information (RoI) EBA DPM 4.0 (Errata 5) `xBRL-CSV` report packages** (Commission Implementing Regulation (EU) 2024/2956).

Catch **EBA Error 714**, **Error 805**, **Error 807**, **Error 808**, UTF-8 BOM corruption, invalid ISO 17442 LEI MOD 97-10 checksums, EUID/LEI code-type mismatches (`EBA-QCO-02`), malformed EBA closed-list prefixes, and cross-table conditional errors (`VR_01`–`VR_12`) offline in milliseconds — directly in GitHub Actions (with **SARIF 2.1.0 Code Scanning** & rich Step Summary tables) or your terminal before uploading to BaFin, CSSF, ACPR, DNB/AFM, CBI, or any EU National Competent Authority (NCA) portal.

> **Need to convert Excel (`.xlsx`) / CSVs into a compliant 15-table `xBRL-CSV` `.zip` or bulk-verify vendor LEIs against GLEIF (`ISSUED` / `LAPSED` / `INACTIVE`)?**  
> Use our companion **100% browser-local** studio at **[doraroi.cuhuuhoang.com](https://doraroi.cuhuuhoang.com/)** — zero server upload of your vendor register, EN/DE/FR Excel auto-mapper, live GLEIF LEI drift audit, free Print-to-PDF Readiness Scorecard, and complete 15-table commercial filing packs (`$89` Single Entity / `$199` Multi-Entity Group / `$399` Consultant Unlimited).

---

## GitHub Action (CI/CD Compliance Gate + SARIF 2.1.0 Code Scanning)

Run offline EBA DPM 4.0 `xBRL-CSV` pre-submission checks on every PR, release, or scheduled audit — zero external network calls, zero third-party packages, rich 15-table Markdown Step Summary, and optional **SARIF 2.1.0** upload into **GitHub Security → Code Scanning Alerts**.

### Option A: One-Step GitHub Action with SARIF 2.1.0 Code Scanning Upload

```yaml
name: EU DORA RoI xBRL-CSV Pre-Submission Gate
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read
  security-events: write # Required only when upload-sarif: "true"

jobs:
  dora-roi-validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Validate DORA RoI xBRL-CSV package (EBA DPM 4.0)
        id: dora
        uses: everlasting-data-labs/dora-roi-xbrl@v0.2.0
        with:
          path: ./dist/dora_roi_2026-12-31.zip
          strict: "false" # Set "true" to fail on non-blocking warnings (e.g. LF endings)
          fail-on-error: "true"
          sarif-output: dora-roi-results.sarif
          upload-sarif: "true"
```

### Option B: Quick Smoke-Test Using Built-In 15-Table Demo Package

```yaml
- name: Verify DORA RoI validator gate (synthetic 15-table EU bank demo)
  uses: everlasting-data-labs/dora-roi-xbrl@v0.2.0
  with:
    path: demo
    strict: "true"
```

### Action Inputs & Outputs

| Input | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `path` | Yes | — | Path to EBA `xBRL-CSV` `.zip` archive or unpacked directory (or `demo` for built-in 15-table self-test) |
| `strict` | No | `"false"` | Fail on EBA warnings in addition to blocking errors |
| `fail-on-error` | No | `"true"` | Exit `1` on validation failure (set `"false"` for advisory mode) |
| `sarif-output` | No | `""` | Write SARIF 2.1.0 report to this file path (e.g. `dora-roi-results.sarif`) |
| `upload-sarif` | No | `"false"` | Automatically upload SARIF 2.1.0 alerts via `github/codeql-action/upload-sarif@v3` |
| `sarif-category` | No | `"dora-roi-xbrl"` | Category ID when validating multiple legal entities in one repo |
| `json-output` | No | `""` | Write machine-readable JSON validation report to this file path |
| `python-version` | No | `"3.12"` | Python 3.10+ runtime version |

**Outputs:** `valid` (`true`|`false`), `verdict` (`PASS`|`FAIL`), `score` (`0`–`100`), `errors`, `warnings`, `populated-tables` (`0`–`15`), `total-rows`, `sarif-file`, `json-file`.

---

## Why `dora-roi-xbrl`?

- **Zero runtime dependencies** — pure Python 3.10+ standard library only (`zipfile`, `csv`, `json`, `re`, `datetime`, `hashlib`). Runs air-gapped with `--network=none` and read-only filesystems.
- **Full 15-table EBA DPM 4.0 (Errata 5) coverage** — validates all templates from `b_01.01.csv` through `b_99.01.csv` plus XBRL Report Packages 1.0 manifests.
- **CI/CD & Code Scanning native** — deterministic exit codes (`0` pass, `1` validation failure, `2` I/O/usage error), `--json`, `--sarif`, `--summary-out`, and `--strict`.
- **100% offline & NDA-safe** — your confidential ICT third-party register never leaves your runner or laptop.

---

## Zero-Install Docker Container (`ghcr.io` — Air-Gapped, GitLab CI, Jenkins & Audit Laptops)

For banks, insurers, and compliance teams that **ban `pip install` or local Python runtimes** on audit laptops or enterprise runners, run the official hardened non-root Alpine multi-arch (`linux/amd64`, `linux/arm64`) container directly with zero network access:

```bash
# Validate a local DORA RoI xBRL-CSV .zip or unpacked folder (read-only mount, zero network)
docker run --rm --network=none --read-only \
  -v "$PWD:/data:ro" \
  ghcr.io/everlasting-data-labs/dora-roi-xbrl:latest \
  validate /data/dora_roi_2026-12-31.zip --strict --json

# Self-test with built-in 15-table synthetic EU bank demo (zero disk writes)
docker run --rm --network=none --read-only \
  ghcr.io/everlasting-data-labs/dora-roi-xbrl:latest demo

# Verify ISO 17442 LEI MOD 97-10 checksums offline
docker run --rm --network=none --read-only \
  ghcr.io/everlasting-data-labs/dora-roi-xbrl:latest lei 7LTWFZYICNSX8D621K86
```

**GitLab CI / Jenkins / Azure DevOps snippet:**

```yaml
dora-roi-validate:
  image:
    name: ghcr.io/everlasting-data-labs/dora-roi-xbrl:v0.2.0
    entrypoint: [""]
  script:
    - dora-roi validate ./dist/dora_roi_2026-12-31.zip --strict --json-out dora-report.json --sarif dora-roi.sarif
```

> Hardened by default: `USER 65534:65534` (`nobody`), pre-compiled stdlib bytecode, `pip` stripped, `--read-only` & `--cap-drop=ALL` compatible.

---

## CLI Installation

```bash
pip install dora-roi-xbrl
```

Or run directly from source with zero installation:

```bash
PYTHONPATH=src python3 -m dora_roi_xbrl --help
```

---

## CLI Quickstart

### 1. Validate an EBA `xBRL-CSV` `.zip` or unpacked directory

```bash
# Human-readable 15-table summary + diagnostics
dora-roi validate ./529900N0RD1CPAY00144.CON_LU_DORA010100_DORA_2026-12-31_20261231120000000.zip

# Validate an unpacked folder directly + emit SARIF 2.1.0 & Markdown summary
dora-roi validate ./unpacked-dora-package/ --sarif dora-roi.sarif --summary-out dora-summary.md

# CI/CD JSON output + fail on warnings
dora-roi validate ./filing.zip --json --strict
```

### 2. Run the built-in 15-table synthetic EU demo

```bash
# In-memory generation & self-validation (zero disk writes)
dora-roi demo

# Write a valid 15-table EBA DPM 4.0 demo .zip to disk
dora-roi demo -o ./dora-roi-demo.zip
dora-roi validate ./dora-roi-demo.zip
```

### 3. Verify ISO 17442 LEI checksums offline

```bash
dora-roi lei 7LTWFZYICNSX8D621K86 2549000I2PRQGGIGCA75
dora-roi lei 529900BADLEICHECK000 --json
```

---

## Validation Rules Implemented (EBA DPM 4.0 Errata 5 / ITS (EU) 2024/2956)

| Category | Rule IDs | What Is Checked |
| :--- | :--- | :--- |
| **Package Structure & Encoding** | `EBA-PKG-ZIP`, `EBA-PKG-ROOT`, `EBA-PKG-UTF8`, `EBA-PKG-BOM`, `EBA-PKG-CRLF`, `EBA-PKG-CASE`, `EBA-CSV-HDR` | Valid ZIP CRC-32, zip-slip protection, single top-level root folder (XBRL Report Packages 1.0), strict UTF-8 **no BOM**, CRLF warnings, canonical lowercase filenames (`b_01.01.csv`–`b_99.01.csv`) and `c0010`…`c0180` headers. |
| **OIM JSON Manifests** | `EBA-PKG-01`, `EBA-PKG-02`, `EBA-PKG-03` | `META-INF/reportPackage.json` (`https://xbrl.org/report-package/2023`), `reports/report.json` (`https://xbrl.org/2021/xbrl-csv` extending `http://www.eba.europa.eu/eu/fr/xbrl/crr/fws/dora/4.0/mod/dora.json`), `reports/parameters.csv`. |
| **EBA Error 714** | `EBA-ERR-714`, `EBA-PARAM-03..05` | `parameters.csv` `entityID` format (`rs:<LEI>.<IND\|CON>`), ISO 17442 LEI checksum, and exact match against `b_01.01.c0010`; valid `refPeriod` and `iso4217:<CCY>`. |
| **EBA Error 805 (Errata 5)** | `EBA-ERR-805` | Blank open-table primary keys and `.IND` vs `.CON` entity-scope consistency (`IND` filing cannot list multiple entities in `B_01.02`). |
| **EBA Error 807** | `EBA-ERR-807` | All cross-table foreign keys across `b_01.02` ↔ `b_01.03` ↔ `b_02.01` ↔ `b_02.02` ↔ `b_02.03` ↔ `b_03.01` ↔ `b_03.02` ↔ `b_03.03` ↔ `b_04.01` ↔ `b_05.01` ↔ `b_05.02` ↔ `b_06.01` ↔ `b_07.01`. |
| **EBA Error 808 & `B_01.03`** | `EBA-ERR-808`, `EBA-WARN-B0103` | `reports/FilingIndicators.csv` schema, all 15 templates `B_01.01`–`B_99.01`, mandatory tables marked `true`, consistency between `reported=true/false` and CSV files, plus non-blocking `B_01.03` empty-branch soft-warning (BaFin/EBA Errata 5 guidance). |
| **ISO 17442 LEI & EUID Pairing** | `EBA-LEI-01..06`, `EBA-QCO-02` | Offline ISO/IEC 7064 MOD 97-10 checksum verification across entities, parents, ICT providers, subcontractors, and signatories + EUID/CRN/VAT vs LEI code-type mismatch detection. |
| **EBA Closed-List Prefixes** | `EBA-GA-01..02`, `EBA-CU-01..02`, `EBA-CT-01`, `EBA-CO-01`, `EBA-QCO-01`, `EBA-TA-01`, `EBA-BT-01`, `EBA-ZZ-01`, `EBA-DATE-01`, `EBA-NUM-01`, `EBA-INT-01` | Strict prefixes `eba_GA:<ISO-3166-1-alpha-2>`, `eba_CU:<ISO-4217>`, `eba_CT:x*`, `eba_CO:x1\|x2\|x3`, `eba_qCO:qx2000..qx2005`, Annex III `eba_TA:S01..S19`, `eba_BT:x28\|x29\|x21`, `eba_ZZ:x*`, ISO 8601 dates (incl. `9999-12-31`). |
| **Conditional Rules & PKs** | `EBA-TBL-01`, `EBA-REQ-01`, `EBA-PK-01`, `EBA-VR-001`, `EBA-VR-01..12` | Duplicate PKs, `B_01.01` singleton + inclusion in `B_01.02` (`VR_01`), date order (`VR_02`, `VR_04`), subsequent contract overarching ref (`VR_03`), data storage `eba_BT:x28` requiring `c0150/c0160/c0170` (`VR_05A–C`), branch code (`VR_06`), parent code type (`VR_07`), supply-chain rank & subcontractor recipient (`VR_08A/B`), critical function reason (`VR_09`), mandatory `B_07.01` assessment for Critical/Important Functions (`VR_10`), non-substitutable reason (`VR_11`), contract completeness warnings (`VR_12A–C`). |

See the full **[2027 EBA DPM 4.0 Error Codes & Remediation Guide](docs/eba-error-codes-2027.md)** for `Error 714`, `Error 805`, `Error 807`, `Error 808`, `v4701_m` / GLEIF `LAPSED` LEI fixes, and the Jan 18 – Mar 31, 2027 EU NCA filing calendar.

---

## Python Library API

```python
from dora_roi_xbrl import format_report_sarif, validate_lei, validate_path

report = validate_path("path/to/dora_roi_package.zip")
print(f"valid={report.valid} score={report.score}/100 errors={report.error_count}")
sarif_json = format_report_sarif(report, "0.2.0")

assert validate_lei("7LTWFZYICNSX8D621K86").valid
```

---

## Open-Source CLI & GitHub Action vs. DORA RoI xBRL-CSV Studio

| Capability | `dora-roi-xbrl` CLI & Action (MIT, Free) | [DORA RoI Studio](https://doraroi.cuhuuhoang.com/) (Browser-Local) |
| :--- | :---: | :---: |
| Validate `.zip` & unpacked `xBRL-CSV` dirs (all 15 tables, Errata 5) | Yes | Yes (Free) |
| GitHub Actions Marketplace Gate, SARIF 2.1.0 & Step Summary | Yes | — |
| ISO 17442 LEI MOD 97-10 checksums & CI/CD `--json` | Yes | Yes (Free) |
| EN/DE/FR Flexible Excel (`.xlsx`) / CSV Column Auto-Mapper | — | Yes (Free) |
| Live GLEIF `ISSUED`/`LAPSED`/`INACTIVE` & Legal-Name Drift Audit | — | Yes (Free) |
| Print-to-PDF Pre-Submission Readiness Scorecard & 5 NCA Portal Guides | — | Yes (Free) |
| Full 15-table NCA submission `xBRL-CSV` `.zip` packaging (BaFin / CSSF / ACPR / DNB-AFM / CBI / EBA) | — | Commercial Packs (`$89` / `$199` / `$399`) |

---

## Disclaimer & License

Independent open-source technical validation tool built strictly against Commission Implementing Regulation (EU) 2024/2956 and EBA Reporting Framework 4.0 (Errata 5). Not affiliated with the EBA or any EU National Competent Authority. Always verify final submissions in your NCA test portal.

Released under the [MIT License](LICENSE) by **Everlasting Data Labs**.
