import sqlite3
import json
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any

import os

logger = logging.getLogger("db")

# Use single absolute DB path so root & backend invocations always write to the exact same file
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "caller_memory.db")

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
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS escalations (
                reference_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                caller_name TEXT NOT NULL,
                reason_category TEXT NOT NULL,
                summary TEXT NOT NULL,
                urgency TEXT DEFAULT 'Medium',
                language_preference TEXT DEFAULT 'Hinglish',
                follow_up_method TEXT DEFAULT 'Phone Call',
                status TEXT DEFAULT 'OPEN',
                created_at TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS call_logs (
                call_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                outcome TEXT NOT NULL,
                reason TEXT,
                duration_seconds INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)
        # Ensure column exists for backwards compatibility
        try:
            cursor.execute("ALTER TABLE caller_memory ADD COLUMN opt_out TEXT DEFAULT 'false'")
        except sqlite3.OperationalError:
            pass  # Column already exists
        conn.commit()
        logger.info("SQLite database initialized successfully.")

def record_call_log(call_id: str, user_id: str, outcome: str, reason: str = "", duration_seconds: int = 0) -> Dict[str, Any]:
    """Record the outcome of a voice call session (SUCCESS or FAILED)."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO call_logs (call_id, user_id, outcome, reason, duration_seconds, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(call_id) DO UPDATE SET
                outcome = excluded.outcome,
                reason = excluded.reason,
                duration_seconds = excluded.duration_seconds
        """, (call_id, user_id, outcome, reason, duration_seconds, now_iso))
        conn.commit()
    logger.info(f"Recorded call log {call_id}: outcome={outcome}, reason={reason}")
    return {
        "call_id": call_id,
        "user_id": user_id,
        "outcome": outcome,
        "reason": reason,
        "duration_seconds": duration_seconds,
        "created_at": now_iso
    }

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

def save_escalation(
    user_id: str,
    caller_name: str,
    reason_category: str,
    summary: str,
    urgency: str = "Medium",
    language_preference: str = "Hinglish",
    follow_up_method: str = "Phone Call"
) -> Dict[str, Any]:
    """Save a human escalation request to SQLite database and generate a reference ID."""
    import uuid
    ref_id = f"ESC-{uuid.uuid4().hex[:6].upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO escalations (reference_id, user_id, caller_name, reason_category, summary, urgency, language_preference, follow_up_method, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
        """, (ref_id, user_id, caller_name, reason_category, summary, urgency, language_preference, follow_up_method, now_iso))
        conn.commit()

    logger.info(f"Escalation ticket saved: {ref_id} for {caller_name}")
    return {
        "reference_id": ref_id,
        "user_id": user_id,
        "caller_name": caller_name,
        "reason_category": reason_category,
        "summary": summary,
        "urgency": urgency,
        "language_preference": language_preference,
        "follow_up_method": follow_up_method,
        "status": "OPEN",
        "created_at": now_iso
    }

def get_open_escalations():
    """Fetch open human escalation requests from SQLite database."""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT reference_id, user_id, caller_name, reason_category, summary, urgency, language_preference, follow_up_method, status, created_at
            FROM escalations
            ORDER BY created_at DESC
        """)
        rows = cursor.fetchall()
        return [
            {
                "reference_id": r[0],
                "user_id": r[1],
                "caller_name": r[2],
                "reason_category": r[3],
                "summary": r[4],
                "urgency": r[5],
                "language_preference": r[6],
                "follow_up_method": r[7],
                "status": r[8],
                "created_at": r[9]
            }
            for r in rows
        ]

# Ensure DB table exists upon module import
init_db()
