"""SQLite persistence for local development and tests."""

import json
import sqlite3
from pathlib import Path
from typing import Any
from uuid import uuid4


class IncidentStore:
    def __init__(self, path: str | Path = "opspilot.db") -> None:
        self.path = str(path)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS incidents (
                id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL UNIQUE, status TEXT NOT NULL,
                cause TEXT NOT NULL, confidence REAL NOT NULL, suggested_fix TEXT NOT NULL,
                evidence TEXT NOT NULL, metrics TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                approved_at TEXT, approved_by TEXT)""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(incidents)")}
            if "metrics" not in columns:
                db.execute("ALTER TABLE incidents ADD COLUMN metrics TEXT NOT NULL DEFAULT '{}'")
            db.execute("""CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL,
                action TEXT NOT NULL, actor TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("""CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("INSERT INTO tickets(title) SELECT 'Example ticket' WHERE NOT EXISTS (SELECT 1 FROM tickets)")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def create(self, fingerprint: str, diagnosis: Any, metrics: dict[str, float] | None = None) -> dict[str, Any]:
        with self._connect() as db:
            existing = db.execute("SELECT * FROM incidents WHERE fingerprint=?", (fingerprint,)).fetchone()
            if existing:
                return dict(existing) | {"duplicate": True}
            incident_id = str(uuid4())
            db.execute("INSERT INTO incidents(id,fingerprint,status,cause,confidence,suggested_fix,evidence,metrics) VALUES(?,?,?,?,?,?,?,?)",
                       (incident_id, fingerprint, "pending", diagnosis.cause, diagnosis.confidence,
                        diagnosis.suggested_fix, json.dumps(diagnosis.evidence), json.dumps(metrics or {})))
            db.execute("INSERT INTO audit(incident_id,action,actor) VALUES(?,?,?)", (incident_id, "created", "system"))
            row = db.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
            return dict(row) | {"duplicate": False}

    def list_incidents(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM incidents ORDER BY created_at DESC")]

    def get(self, incident_id: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
            return dict(row) if row else None

    def approve(self, incident_id: str, actor: str) -> dict[str, Any] | None:
        return self._decide(incident_id, actor, "approved")

    def reject(self, incident_id: str, actor: str) -> dict[str, Any] | None:
        return self._decide(incident_id, actor, "rejected")

    def _decide(self, incident_id: str, actor: str, decision: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
            if not row:
                return None
            if row["status"] != "pending":
                raise ValueError("incident already has a decision")
            db.execute("UPDATE incidents SET status=?, approved_at=CURRENT_TIMESTAMP, approved_by=? WHERE id=?", (decision, actor, incident_id))
            db.execute("INSERT INTO audit(incident_id,action,actor) VALUES(?,?,?)", (incident_id, decision, actor))
            return dict(db.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone())

    def audit(self, incident_id: str) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM audit WHERE incident_id=? ORDER BY id", (incident_id,))]

    def list_tickets(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            return [dict(row) for row in db.execute("SELECT id,title,status,created_at FROM tickets ORDER BY id")]

    def create_ticket(self, title: str) -> dict[str, Any]:
        with self._connect() as db:
            cursor = db.execute("INSERT INTO tickets(title) VALUES(?)", (title,))
            return dict(db.execute("SELECT id,title,status,created_at FROM tickets WHERE id=?", (cursor.lastrowid,)).fetchone())

    def update_ticket(self, ticket_id: int, status: str) -> dict[str, Any] | None:
        with self._connect() as db:
            db.execute("UPDATE tickets SET status=? WHERE id=?", (status, ticket_id))
            row = db.execute("SELECT id,title,status,created_at FROM tickets WHERE id=?", (ticket_id,)).fetchone()
            return dict(row) if row else None
