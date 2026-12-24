# Next steps and current limits

## Run on a workstation

Use `scripts/run-local.ps1` on Windows or `scripts/run-local.sh` on Linux/macOS. It creates a virtual environment, installs the project, runs the tests, and starts the API. If package installation is blocked, install the dependencies in an environment with package access and rerun.

## AWS adapter

`opspilot/aws_handlers.py` provides a Lambda event handler pair and `infra/terraform/step-functions.asl.json` sketches the orchestration. Add packaging, least-privilege roles, VPC networking, DLQ, alarm rules, and API/dashboard resources before deployment. The handlers require `OPSPILOT_DATABASE_URL`, `OPSPILOT_LOG_GROUP`, an allowed Bedrock model ID, and AWS runtime permissions. Use Secrets Manager and private connectivity for the database in a real deployment.

The example alarm fingerprint currently combines alarm name and event time; replace it with a stable alarm state-transition identifier from the actual EventBridge event so retries dedupe reliably. Review evidence selection and retention against the log volume and privacy policy. No remediation Lambda is included: approval is only recorded locally, and operational actions remain intentionally unimplemented until authenticated approval and a separate executor are designed.
