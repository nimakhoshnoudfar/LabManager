import sqlite3
import unittest

from lab_agent import answer_question


class LabAgentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE patients (
                id INTEGER PRIMARY KEY,
                patient_code TEXT NOT NULL,
                full_name TEXT NOT NULL
            );
            CREATE TABLE samples (
                id INTEGER PRIMARY KEY,
                sample_code TEXT NOT NULL,
                patient_id INTEGER NOT NULL,
                sample_type TEXT NOT NULL,
                collected_at TEXT NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE results (
                id INTEGER PRIMARY KEY,
                sample_id INTEGER NOT NULL,
                test_name TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL,
                reference_min REAL,
                reference_max REAL
            );
            INSERT INTO patients VALUES (1, 'DEMO-001', 'نمونه آزمایشی');
            INSERT INTO samples VALUES
                (1, 'S-1001', 1, 'خون', '2026-01-01', 'در حال انجام'),
                (2, 'S-1002', 1, 'ادرار', '2026-01-02', 'تکمیل‌شده');
            INSERT INTO results VALUES
                (1, 1, 'هموگلوبین', 10.0, 'g/dL', 12.0, 16.0);
            """
        )

    def tearDown(self):
        self.db.close()

    def test_counts_waiting_samples(self):
        answer = answer_question(self.db, "چند نمونه در حال انجام است؟")
        self.assertIn("1 نمونه", answer)

    def test_sample_code_returns_record_and_reference_comparison(self):
        answer = answer_question(self.db, "وضعیت نمونه S-1001 چیست؟")
        self.assertIn("در حال انجام", answer)
        self.assertIn("هموگلوبین", answer)
        self.assertIn("پایین‌تر از محدوده", answer)

    def test_abnormal_summary_disclaims_medical_diagnosis(self):
        answer = answer_question(self.db, "نتایج خارج از محدوده را بگو")
        self.assertIn("1 نتیجه", answer)
        self.assertIn("تشخیص پزشکی نیست", answer)


if __name__ == "__main__":
    unittest.main()
