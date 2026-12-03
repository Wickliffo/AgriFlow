
# AgriFlow Operations Runbook

## Local verification

Run:

```bash
pytest -q
ruff check .
python -m compileall -q app tests migrations
```

The local suite tests payment processing, callback handling, event retries, journal posting and reconciliation.

These tests do not prove live AWS behaviour.

## Health checks

- `/healthz` checks application liveness.
- `/readyz` checks application readiness, including PostgreSQL connectivity.

A healthy process is not necessarily ready to receive traffic.

## SQS and DLQ inspection

Inspect DLQ metadata without receiving messages:

```bash
python scripts/replay_dlq.py \
  --dlq-url "$DLQ_URL"
```

This reports approximate visible and in-flight message counts.

After investigating the cause and approving replay:

```bash
python scripts/replay_dlq.py \
  --dlq-url "$DLQ_URL" \
  --target-url "$EVENTS_URL" \
  --limit 5 \
  --apply
```

Replay in small batches. Monitor worker logs, event-processing history and queue depth.

SQS standard queues can deliver duplicates. Event processing must remain idempotent.

## ECS rollback

1. Identify the last healthy task-definition revision.
2. Update the affected service to the prior task definition.
3. Wait for ECS service stability.
4. Verify `/healthz` and `/readyz`.
5. Inspect worker logs, queue age and DLQ depth.
6. Run reconciliation for the affected period.

## Payment and settlement incidents

Do not manually edit payment states or posted journal lines.

For uncertain provider outcomes:

1. Keep the payment in an uncertain or review state.
2. Investigate the provider reference and available provider evidence.
3. Resolve the payment through an authorised state transition.
4. Confirm that the correct event reaches the worker.
5. Verify the corresponding journal and reconciliation results.

Use reversal or adjustment entries for accounting corrections. Do not delete or overwrite posted accounting history.

## Database recovery

Do not delete the PostgreSQL volume to resolve migration errors.

Inspect the Alembic revision, database state and migration logs. Take a backup before any recovery operation.

## Secrets

Never paste AWS credentials, database passwords or provider secrets into Git, logs, test fixtures or support messages.

Rotate exposed credentials using the appropriate secret-management process.

## Limitations

The local test suite and static Terraform validation do not prove a completed AWS deployment or a live cloud recovery exercise.

AWS validation requires an authorised account, approved region, confirmed budget and a documented teardown plan.
