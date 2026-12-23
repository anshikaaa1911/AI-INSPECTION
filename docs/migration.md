# SQLite to PostgreSQL cutover runbook

1. Announce a short write freeze and verify an EC2 snapshot plus a SQLite backup.
2. Export ticket rows in primary-key order. Record source row count and SHA-256 over canonical JSON rows.
3. Import inside a PostgreSQL transaction with explicit IDs and schema version recorded.
4. Compare counts and canonical checksums; check constraints and sample records before cutover.
5. Switch DNS or ingress only after the new service passes read/write smoke checks. Keep the old EC2 host available but stop its writes.
6. For rollback, freeze writes on EKS, export all rows created since cutover, reconcile/import them to SQLite, validate again, then restore EC2 traffic. Preserve the export and audit timestamps.

Never allow independent writes to both databases during the transition. DNS changes are not instant, so use an application-level write freeze and a defined rollback window.
