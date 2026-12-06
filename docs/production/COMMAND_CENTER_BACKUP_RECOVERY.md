# Command Center backup and recovery

## Scope

The authenticated Command Center provides owner-scoped JSON export and merge-only restore for records in `command_center_records`. It is a portability and recovery aid; it is not a replacement for managed PostgreSQL backups, point-in-time recovery, or infrastructure disaster recovery.

## Create a backup

1. Open the authenticated DreamCo application deployment that serves the Command Center API. GitHub Pages is read-only and cannot perform private database export.
2. Sign in with the account that owns the records.
3. Select **Export backup**.
4. Confirm the downloaded JSON uses schema `dreamco.command_center.backup.v1` and its `recordCount` matches the records array.
5. Store the file in an access-controlled location. The file contains private workspace data.

The endpoint refuses exports above 5,000 records or 25 MiB. Larger workspaces require a managed database backup rather than a partial JSON export.

## Restore a backup

1. Sign in as the intended destination owner in the authenticated application.
2. Select **Restore backup** and choose a previously exported JSON file.
3. The browser validates the envelope and sends bounded batches.
4. The server validates each record and writes all records in each batch in a database transaction.

Restore is deliberately **merge-only**. It never deletes records. Existing matching records are updated by the owner/type/key unique identity; new records are created. Imported owner IDs and database IDs are not trusted or applied. A failed multi-batch restore can be safely retried because each batch uses an idempotent upsert. If a batch fails, the UI reports that the restore is incomplete rather than claiming success.

## Limits and operational requirements

- Maximum export: 5,000 records and 25 MiB.
- Maximum restore batch: 20 records and 80 KiB server-side; the browser targets 64 KiB. Restore is rate-limited to 600 requests per 15 minutes so a maximum-size backup can be replayed in bounded batches.
- Each record payload remains subject to the existing 64 KiB limit.
- Authentication, same-origin checks, per-route rate limits, owner scoping, and strict schema validation apply.
- This feature does not configure automated backups, retention, encryption-at-rest, PITR, or restore drills. Those must be provided and verified by the PostgreSQL hosting environment before production certification.
- Test the export and restore endpoints against a disposable PostgreSQL database for two distinct owners before enabling production writes.
