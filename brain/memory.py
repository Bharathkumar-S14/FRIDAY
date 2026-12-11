
# brain/memory.py

import sqlite3
from datetime import datetime


class FridayMemory:

    def __init__(self, db_path="friday_memory.db"):
        self.db_path = db_path
        self.create_table()

    def create_table(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

    # Save a memory without creating exact duplicates.
    def remember(self, content):

        content = content.strip()

        if not content:
            return False

        with sqlite3.connect(self.db_path) as conn:

            existing = conn.execute(
                "SELECT content FROM memories"
            ).fetchall()

            for row in existing:
                if row[0].casefold() == content.casefold():
                    return False

            conn.execute(
                "INSERT INTO memories (content, created_at) VALUES (?, ?)",
                (content, datetime.now().isoformat())
            )

        return True

    # Retrieve saved memories.
    def recall(self, limit=20):

        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT content FROM memories ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()

        return [row[0] for row in reversed(rows)]

    # Update an existing memory.
    def update_memory(self, old_content, new_content):

        new_content = new_content.strip()

        if not new_content:
            return False

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE memories
                SET content = ?, created_at = ?
                WHERE content = ?
                """,
                (
                    new_content,
                    datetime.now().isoformat(),
                    old_content
                )
            )

        return cursor.rowcount > 0

    # Delete a specific memory.
    def forget(self, content):

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM memories WHERE content = ?",
                (content,)
            )

        return cursor.rowcount > 0

    # Find memories that share words with the query.
    def find(self, query, limit=5):
        import re

        words = [
            w for w in re.findall(r"[a-z0-9]+", query.lower())
            if len(w) > 2
        ]

        if not words:
            return []

        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT content FROM memories"
            ).fetchall()

        scored = []
        for (content,) in rows:
            lowered = content.lower()
            score = sum(1 for w in words if w in lowered)
            if score:
                scored.append((score, content))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [content for _, content in scored[:limit]]

    # Forget the memory that best matches a spoken description.
    def forget_matching(self, query):
        matches = self.find(query, limit=1)

        if matches and self.forget(matches[0]):
            return matches[0]

        return None

    # ---- Conversation history ----
    def _ensure_log(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

    def log_message(self, role, content):
        self._ensure_log()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO conversations (role, content, created_at) "
                "VALUES (?, ?, ?)",
                (role, content, datetime.now().isoformat())
            )

    # Messages saved before a given time (i.e. earlier sessions).
    def past_messages(self, before, limit=20):
        self._ensure_log()
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT role, content FROM conversations "
                "WHERE created_at < ? ORDER BY id DESC LIMIT ?",
                (before, limit)
            ).fetchall()
        return list(reversed(rows))
