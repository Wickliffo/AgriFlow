<!-- Batch 16 — reliability and operations runbook -->
# AgriFlow Operations Runbook

## Failure evidence

The local suite is the deterministic failure-injection harness. `test_worker_retries_failed_messages_with_a_bound` proves bounded retries without duplicate success, callback tests prove duplicate and unmatched callback behavior, provider tests cover success/failure/timeout/unknown outcomes, and settlement tests prove balanced journal and explainable reconciliation behavior.

Run the evidence locally with:

```bash
pytest -q
ruff check .
```

These tests do not claim a live AWS outage was reproduced. Cloud failure evidence must be collected in a disposable, budget-approved environment and attached with timestamps, task IDs, queue metrics, and recovery results.

## DLQ inspection and replay

Inspect first, without changing queue state:

```bash
python scripts/replay_dlq.py --dlq-url "$DLQ_URL" --target-url "$EVENTS_URL"
```

After identifying the cause and approving replay, use `--apply`. Replay in small batches, watch worker logs and `EventProcessingHistory`, and stop if failures recur. The worker's event ID handling makes duplicate delivery safe; the journal and reconciliation records remain the source of truth.

## ECS rollback

1. Stop further rollout by disabling the deployment workflow or scaling the affected service to zero only if necessary.
2. Identify the last healthy task definition/image SHA.
3. Update the service to the prior task definition and wait for service stability.
4. Verify `/healthz`, `/readyz`, worker logs, queue age, and DLQ depth.
5. Run reconciliation for the affected time window and compare journal totals before and after recovery.

## Database and transaction recovery

Do not manually edit payment states or posted journal entries. For a failed transaction, inspect the database transaction log/application logs and rerun the idempotent operation through the application boundary. Use a reversal/adjustment workflow for any accounting correction. Confirm balanced debits and credits and record the incident reference in the reconciliation output.

## Secret and archive incidents

If the database secret is exposed, rotate it in Secrets Manager, update dependent configuration, and force a new ECS deployment. S3 archive access is private and write-scoped; investigate CloudTrail and IAM activity before changing permissions. Do not copy production payloads into tickets or test fixtures.

## Limitations

The sandbox has no Docker daemon, Terraform CLI, AWS credentials, or live cloud environment. Therefore this repository currently proves local behavior and statically reviewed infrastructure, not a completed AWS outage drill. The first live validation requires an authorized short-lived AWS role, confirmed region/account, budget approval, and a teardown plan.
