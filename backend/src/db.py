import sqlite3
import json
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any

logger = logging.getLogger("db")

DB_PATH = "caller_memory.db"

def init_db():
    """Initialize SQLite database and create users table if it doesn't exist."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS caller_memory (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                language_preference TEXT DEFAULT 'Hinglish',
                facts TEXT DEFAULT '{}',
                last_interaction TEXT NOT NULL,
                opt_out TEXT DEFAULT 'false'
            )
        """)
        # Ensure column exists for backwards compatibility
        try:
            cursor.execute("ALTER TABLE caller_memory ADD COLUMN opt_out TEXT DEFAULT 'false'")
        except sqlite3.OperationalError:
            pass  # Column already exists
        conn.commit()
        logger.info("SQLite database initialized successfully.")

def get_caller(user_id: str) -> Optional[Dict[str, Any]]:
    """Lookup caller memory by user_id."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT user_id, name, language_preference, facts, last_interaction, opt_out
            FROM caller_memory
            WHERE user_id = ?
        """, (user_id,))
        row = cursor.fetchone()
        if row:
            return {
                "user_id": row[0],
                "name": row[1],
                "language_preference": row[2],
                "facts": json.loads(row[3]) if row[3] else {},
                "last_interaction": row[4],
                "opt_out": row[5] == "true" if len(row) > 5 and row[5] else False
            }
    return None

def set_opt_out(user_id: str, opt_out: bool = True) -> bool:
    """Set opt-out preference for caller."""
    opt_str = "true" if opt_out else "false"
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE caller_memory SET opt_out = ? WHERE user_id = ?
        """, (opt_str, user_id))
        conn.commit()
        return cursor.rowcount > 0

def upsert_caller(user_id: str, name: str, language_preference: str = "Hinglish", facts: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Save or update caller memory."""
    if facts is None:
        facts = {}
    
    # Merge existing facts if user exists
    existing = get_caller(user_id)
    if existing and existing.get("facts"):
        merged_facts = existing["facts"]
        merged_facts.update(facts)
        facts = merged_facts

    now_iso = datetime.now(timezone.utc).isoformat()
    facts_json = json.dumps(facts)

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO caller_memory (user_id, name, language_preference, facts, last_interaction)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                name = excluded.name,
                language_preference = excluded.language_preference,
                facts = excluded.facts,
                last_interaction = excluded.last_interaction
        """, (user_id, name, language_preference, facts_json, now_iso))
        conn.commit()

    return {
        "user_id": user_id,
        "name": name,
        "language_preference": language_preference,
        "facts": facts,
        "last_interaction": now_iso
    }

# Ensure DB table exists upon module import
init_db()
