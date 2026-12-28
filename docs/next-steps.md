# Next steps and current limits

## Run on a workstation

Use `scripts/run-local.ps1` on Windows or `scripts/run-local.sh` on Linux/macOS. It creates a virtual environment, installs the project, runs the tests, and starts the API. If package installation is blocked, install the dependencies in an environment with package access and rerun.

## AWS adapter

`opspilot/aws_handlers.py` provides a Lambda event handler pair and `infra/terraform/step-functions.asl.json` sketches the orchestration. The local dashboard is in `dashboard/`. Add packaging, least-privilege roles, VPC networking, DLQ, alarm rules, and authenticated API/dashboard deployment before AWS use. The handlers require `OPSPILOT_DATABASE_URL`, `OPSPILOT_LOG_GROUP`, an allowed Bedrock model ID, and AWS runtime permissions. Use Secrets Manager and private connectivity for the database in a real deployment.

The alarm fingerprint combines alarm ARN, state timestamp, and state value; verify the event shape against the selected EventBridge rule and preserve that identity through retries. Review evidence selection and retention against the log volume and privacy policy. The dashboard actor field is not authentication: put it behind a real identity provider before shared use. No remediation Lambda is included: approval is only recorded locally, and operational actions remain intentionally unimplemented until authenticated approval and a separate executor are designed.
