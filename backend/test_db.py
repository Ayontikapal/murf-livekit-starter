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

if __name__ == "__main__":
    unittest.main()
