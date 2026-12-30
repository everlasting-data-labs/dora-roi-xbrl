# dora-roi-xbrl

**Zero-dependency Python 3.10+ pre-submission validator CLI for EU DORA Register of Information (RoI) EBA DPM 4.0 `xBRL-CSV` report packages** (Commission Implementing Regulation (EU) 2024/2956).

Catch **EBA Error 714**, **Error 807**, **Error 808**, UTF-8 BOM corruption, invalid ISO 17442 LEI MOD 97-10 checksums, malformed EBA closed-list prefixes, and cross-table conditional errors (`VR_01`–`VR_12`) locally in milliseconds — in your terminal or CI/CD pipeline — before uploading to CSSF, AFM, BaFin, CBI, or any EU National Competent Authority (NCA) portal.

> **Need to convert Excel (`.xlsx`) / CSVs into a compliant 15-table `xBRL-CSV` `.zip` or bulk-verify vendor LEIs against GLEIF?**  
> Use our companion **100% browser-local** studio at **[doraroi.cuhuuhoang.com](https://doraroi.cuhuuhoang.com)** — zero server upload of your vendor register, 1-click formatting auto-fix, live GLEIF LEI lookup, and complete 15-table commercial filing packs (`$89` Single Entity / `$199` Multi-Entity Group / `$399` Consultant Unlimited).

---

## Why `dora-roi-xbrl`?

- **Zero runtime dependencies** — pure Python 3.10+ standard library only (`zipfile`, `csv`, `json`, `re`, `datetime`). Runs air-gapped with `--network=none` and read-only filesystems.
- **Full 15-table EBA DPM 4.0 coverage** — validates all templates from `b_01.01.csv` through `b_99.01.csv` plus XBRL Report Packages 1.0 manifests.
- **CI/CD native** — deterministic exit codes (`0` pass, `1` validation failure, `2` I/O/usage error), `--json` machine-readable output, and `--strict` warning gating.
- **100% offline & NDA-safe** — your confidential ICT third-party register never leaves your machine.

---

## Installation

```bash
pip install dora-roi-xbrl
```

Or run directly from source with zero installation:

```bash
PYTHONPATH=src python3 -m dora_roi_xbrl --help
```

---

## Quickstart

### 1. Validate an EBA `xBRL-CSV` `.zip` or unpacked directory

```bash
# Human-readable 15-table summary + diagnostics
dora-roi validate ./529900N0RD1CPAY00144.CON_LU_DORA010100_DORA_2026-12-31_20261231120000000.zip

# Validate an unpacked folder directly
dora-roi validate ./unpacked-dora-package/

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

## Validation Rules Implemented (EBA DPM 4.0 / ITS (EU) 2024/2956)

| Category | Rule IDs | What Is Checked |
| :--- | :--- | :--- |
| **Package Structure & Encoding** | `EBA-PKG-ZIP`, `EBA-PKG-ROOT`, `EBA-PKG-UTF8`, `EBA-PKG-BOM`, `EBA-PKG-CRLF`, `EBA-PKG-CASE`, `EBA-CSV-HDR` | Valid ZIP CRC-32, zip-slip protection, single top-level root folder (XBRL Report Packages 1.0), strict UTF-8 **no BOM**, CRLF warnings, canonical lowercase filenames (`b_01.01.csv`–`b_99.01.csv`) and `c0010`…`c0180` headers. |
| **OIM JSON Manifests** | `EBA-PKG-01`, `EBA-PKG-02`, `EBA-PKG-03` | `META-INF/reportPackage.json` (`https://xbrl.org/report-package/2023`), `reports/report.json` (`https://xbrl.org/2021/xbrl-csv` extending `http://www.eba.europa.eu/eu/fr/xbrl/crr/fws/dora/4.0/mod/dora.json`), `reports/parameters.csv`. |
| **EBA Error 714** | `EBA-ERR-714`, `EBA-PARAM-03..05` | `parameters.csv` `entityID` format (`rs:<LEI>.<IND\|CON>`), ISO 17442 LEI checksum, and exact match against `b_01.01.c0010`; valid `refPeriod` and `iso4217:<CCY>`. |
| **EBA Error 807** | `EBA-ERR-807` | All cross-table foreign keys across `b_01.02` ↔ `b_01.03` ↔ `b_02.01` ↔ `b_02.02` ↔ `b_02.03` ↔ `b_03.01` ↔ `b_03.02` ↔ `b_03.03` ↔ `b_04.01` ↔ `b_05.01` ↔ `b_05.02` ↔ `b_06.01` ↔ `b_07.01`. |
| **EBA Error 808** | `EBA-ERR-808` | `reports/FilingIndicators.csv` presence, exact `templateID,reported` schema, all 15 templates `B_01.01`–`B_99.01`, mandatory tables marked `true`, consistency between `reported=true/false` and CSV file/row presence. |
| **ISO 17442 LEI MOD 97-10** | `EBA-LEI-01..06` | Offline ISO/IEC 7064 MOD 97-10 checksum verification across financial entities, parent undertakings, direct ICT providers (`eba_qCO:qx2000`), subcontractors, and signatories. |
| **EBA Closed-List Prefixes** | `EBA-GA-01..02`, `EBA-CU-01..02`, `EBA-CT-01`, `EBA-CO-01`, `EBA-QCO-01`, `EBA-TA-01`, `EBA-BT-01`, `EBA-ZZ-01`, `EBA-DATE-01`, `EBA-NUM-01`, `EBA-INT-01` | Strict prefixes `eba_GA:<ISO-3166-1-alpha-2>`, `eba_CU:<ISO-4217>`, `eba_CT:x*`, `eba_CO:x1\|x2\|x3`, `eba_qCO:qx2000..qx2005`, Annex III `eba_TA:S01..S19`, `eba_BT:x28\|x29\|x21`, `eba_ZZ:x*`, ISO 8601 dates (incl. `9999-12-31`). |
| **Conditional Rules & PKs** | `EBA-TBL-01`, `EBA-REQ-01`, `EBA-PK-01`, `EBA-VR-001`, `EBA-VR-01..12` | Duplicate PKs, `B_01.01` singleton + inclusion in `B_01.02` (`VR_01`), date order (`VR_02`, `VR_04`), subsequent contract overarching ref (`VR_03`), data storage `eba_BT:x28` requiring `c0150/c0160/c0170` (`VR_05A–C`), branch code (`VR_06`), parent code type (`VR_07`), supply-chain rank & subcontractor recipient (`VR_08A/B`), critical function reason (`VR_09`), mandatory `B_07.01` assessment for Critical/Important Functions (`VR_10`), non-substitutable reason (`VR_11`), contract completeness warnings (`VR_12A–C`). |

---

## CI/CD Integration (GitHub Actions)

```yaml
- name: Validate DORA RoI xBRL-CSV package
  run: |
    pip install dora-roi-xbrl
    dora-roi validate ./dist/dora_roi_2026-12-31.zip --strict --json > dora-audit.json
```

Exit codes:
- `0` — Valid package (zero blocking errors; zero warnings when `--strict` is set)
- `1` — One or more validation failures detected
- `2` — Missing path or unreadable I/O error

---

## Python Library API

```python
from dora_roi_xbrl import validate_lei, validate_path

report = validate_path("path/to/dora_roi_package.zip")
print(f"valid={report.valid} score={report.score}/100 errors={report.error_count}")
for issue in report.issues:
    print(f"[{issue.severity.upper()}] {issue.rule_id} {issue.table}: {issue.message}")

assert validate_lei("7LTWFZYICNSX8D621K86").valid
```

---

## Open-Source CLI vs. DORA RoI xBRL-CSV Studio

| Capability | `dora-roi-xbrl` CLI (MIT, Free) | [DORA RoI Studio](https://doraroi.cuhuuhoang.com) (Browser-Local) |
| :--- | :---: | :---: |
| Validate `.zip` & unpacked `xBRL-CSV` dirs (all 15 tables) | Yes | Yes (Free) |
| ISO 17442 LEI MOD 97-10 checksums & CI/CD `--json` | Yes | Yes (Free) |
| Import multi-sheet Excel (`.xlsx`) & auto-convert serial dates | — | Yes (Free) |
| 1-click Auto-Fix formatting (`eba_GA:`, `eba_CU:`, `eba_BT:`) | — | Yes (Free) |
| Live GLEIF Global LEI Index bulk lookup & `B_05.01` auto-fill | — | Yes (Free) |
| Full 15-table NCA submission `xBRL-CSV` `.zip` packaging (CSSF / AFM / BaFin / CBI / EBA) | — | Commercial Packs (`$89` / `$199` / `$399`) |

---

## Disclaimer & License

Independent open-source technical validation tool built strictly against Commission Implementing Regulation (EU) 2024/2956 and EBA Reporting Framework 4.0. Not affiliated with the EBA or any EU National Competent Authority. Always verify final submissions in your NCA test portal.

Released under the [MIT License](LICENSE) by **Everlasting Data Labs**.
