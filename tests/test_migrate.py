import sqlite3

from opspilot.migrate import canonical_checksum, read_sqlite


def test_sqlite_ticket_export_is_ordered_and_checksummed(tmp_path):
    db_path = tmp_path / "legacy.db"
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE tickets(id INTEGER PRIMARY KEY,title TEXT,status TEXT,created_at TEXT)")
        db.executemany("INSERT INTO tickets VALUES(?,?,?,?)", [
            (2, "second", "open", "2026-12-01 00:00:00"),
            (1, "first", "closed", "2026-12-01 00:00:00"),
        ])
    rows = read_sqlite(str(db_path))
    assert [row["id"] for row in rows] == [1, 2]
    assert canonical_checksum(rows) == canonical_checksum(read_sqlite(str(db_path)))
