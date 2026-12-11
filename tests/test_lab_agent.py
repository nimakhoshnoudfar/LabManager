import json
import os
import sqlite3
import unittest
from unittest.mock import patch

from lab_agent import AgentUnavailable, _execute_tool, answer_question


class OllamaResponse:
    def __init__(self, value):
        self.payload = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return self.payload


class LabAgentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE patients (
                id INTEGER PRIMARY KEY,
                patient_code TEXT NOT NULL,
                full_name TEXT NOT NULL,
                created_at TEXT NOT NULL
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
            INSERT INTO patients VALUES
                (1, 'DEMO-001', 'نمونه آزمایشی', '2026-01-01');
            INSERT INTO samples VALUES
                (1, 'S-1001', 1, 'خون', '2026-01-01', 'در حال انجام'),
                (2, 'S-1002', 1, 'ادرار', '2026-01-02', 'تکمیل‌شده');
            INSERT INTO results VALUES
                (1, 1, 'هموگلوبین', 10.0, 'g/dL', 12.0, 16.0);
            """
        )

    def tearDown(self):
        self.db.close()

    def test_agent_calls_read_only_data_tool_then_answers(self):
        responses = [
            OllamaResponse(
                {
                    "message": {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "get_lab_overview",
                                    "arguments": {},
                                }
                            }
                        ],
                    }
                }
            ),
            OllamaResponse(
                {"message": {"role": "assistant", "content": "یک مراجع ثبت شده است."}}
            ),
        ]
        with patch.dict(
            os.environ,
            {"LABMANAGER_OLLAMA_URL": "http://127.0.0.1:11434"},
        ), patch("lab_agent.urlopen", side_effect=responses) as ollama:
            answer = answer_question(self.db, "آمار آزمایشگاه چیست؟")

        self.assertEqual(answer, "یک مراجع ثبت شده است.")
        self.assertEqual(ollama.call_count, 2)
        follow_up = json.loads(ollama.call_args_list[1].args[0].data)
        tool_message = follow_up["messages"][-1]
        self.assertEqual(tool_message["role"], "tool")
        self.assertEqual(tool_message["tool_name"], "get_lab_overview")
        self.assertIn('"patients": 1', tool_message["content"])

    def test_sample_lookup_uses_bound_code_and_returns_results(self):
        result = _execute_tool(self.db, "lookup_sample", {"sample_code": "s-1001"})
        self.assertTrue(result["found"])
        self.assertEqual(result["sample"]["status"], "در حال انجام")
        self.assertEqual(result["results"][0]["test_name"], "هموگلوبین")

    def test_unregistered_write_tool_is_rejected(self):
        with self.assertRaises(ValueError):
            _execute_tool(self.db, "delete_patient", {"patient_code": "DEMO-001"})
        self.assertEqual(
            self.db.execute("SELECT COUNT(*) FROM patients").fetchone()[0], 1
        )

    def test_remote_model_endpoint_is_rejected(self):
        with patch.dict(
            os.environ,
            {"LABMANAGER_OLLAMA_URL": "https://example.com"},
        ), patch("lab_agent.urlopen") as ollama:
            with self.assertRaises(AgentUnavailable):
                answer_question(self.db, "سلام")
        ollama.assert_not_called()

    def test_cloud_model_is_rejected(self):
        with patch.dict(os.environ, {"LABMANAGER_OLLAMA_MODEL": "qwen3:30b-cloud"}), patch(
            "lab_agent.urlopen"
        ) as ollama:
            with self.assertRaises(AgentUnavailable):
                answer_question(self.db, "سلام")
        ollama.assert_not_called()

    def test_empty_question_does_not_call_model(self):
        with patch("lab_agent.urlopen") as ollama:
            self.assertIn("پرسشت", answer_question(self.db, "  "))
        ollama.assert_not_called()


if __name__ == "__main__":
    unittest.main()
