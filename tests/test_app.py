import importlib.util
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class LabManagerTests(unittest.TestCase):
    def setUp(self):
        self.original_cwd = Path.cwd()
        self.temporary_directory = tempfile.TemporaryDirectory(
            prefix=".labmanager-test-", dir=PROJECT_ROOT
        )
        self.app_directory = Path(self.temporary_directory.name)
        shutil.copy2(PROJECT_ROOT / "app.py", self.app_directory / "app.py")
        shutil.copytree(PROJECT_ROOT / "templates", self.app_directory / "templates")
        shutil.copytree(PROJECT_ROOT / "static", self.app_directory / "static")

        self.module_name = f"labmanager_test_app_{id(self)}"
        spec = importlib.util.spec_from_file_location(
            self.module_name, self.app_directory / "app.py"
        )
        self.app_module = importlib.util.module_from_spec(spec)
        sys.modules[self.module_name] = self.app_module
        os.chdir(self.app_directory)
        spec.loader.exec_module(self.app_module)
        self.app_module.app.config["TESTING"] = True
        self.client = self.app_module.app.test_client()

    def tearDown(self):
        self.client = None
        os.chdir(self.original_cwd)
        sys.modules.pop(self.module_name, None)
        self.temporary_directory.cleanup()

    def query(self, statement, parameters=()):
        connection = sqlite3.connect(self.app_module.DATABASE)
        try:
            return connection.execute(statement, parameters).fetchall()
        finally:
            connection.close()

    def test_pages_and_health_check(self):
        for route in ("/", "/patients", "/samples", "/results", "/health"):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 200)
        self.assertEqual(self.client.get("/health").get_json(), {"status": "ok"})

    def test_patient_creation_and_duplicate_code_validation(self):
        response = self.client.post(
            "/patients",
            data={"patient_code": "TEST-P-001", "full_name": "Test patient"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.query("SELECT COUNT(*) FROM patients WHERE patient_code = ?", ("TEST-P-001",))[0][0],
            1,
        )

        duplicate = self.client.post(
            "/patients",
            data={"patient_code": "TEST-P-001", "full_name": "Duplicate"},
        )
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(
            self.query("SELECT COUNT(*) FROM patients WHERE patient_code = ?", ("TEST-P-001",))[0][0],
            1,
        )

    def test_sample_and_result_creation_completes_sample(self):
        patient_id = self.query(
            "SELECT id FROM patients WHERE patient_code = ?", ("DEMO-001",)
        )[0][0]
        response = self.client.post(
            "/samples",
            data={
                "sample_code": "TEST-S-001",
                "patient_id": str(patient_id),
                "sample_type": "blood",
            },
        )
        self.assertEqual(response.status_code, 302)
        sample_id = self.query(
            "SELECT id FROM samples WHERE sample_code = ?", ("TEST-S-001",)
        )[0][0]

        response = self.client.post(
            "/results",
            data={
                "sample_id": str(sample_id),
                "test_name": "Hemoglobin",
                "value": "14",
                "unit": "g/dL",
                "reference_min": "12",
                "reference_max": "16",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.query("SELECT COUNT(*) FROM results WHERE sample_id = ?", (sample_id,))[0][0],
            1,
        )
        self.assertEqual(
            self.query("SELECT status FROM samples WHERE id = ?", (sample_id,))[0][0],
            "تکمیل‌شده",
        )

    def test_invalid_reference_range_is_not_saved(self):
        sample_id = self.query("SELECT id FROM samples WHERE sample_code = ?", ("S-1001",))[0][0]
        response = self.client.post(
            "/results",
            data={
                "sample_id": str(sample_id),
                "test_name": "Invalid range",
                "value": "14",
                "reference_min": "20",
                "reference_max": "10",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.query("SELECT COUNT(*) FROM results WHERE test_name = ?", ("Invalid range",))[0][0],
            0,
        )

    def test_result_status_respects_reference_range(self):
        status = self.app_module.result_status
        self.assertEqual(
            status({"value": 11.9, "reference_min": 12.0, "reference_max": 16.0}),
            "پایین‌تر از محدوده",
        )
        self.assertEqual(
            status({"value": 16.1, "reference_min": 12.0, "reference_max": 16.0}),
            "بالاتر از محدوده",
        )
        self.assertEqual(
            status({"value": 14.0, "reference_min": 12.0, "reference_max": 16.0}),
            "طبیعی",
        )


if __name__ == "__main__":
    unittest.main()

