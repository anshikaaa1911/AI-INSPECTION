import json

from fastapi.testclient import TestClient

import opspilot.api as api
from opspilot.store import IncidentStore


def test_incident_deduplication_approval_and_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_store", IncidentStore(tmp_path / "test.db"))
    client = TestClient(api.app)
    payload = {"logs": ["HTTP 500 internal server error"], "fingerprint": "same-event"}
    first = client.post("/incidents", json=payload)
    duplicate = client.post("/incidents", json=payload)
    assert first.status_code == 201
    assert first.json()["duplicate"] is False
    assert duplicate.json()["duplicate"] is True
    incident_id = first.json()["id"]
    approved = client.post(f"/incidents/{incident_id}/approve", json={"actor": "engineer@example.test"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert len(client.get(f"/incidents/{incident_id}/audit").json()) == 2
    assert client.post(f"/incidents/{incident_id}/approve", json={"actor": "engineer"}).status_code == 409


def test_reject_records_decision_without_running_fix(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_store", IncidentStore(tmp_path / "reject.db"))
    client = TestClient(api.app)
    incident = client.post("/incidents", json={"logs": ["HTTP 500 internal server error"]}).json()
    rejected = client.post(f"/incidents/{incident['id']}/reject", json={"actor": "reviewer"})
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    audit = client.get(f"/incidents/{incident['id']}/audit").json()
    assert [row["action"] for row in audit] == ["created", "rejected"]


def test_fault_switch_is_bounded_and_resettable():
    client = TestClient(api.app)
    assert client.post("/debug/faults/memory_pressure", json={"enabled": True}).status_code == 200
    assert client.get("/tickets").status_code == 200
    assert client.post("/debug/faults/memory_pressure", json={"enabled": False}).status_code == 200
    assert api._memory_hog == []


def test_http_fault_creates_one_incident_per_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_store", IncidentStore(tmp_path / "fault.db"))
    client = TestClient(api.app)
    client.post("/debug/faults/http_500", json={"enabled": False})
    client.post("/debug/faults/http_500", json={"enabled": True})
    assert client.get("/tickets").status_code == 500
    assert client.get("/tickets").status_code == 500
    incidents = client.get("/incidents").json()
    assert len(incidents) == 1
    assert incidents[0]["cause"] == "application_error"
    client.post("/debug/faults/http_500", json={"enabled": False})
    client.post("/debug/faults/http_500", json={"enabled": True})
    client.get("/tickets")
    assert len(client.get("/incidents").json()) == 2
    client.post("/debug/faults/http_500", json={"enabled": False})


def test_ticket_create_update_and_read(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_store", IncidentStore(tmp_path / "tickets.db"))
    client = TestClient(api.app)
    created = client.post("/tickets", json={"title": "Investigate latency"})
    assert created.status_code == 201
    ticket_id = created.json()["id"]
    updated = client.patch(f"/tickets/{ticket_id}", json={"status": "in_progress"})
    assert updated.json()["status"] == "in_progress"
    assert any(row["id"] == ticket_id for row in client.get("/tickets").json()["tickets"])


def test_dashboard_is_served():
    response = TestClient(api.app).get("/dashboard/")
    assert response.status_code == 200
    assert "OpsPilot" in response.text
    assert "Incident command" in response.text
    assert 'id="fault-lab"' in response.text
    assert 'id="updated-at"' in response.text
    assert TestClient(api.app).get("/dashboard/app.js").status_code == 200
