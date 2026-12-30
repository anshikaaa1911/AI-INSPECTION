"""Local API for fault injection and human-reviewed incident records."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from uuid import uuid4
from pathlib import Path
from fastapi.staticfiles import StaticFiles

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .diagnosis import FIXES, diagnose_with_bedrock, scrub_evidence
from .store import IncidentStore

logger = logging.getLogger("opspilot")
_store = IncidentStore(Path(__import__("os").environ.get("OPSPILOT_DB", "opspilot.db")))
_faults: dict[str, bool] = {"http_500": False, "slow": False, "memory_pressure": False}
_fault_ids: dict[str, str] = {}
_memory_hog: list[bytes] = []

app = FastAPI(title="OpsPilot", version="0.1.0")
_dashboard = Path(__file__).resolve().parent.parent / "dashboard"
if _dashboard.exists():
    app.mount("/dashboard", StaticFiles(directory=_dashboard, html=True), name="dashboard")


class FaultInput(BaseModel):
    enabled: bool


class IncidentInput(BaseModel):
    logs: list[str] = Field(default_factory=list, max_length=200)
    metrics: dict[str, float] = Field(default_factory=dict)
    fingerprint: str | None = None


class ApprovalInput(BaseModel):
    actor: str = Field(min_length=1, max_length=120)


class TicketInput(BaseModel):
    title: str = Field(min_length=1, max_length=240)


class TicketStatusInput(BaseModel):
    status: str = Field(pattern="^(open|in_progress|closed)$")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/tickets")
def tickets() -> dict[str, object]:
    if _faults["slow"]:
        time.sleep(2.1)
        _record_fault("slow", ["slow request exceeded latency threshold"], {"latency_ms": 2100})
    if _faults["http_500"]:
        _record_fault("http_500", ["HTTP 500: injected application failure"], {})
        raise HTTPException(500, "injected application failure")
    if _faults["memory_pressure"] and len(_memory_hog) < 32:
        _memory_hog.append(b"x" * 1_000_000)
        if len(_memory_hog) == 32:
            _record_fault("memory_pressure", ["memory usage exceeded simulated container limit"], {"memory_percent": 92})
    return {"tickets": _store.list_tickets()}


def _record_fault(fault: str, logs: list[str], metrics: dict[str, float]) -> dict[str, object]:
    """Create one local incident for each enabled fault lifecycle."""
    fingerprint = f"local-fault:{fault}:{_fault_ids.setdefault(fault, str(uuid4()))}"
    result = _store.create(fingerprint, diagnose_with_bedrock(logs, metrics), metrics)
    logger.error("simulated incident created fault=%s incident=%s", fault, result["id"])
    return result


@app.post("/tickets", status_code=201)
def create_ticket(body: TicketInput) -> dict[str, object]:
    return _store.create_ticket(body.title.strip())


@app.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, body: TicketStatusInput) -> dict[str, object]:
    ticket = _store.update_ticket(ticket_id, body.status)
    if not ticket:
        raise HTTPException(404, "ticket not found")
    return ticket


@app.post("/debug/faults/{fault}")
def set_fault(fault: str, body: FaultInput) -> dict[str, object]:
    if fault not in _faults:
        raise HTTPException(404, "unknown fault")
    was_enabled = _faults[fault]
    _faults[fault] = body.enabled
    if body.enabled and not was_enabled:
        _fault_ids[fault] = str(uuid4())
    if not body.enabled:
        _fault_ids.pop(fault, None)
    if fault == "memory_pressure" and not body.enabled:
        _memory_hog.clear()
    logger.warning("fault switch %s enabled=%s", fault, body.enabled)
    return {"fault": fault, "enabled": body.enabled}


@app.get("/debug/faults")
def fault_status() -> dict[str, bool]:
    return dict(_faults)


@app.post("/incidents", status_code=201)
def create_incident(body: IncidentInput) -> dict[str, object]:
    cleaned = [scrub_evidence(line) for line in body.logs]
    fingerprint = body.fingerprint or hashlib.sha256(json.dumps([cleaned, body.metrics], sort_keys=True).encode()).hexdigest()
    result = _store.create(fingerprint, diagnose_with_bedrock(cleaned, body.metrics), body.metrics)
    result["evidence"] = json.loads(result["evidence"])
    result["metrics"] = json.loads(result["metrics"])
    return result


@app.get("/incidents")
def list_incidents() -> list[dict[str, object]]:
    rows = _store.list_incidents()
    for row in rows:
        row["evidence"] = json.loads(row["evidence"])
        row["metrics"] = json.loads(row["metrics"])
    return rows


@app.post("/incidents/{incident_id}/approve")
def approve_incident(incident_id: str, body: ApprovalInput) -> dict[str, object]:
    incident = _store.get(incident_id)
    if not incident:
        raise HTTPException(404, "incident not found")
    if incident["suggested_fix"] not in FIXES:
        raise HTTPException(409, "suggested action is not allowed")
    try:
        approved = _store.approve(incident_id, body.actor)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    assert approved is not None
    approved["evidence"] = json.loads(approved["evidence"])
    approved["metrics"] = json.loads(approved["metrics"])
    # Deliberately no remediation is run here. This endpoint only records approval.
    return approved


@app.post("/incidents/{incident_id}/reject")
def reject_incident(incident_id: str, body: ApprovalInput) -> dict[str, object]:
    try:
        rejected = _store.reject(incident_id, body.actor)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not rejected:
        raise HTTPException(404, "incident not found")
    rejected["evidence"] = json.loads(rejected["evidence"])
    rejected["metrics"] = json.loads(rejected["metrics"])
    return rejected


@app.get("/incidents/{incident_id}/audit")
def incident_audit(incident_id: str) -> list[dict[str, object]]:
    if not _store.get(incident_id):
        raise HTTPException(404, "incident not found")
    return _store.audit(incident_id)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
