"""Zero-dependency unittest suite for dora-roi-xbrl (EBA DPM 4.0 validator CLI)."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from dora_roi_xbrl.cli import main as cli_main
from dora_roi_xbrl.demo import SYNTHETIC_LEIS, build_demo_files, build_demo_package_bytes, write_demo_package
from dora_roi_xbrl.lei import compute_valid_lei, validate_lei
from dora_roi_xbrl.loader import UTF8_BOM, load_package_bytes
from dora_roi_xbrl.validator import validate_package, validate_path


def _zip_from_files(root_folder: str | None, files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, data in files.items():
            full = f"{root_folder}/{rel}" if root_folder else rel
            zf.writestr(full, data)
    return buf.getvalue()


def _replace_in_file(files: dict[str, bytes], rel_path: str, old: str, new: str) -> None:
    text = files[rel_path].decode("utf-8")
    assert old in text, f"Expected {old!r} in {rel_path}"
    files[rel_path] = text.replace(old, new, 1).encode("utf-8")


class TestLeiValidation(unittest.TestCase):
    def test_real_gleif_leis_pass(self) -> None:
        self.assertTrue(validate_lei("7LTWFZYICNSX8D621K86").valid)
        self.assertTrue(validate_lei("2549000I2PRQGGIGCA75").valid)

    def test_synthetic_demo_leis_pass(self) -> None:
        for name, lei in SYNTHETIC_LEIS.items():
            res = validate_lei(lei)
            self.assertTrue(res.valid, f"Synthetic LEI {name}={lei} failed: {res.reason}")

    def test_invalid_leis_fail(self) -> None:
        good = compute_valid_lei("529900TESTENTITY01")
        self.assertTrue(validate_lei(good).valid)
        tampered = good[:-1] + str((int(good[-1]) + 1) % 10)
        self.assertFalse(validate_lei(tampered).valid)
        self.assertFalse(validate_lei("SHORT123").valid)
        self.assertFalse(validate_lei("529900TEST-NTITY0100").valid)
        self.assertFalse(validate_lei("").valid)


class TestValidPackages(unittest.TestCase):
    def test_demo_zip_in_memory_passes_cleanly(self) -> None:
        root, zbytes = build_demo_package_bytes()
        report = validate_package(load_package_bytes(zbytes, f"{root}.zip"))
        self.assertTrue(report.valid, [i.to_dict() for i in report.issues])
        self.assertEqual(report.error_count, 0)
        self.assertEqual(report.warning_count, 0)
        self.assertEqual(report.score, 100)
        self.assertEqual(report.populated_tables, 15)

    def test_demo_zip_and_dir_on_disk_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            zip_file = write_demo_package(tmp_path / "demo.zip", as_dir=False)
            rep_zip = validate_path(zip_file)
            self.assertTrue(rep_zip.valid)
            self.assertEqual(rep_zip.score, 100)

            pkg_dir = write_demo_package(tmp_path / "unpacked", as_dir=True)
            # Validate pointing directly at root folder
            rep_dir = validate_path(pkg_dir)
            self.assertTrue(rep_dir.valid)
            self.assertEqual(rep_dir.score, 100)
            # Validate pointing at wrapper parent folder
            rep_parent = validate_path(tmp_path / "unpacked")
            self.assertTrue(rep_parent.valid)
            self.assertEqual(rep_parent.score, 100)


class TestNegativeEbaMutations(unittest.TestCase):
    def test_corrupt_zip_emits_pkg_zip(self) -> None:
        report = validate_package(load_package_bytes(b"not-a-zip-archive", "corrupt.zip"))
        self.assertFalse(report.valid)
        self.assertEqual(report.score, 0)
        ids = {i.rule_id for i in report.issues}
        self.assertIn("EBA-PKG-ZIP", ids)

    def test_missing_single_root_folder_emits_pkg_root(self) -> None:
        _, files = build_demo_files()
        zbytes = _zip_from_files(None, files)
        report = validate_package(load_package_bytes(zbytes, "no_root.zip"))
        self.assertFalse(report.valid)
        self.assertIn("EBA-PKG-ROOT", {i.rule_id for i in report.issues})

        # Also catch ZIP containing only top-level reports/ (no META-INF/ and no root wrapper)
        del files["META-INF/reportPackage.json"]
        report2 = validate_package(load_package_bytes(_zip_from_files(None, files), "reports_only.zip"))
        ids2 = {i.rule_id for i in report2.issues}
        self.assertIn("EBA-PKG-ROOT", ids2)
        self.assertIn("EBA-PKG-01", ids2)

    def test_missing_manifests_and_wrong_extends(self) -> None:
        root, files = build_demo_files()
        del files["META-INF/reportPackage.json"]
        files["reports/report.json"] = json.dumps(
            {
                "documentInfo": {
                    "documentType": "https://xbrl.org/2021/xbrl-csv",
                    "extends": ["https://www.eba.europa.eu/eu/fr/xbrl/crr/fws/dora/4.0/mod/dora.json"],
                }
            }
        ).encode("utf-8")
        report = validate_package(load_package_bytes(_zip_from_files(root, files), "bad_manifests.zip"))
        ids = {i.rule_id for i in report.issues}
        self.assertIn("EBA-PKG-01", ids)
        self.assertIn("EBA-PKG-02", ids)

    def test_utf8_bom_and_lf_line_endings(self) -> None:
        root, files = build_demo_files()
        files["reports/b_01.01.csv"] = UTF8_BOM + files["reports/b_01.01.csv"]
        files["reports/b_99.01.csv"] = files["reports/b_99.01.csv"].replace(b"\r\n", b"\n")
        report = validate_package(load_package_bytes(_zip_from_files(root, files), "bom.zip"))
        self.assertFalse(report.valid)
        ids = {i.rule_id for i in report.issues}
        self.assertIn("EBA-PKG-BOM", ids)
        self.assertIn("EBA-PKG-CRLF", ids)
        # Ensure BOM did not break downstream parsing of b_01.01
        self.assertEqual(next(s for s in report.table_summaries if s.table_id == "b_01.01").row_count, 1)

    def test_error_714_entity_id_mismatch(self) -> None:
        root, files = build_demo_files()
        other_lei = compute_valid_lei("529900DIFFERENT001")
        _replace_in_file(files, "reports/parameters.csv", SYNTHETIC_LEIS["parent_bank"], other_lei)
        report = validate_package(load_package_bytes(_zip_from_files(root, files), "err714.zip"))
        self.assertFalse(report.valid)
        self.assertIn("EBA-ERR-714", {i.rule_id for i in report.issues})

    def test_error_807_broken_foreign_keys(self) -> None:
        root, files = build_demo_files()
        _replace_in_file(files, "reports/b_02.02.csv", "CTR-2026-SUB-IAAS", "CTR-ORPHAN-999")
        _replace_in_file(files, "reports/b_02.02.csv", "FN-SEPA-PAY-01", "FN-ORPHAN-999")
        report = validate_package(load_package_bytes(_zip_from_files(root, files), "err807.zip"))
        self.assertFalse(report.valid)
        fk_errors = [i for i in report.issues if i.rule_id == "EBA-ERR-807"]
        self.assertGreaterEqual(len(fk_errors), 2)

    def test_error_808_filing_indicators(self) -> None:
        # Case A: optional table marked false while populated, and mandatory table missing
        root, files = build_demo_files()
        _replace_in_file(files, "reports/FilingIndicators.csv", "B_01.03,true", "B_01.03,false")
        _replace_in_file(files, "reports/FilingIndicators.csv", "B_99.01,true\r\n", "")
        report = validate_package(load_package_bytes(_zip_from_files(root, files), "err808.zip"))
        self.assertFalse(report.valid)
        e808 = [i for i in report.issues if i.rule_id == "EBA-ERR-808"]
        self.assertGreaterEqual(len(e808), 2)

        # Case B: template marked true in FilingIndicators but CSV file deleted
        root2, files2 = build_demo_files()
        del files2["reports/b_01.03.csv"]
        report2 = validate_package(load_package_bytes(_zip_from_files(root2, files2), "err808_missing_csv.zip"))
        self.assertFalse(report2.valid)
        self.assertIn("EBA-ERR-808", {i.rule_id for i in report2.issues})

    def test_closed_list_prefixes_and_lei_checksums(self) -> None:
        root, files = build_demo_files()
        _replace_in_file(files, "reports/b_01.01.csv", "eba_GA:LU", "LU")
        _replace_in_file(files, "reports/b_01.01.csv", "eba_CT:x12", "BANK")
        _replace_in_file(files, "reports/b_02.01.csv", "eba_CU:EUR", "EUR")
        _replace_in_file(files, "reports/b_02.01.csv", "eba_CO:x2", "MASTER")
        _replace_in_file(files, "reports/b_02.02.csv", "eba_TA:S17", "eba_TA:S99")
        _replace_in_file(files, "reports/b_02.02.csv", "eba_BT:x28", "Yes")
        _replace_in_file(files, "reports/b_02.02.csv", "eba_ZZ:x797", "FULL")
        _replace_in_file(files, "reports/b_02.02.csv", "2024-03-01", "2026-02-30")
        _replace_in_file(files, "reports/b_05.01.csv", SYNTHETIC_LEIS["cloud_provider"], "529900BADLEICHECK000")
        _replace_in_file(files, "reports/b_05.01.csv", "eba_qCO:qx2001", "BAD_CODETYPE")
        report = validate_package(load_package_bytes(_zip_from_files(root, files), "bad_prefixes.zip"))
        ids = {i.rule_id for i in report.issues}
        for expected in (
            "EBA-GA-01",
            "EBA-CT-01",
            "EBA-CU-01",
            "EBA-CO-01",
            "EBA-TA-01",
            "EBA-BT-01",
            "EBA-ZZ-01",
            "EBA-DATE-01",
            "EBA-LEI-04",
            "EBA-QCO-01",
        ):
            self.assertIn(expected, ids, f"Missing expected rule {expected}; got {sorted(ids)}")

    def test_conditional_rules_vr03_through_vr11_and_duplicate_pk(self) -> None:
        root, files = build_demo_files()
        # VR_03: subsequent contract missing overarching ref
        _replace_in_file(
            files,
            "reports/b_02.01.csv",
            "CTR-2026-SUB-IAAS,eba_CO:x3,CTR-2026-MSA-CLOUD",
            "CTR-2026-SUB-IAAS,eba_CO:x3,",
        )
        # Duplicate PK in b_02.01
        files["reports/b_02.01.csv"] += b"CTR-2026-CORE-01,eba_CO:x1,,eba_CU:EUR,100\r\n"
        # VR_04: end < start in b_02.02
        _replace_in_file(files, "reports/b_02.02.csv", "2028-02-28", "2020-01-01")
        # VR_05A/B/C: data storage Yes missing at-rest / management / sensitiveness
        _replace_in_file(
            files,
            "reports/b_02.02.csv",
            "eba_BT:x28,eba_GA:DE,eba_GA:LU,eba_ZZ:x793",
            "eba_BT:x28,,,",
        )
        # VR_06: branch nature missing branch code
        _replace_in_file(files, "reports/b_04.01.csv", "eba_ZZ:x981,BR-DE-FRA-01", "eba_ZZ:x981,")
        # VR_07: ultimate parent ID missing code type
        _replace_in_file(
            files,
            "reports/b_05.01.csv",
            f",{SYNTHETIC_LEIS['cloud_provider']},eba_qCO:qx2000",
            f",{SYNTHETIC_LEIS['cloud_provider']},",
        )
        # VR_08B: rank 2 subcontractor missing recipient
        _replace_in_file(
            files,
            "reports/b_05.02.csv",
            f",2,{SYNTHETIC_LEIS['cloud_provider']},eba_qCO:qx2000",
            ",2,,",
        )
        # VR_09: critical function missing reason
        _replace_in_file(
            files,
            "reports/b_06.01.csv",
            "Directly supports payment settlement obligations under PSD2 and DORA Art. 3(22).",
            "",
        )
        # VR_11: hardly substitutable missing reason
        _replace_in_file(
            files,
            "reports/b_07.01.csv",
            "Deep core-ledger schema coupling requires 9-month staged migration runbook.",
            "",
        )
        # VR_10: remove CTR-2026-SUB-IAAS assessment from b_07.01
        lines = files["reports/b_07.01.csv"].decode("utf-8").splitlines(keepends=True)
        files["reports/b_07.01.csv"] = "".join(ln for ln in lines if not ln.startswith("CTR-2026-SUB-IAAS,")).encode("utf-8")

        report = validate_package(load_package_bytes(_zip_from_files(root, files), "vr_all.zip"))
        ids = {i.rule_id for i in report.issues}
        for expected in (
            "EBA-PK-01",
            "EBA-VR-03",
            "EBA-VR-04",
            "EBA-VR-05A",
            "EBA-VR-05B",
            "EBA-VR-05C",
            "EBA-VR-06",
            "EBA-VR-07",
            "EBA-VR-08B",
            "EBA-VR-09",
            "EBA-VR-10",
            "EBA-VR-11",
        ):
            self.assertIn(expected, ids, f"Missing expected rule {expected}; got {sorted(ids)}")


class TestCliExitCodesAndJson(unittest.TestCase):
    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_demo_in_memory_and_validate_exit_codes(self) -> None:
        code, stdout, _ = self._run_cli(["demo", "--json"])
        self.assertEqual(code, 0)
        parsed = json.loads(stdout)
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["score"], 100)
        self.assertEqual(parsed["tool"]["studioUrl"], "https://doraroi.cuhuuhoang.com")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            valid_zip = tmp_path / "valid.zip"
            code_w, _, _ = self._run_cli(["demo", "-o", str(valid_zip), "--no-color"])
            self.assertEqual(code_w, 0)
            self.assertTrue(valid_zip.is_file())

            code_v, out_v, _ = self._run_cli(["validate", str(valid_zip), "--no-color"])
            self.assertEqual(code_v, 0)
            self.assertIn("PASS — READY FOR NCA SUBMISSION", out_v)

            # Mutated invalid ZIP -> exit 1
            root, files = build_demo_files()
            files["reports/b_01.01.csv"] = UTF8_BOM + files["reports/b_01.01.csv"]
            bad_zip = tmp_path / "bad_bom.zip"
            bad_zip.write_bytes(_zip_from_files(root, files))
            code_b, out_b, _ = self._run_cli(["validate", str(bad_zip), "--json"])
            self.assertEqual(code_b, 1)
            payload_b = json.loads(out_b)
            self.assertFalse(payload_b["valid"])
            self.assertIn("EBA-PKG-BOM", {i["ruleId"] for i in payload_b["issues"]})

            # Warning-only ZIP (LF endings) -> exit 0 normal, exit 1 --strict
            root2, files2 = build_demo_files()
            files2["reports/b_99.01.csv"] = files2["reports/b_99.01.csv"].replace(b"\r\n", b"\n")
            lf_zip = tmp_path / "lf_warn.zip"
            lf_zip.write_bytes(_zip_from_files(root2, files2))
            c0, _, _ = self._run_cli(["validate", str(lf_zip), "--no-color"])
            self.assertEqual(c0, 0)
            c1, _, _ = self._run_cli(["validate", str(lf_zip), "--strict", "--no-color"])
            self.assertEqual(c1, 1)

            # Non-existent path -> exit 2
            c2, _, _ = self._run_cli(["validate", str(tmp_path / "does_not_exist.zip")])
            self.assertEqual(c2, 2)

    def test_cli_lei_subcommand(self) -> None:
        c0, out0, _ = self._run_cli(["lei", "7LTWFZYICNSX8D621K86", "--json"])
        self.assertEqual(c0, 0)
        self.assertTrue(json.loads(out0)["allValid"])

        c1, out1, _ = self._run_cli(["lei", "529900BADLEICHECK000", "--json"])
        self.assertEqual(c1, 1)
        self.assertFalse(json.loads(out1)["allValid"])


if __name__ == "__main__":
    unittest.main()
