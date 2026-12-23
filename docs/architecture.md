# Architecture and implementation sequence

## Local first

The current API and SQLite store make incident intake, deduplication, evidence scrubbing, deterministic diagnosis, and approval auditable without AWS. Approval records a human decision; there is no remediation executor yet. Debug fault routes are local-only and must be disabled or protected before any internet-facing deployment.

## AWS target

CloudWatch alarms publish to EventBridge. Step Functions coordinates evidence collection, diagnosis, and persistence with retries and explicit failure states. Lambda functions use separate least-privilege roles. Bedrock receives only scrubbed evidence. PostgreSQL stores incidents and audit rows. A private EKS cluster runs the ticketing API; an S3/CloudFront dashboard calls an authenticated API Gateway surface. Pod Identity grants narrowly scoped workload credentials. Terraform state is encrypted in S3 with native locking enabled; workloads and tooling use separate roles/accounts when available.

## Delivery gates

- CI: pytest, dependency/image/Terraform scans, immutable commit-SHA tags.
- Deploy: health checks and rollout observation; automatic rollback on failed readiness.
- Migration: stop writes briefly, export SQLite rows, import transactionally, compare row counts and canonical checksums, then shift traffic. Keep EC2 available read-only for rollback. Tickets created after cutover remain in RDS; rollback requires replaying those writes to SQLite or choosing forward repair. Do not point both writable systems at traffic simultaneously.
- Incident: unique alarm fingerprint, conditional insert for dedupe, bounded retries and dead-letter handling, raw scrubbed evidence retained on model failure.
- Approval: authenticated identity, status transition guard, audit event, and an idempotent executor with a second allowlist check.

## Next cloud implementation increments

1. Add Terraform state bootstrap instructions and modules for network, ECR, RDS, EKS, and IAM.
2. Add Helm chart and kind deployment for local Kubernetes practice.
3. Add PostgreSQL repository and SQLite migration CLI.
4. Add EventBridge/Step Functions/Lambda definitions and Bedrock adapter behind an interface.
5. Add authenticated dashboard and isolated remediation executor.
