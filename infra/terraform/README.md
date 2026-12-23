# Terraform foundation

This folder is the starting point for AWS modules. Bootstrap the remote state bucket and lockfile with a separate, reviewed stack before applying workload infrastructure. Use encryption, versioning, and restrictive access on the state bucket. Supply environment/account identifiers through variables or an approved secret store; never commit credentials.

Planned module boundaries: `network` (private/public subnets, endpoints, routing), `identity` (per-Lambda roles and EKS Pod Identity associations), `database` (private PostgreSQL and secret reference), `registry` (ECR), `cluster` (EKS), and `incident-pipeline` (EventBridge, Step Functions, Lambdas, API Gateway, S3/CloudFront). Add budget alarms before persistent resources.

No `terraform apply` has been run. Validate module plans in a sandbox account and destroy ephemeral environments when finished.
