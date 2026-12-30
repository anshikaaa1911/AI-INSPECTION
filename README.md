# OpsPilot

OpsPilot is a small incident response platform for a deliberately fault-injectable ticketing API. It records incidents from application telemetry, assembles scrubbed evidence, compares a deterministic diagnosis with an optional Amazon Bedrock diagnosis, and offers only fixed, human-approved remediation actions.

## Project plan

1. **Legacy baseline:** SQLite ticket API, fault switches, and repeatable tests.
2. **Infrastructure foundation:** Terraform VPC, ECR, PostgreSQL, IAM, and remote state configuration.
3. **Container platform:** Docker image and Helm chart with health probes, resource limits, and autoscaling.
4. **Delivery:** CI checks and image build pipeline; deploy and rollback remain explicit operator actions.
5. **Migration:** SQLite export, PostgreSQL import, checksum/count verification, and cutover/rollback notes.
6. **Incident engine:** EventBridge-compatible event intake, evidence collection, diagnosis, deduplication, and incident persistence.
7. **Approval UI/API:** incident list, approval endpoint, audit trail, and fixed actions.
8. **Hardening:** 30 fault diagnosis benchmark, failure drills, cost notes, and postmortem template.

This repository starts with the local, runnable foundation and a 30-case diagnosis evaluation. AWS deployment requires an AWS account, credentials, and deliberate provisioning; no cloud resources are created by local commands.

## Run locally

```powershell
python -m venv .venv
 .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
python -m opspilot.api
```

Start the server with `python -m opspilot.api` and keep that terminal open. Then visit `http://127.0.0.1:8000/dashboard/`. The API and dashboard share the same host and port; this also works through a hostname or reverse proxy. Ticket records persist in SQLite. The fault controls are intended for local development: `POST /debug/faults/{fault}` with `{"enabled": true}`. Available faults: `http_500`, `slow`, and `memory_pressure` (bounded allocations, cleared on disable).

Run the diagnosis benchmark with `python -m opspilot.benchmark`. It evaluates 30 labeled cases and reports model-vs-rule accuracy, confusion counts, and cases the rule baseline gets wrong. No Bedrock call is made in the local benchmark. For a fault-to-incident demo, enable `http_500`, call `GET /tickets`, then `POST /incidents` with the error log evidence and open the dashboard to review and approve the suggestion.

The SQLite-to-PostgreSQL migration utility is `python -m opspilot.migrate --sqlite opspilot.db --postgresql "$env:OPSPILOT_DATABASE_URL"` after installing the optional AWS dependencies. Pause writes during the migration and follow `docs/migration.md`.

## Safety boundaries

- Model output is advice only; diagnosis is validated against a fixed schema.
- Remediation names are allowlisted (`restart`, `scale`, `rollback`). Approval is a separate API action.
- Log text is treated as untrusted data and is never inserted into system instructions.
- Evidence scrubbing removes common credentials, email addresses, and phone numbers before diagnosis.
- If the model is unavailable or returns invalid output, deterministic diagnosis and raw scrubbed evidence remain available.

See `docs/architecture.md` and `docs/migration.md` for the detailed design and next implementation steps.
