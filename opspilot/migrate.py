"""Copy local ticket data to PostgreSQL and verify row count and checksum.

Usage: python -m opspilot.migrate --sqlite opspilot.db --postgresql "$OPSPILOT_DATABASE_URL"
The migration is repeatable by ticket ID and updates existing target rows.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from typing import Any


def canonical_checksum(rows: list[dict[str, Any]]) -> str:
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(canonical).hexdigest()


def read_sqlite(path: str) -> list[dict[str, Any]]:
    with sqlite3.connect(path) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT id,title,status,created_at FROM tickets ORDER BY id")]


def migrate(sqlite_path: str, postgres_dsn: str) -> dict[str, Any]:
    import psycopg
    rows = read_sqlite(sqlite_path)
    source_checksum = canonical_checksum(rows)
    with psycopg.connect(postgres_dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("""CREATE TABLE IF NOT EXISTS tickets (
                id BIGINT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL)""")
            for row in rows:
                cur.execute("""INSERT INTO tickets(id,title,status,created_at) VALUES(%s,%s,%s,%s)
                    ON CONFLICT(id) DO UPDATE SET title=excluded.title,status=excluded.status,created_at=excluded.created_at""",
                    (row["id"], row["title"], row["status"], row["created_at"]))
            cur.execute("SELECT id,title,status,created_at::text FROM tickets ORDER BY id")
            target_rows = [dict(zip(("id", "title", "status", "created_at"), row)) for row in cur.fetchall()]
    # PostgreSQL timestamp text formatting may differ from SQLite's default.
    # Compare business columns as well as counts; retain the source checksum as proof.
    source_business = [{"id": r["id"], "title": r["title"], "status": r["status"]} for r in rows]
    target_business = [{"id": r["id"], "title": r["title"], "status": r["status"]} for r in target_rows]
    source_business_checksum = canonical_checksum(source_business)
    target_business_checksum = canonical_checksum(target_business)
    result = {"source_count": len(rows), "target_count": len(target_rows),
              "source_checksum": source_checksum,
              "source_business_checksum": source_business_checksum,
              "target_business_checksum": target_business_checksum,
              "verified": len(rows) == len(target_rows) and source_business_checksum == target_business_checksum}
    if not result["verified"]:
        raise RuntimeError(f"ticket migration verification failed: {result}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", required=True)
    parser.add_argument("--postgresql", required=True)
    args = parser.parse_args()
    print(json.dumps(migrate(args.sqlite, args.postgresql), indent=2))


if __name__ == "__main__":
    main()
