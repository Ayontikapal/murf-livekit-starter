import unittest
import json
import os
import sys

# Add src to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from db import init_db, get_caller, upsert_caller

class TestCallerMemoryDB(unittest.TestCase):
    def setUp(self):
        init_db()

    def test_save_and_lookup_caller(self):
        user_id = "test_user_99"
        name = "Ramesh Kumar"
        lang = "Hinglish"
        facts = {
            "target_role": "Python Backend Developer",
            "current_level": "Intermediate",
            "topics_covered": "REST APIs, System Design",
            "mistakes_noted": "Needs clearer STAR framework delivery"
        }

        # 1. Upsert caller
        saved = upsert_caller(user_id=user_id, name=name, language_preference=lang, facts=facts)
        self.assertEqual(saved["user_id"], user_id)
        self.assertEqual(saved["name"], name)
        self.assertEqual(saved["facts"]["target_role"], "Python Backend Developer")

        # 2. Lookup caller
        fetched = get_caller(user_id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched["name"], name)
        self.assertEqual(fetched["language_preference"], lang)
        self.assertEqual(fetched["facts"]["current_level"], "Intermediate")
        self.assertIn("last_interaction", fetched)

    def test_human_escalations(self):
        from db import save_escalation, get_open_escalations
        user_id = "test_user_77"
        caller_name = "Ayontika Pal"
        reason = "learner_distress"
        summary = "Learner reported feeling overwhelmed with System Design questions. Needs human teacher."
        
        esc = save_escalation(
            user_id=user_id,
            caller_name=caller_name,
            reason_category=reason,
            summary=summary,
            urgency="High",
            language_preference="Hinglish",
            follow_up_method="Phone Call"
        )
        self.assertTrue(esc["reference_id"].startswith("ESC-"))
        self.assertEqual(esc["caller_name"], caller_name)
        self.assertEqual(esc["urgency"], "High")

        open_tickets = get_open_escalations()
        self.assertTrue(len(open_tickets) > 0)
        self.assertEqual(open_tickets[0]["reference_id"], esc["reference_id"])

    def test_record_call_log(self):
        from db import record_call_log
        import sqlite3
        res = record_call_log(call_id="call_test_001", user_id="user_101", outcome="SUCCESS", reason="Completed practice exercise", duration_seconds=45)
        self.assertEqual(res["outcome"], "SUCCESS")
        
        with sqlite3.connect("caller_memory.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT outcome, reason FROM call_logs WHERE call_id = ?", ("call_test_001",))
            row = cursor.fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row[0], "SUCCESS")
            self.assertEqual(row[1], "Completed practice exercise")

if __name__ == "__main__":
    unittest.main()
