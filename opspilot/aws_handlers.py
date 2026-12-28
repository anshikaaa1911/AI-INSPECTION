"""AWS Lambda entry points for the event driven incident workflow.

The persistence adapter uses PostgreSQL through psycopg. A production deploy
should package psycopg for the Lambda runtime and use Secrets Manager.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any

from .diagnosis import diagnose_with_bedrock, scrub_evidence


def _db():
    import psycopg  # optional AWS dependency
    return psycopg.connect(os.environ["OPSPILOT_DATABASE_URL"])


def collect_and_diagnose(event: dict[str, Any], _context: Any = None) -> dict[str, Any]:
    """Collect recent log lines and deployment marker from a CloudWatch alarm."""
    import boto3  # optional AWS dependency
    detail = event.get("detail", {})
    alarm = detail.get("alarmName", event.get("alarmName", "unknown-alarm"))
    state = detail.get("state", {})
    state_time = state.get("timestamp", event.get("time", "unknown-time"))
    alarm_arn = detail.get("alarmArn", alarm)
    log_group = os.environ["OPSPILOT_LOG_GROUP"]
    response = boto3.client("logs").filter_log_events(
        logGroupName=log_group,
        startTime=int((__import__("datetime").datetime.fromisoformat(state_time.replace("Z", "+00:00")).timestamp() - 600) * 1000)
        if state_time != "unknown-time" else 0,
        limit=100,
    )
    logs = [scrub_evidence(row.get("message", "")) for row in response.get("events", [])]
    diagnosis = diagnose_with_bedrock(logs)
    fingerprint = hashlib.sha256(f"{alarm_arn}:{state_time}:{state.get('value', 'ALARM')}".encode()).hexdigest()
    return {"fingerprint": fingerprint, "alarm": alarm, "logs": logs,
            "cause": diagnosis.cause, "confidence": diagnosis.confidence,
            "suggested_fix": diagnosis.suggested_fix, "diagnosis_source": diagnosis.source}


def persist_incident(event: dict[str, Any], _context: Any = None) -> dict[str, Any]:
    """Idempotently store incident and audit row; PostgreSQL unique key dedupes."""
    with _db() as conn:
        with conn.cursor() as cur:
            cur.execute("""CREATE TABLE IF NOT EXISTS incidents (
                id BIGSERIAL PRIMARY KEY, fingerprint TEXT UNIQUE NOT NULL, alarm TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending', cause TEXT NOT NULL, confidence REAL NOT NULL,
                suggested_fix TEXT NOT NULL CHECK (suggested_fix IN ('restart','scale','rollback')),
                evidence JSONB NOT NULL DEFAULT '[]'::jsonb, created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
            cur.execute("""INSERT INTO incidents(fingerprint,alarm,cause,confidence,suggested_fix,evidence)
                VALUES (%s,%s,%s,%s,%s,%s::jsonb) ON CONFLICT(fingerprint) DO NOTHING RETURNING id""",
                (event["fingerprint"], event["alarm"], event["cause"], event["confidence"],
                 event["suggested_fix"], json.dumps(event.get("logs", []))))
            row = cur.fetchone()
            if row:
                incident_id, duplicate = row[0], False
                cur.execute("CREATE TABLE IF NOT EXISTS incident_audit (id BIGSERIAL PRIMARY KEY, incident_id BIGINT NOT NULL REFERENCES incidents(id), action TEXT NOT NULL, actor TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now())")
                cur.execute("INSERT INTO incident_audit(incident_id,action,actor) VALUES(%s,'created','system')", (incident_id,))
            else:
                cur.execute("SELECT id FROM incidents WHERE fingerprint=%s", (event["fingerprint"],))
                incident_id, duplicate = cur.fetchone()[0], True
    return {"incident_id": incident_id, "duplicate": duplicate}

