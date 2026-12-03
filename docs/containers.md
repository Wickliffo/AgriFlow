<!-- Batch 10 — container usage and operations -->
# Container Development

AgriFlow packages the API and worker from one image with separate commands. PostgreSQL runs as a separate Compose service. The API is the only service exposed to the host; the worker has no public endpoint.

## Start the local stack

```bash
docker compose build
docker compose up -d
docker compose ps
curl http://localhost:8000/healthz
curl http://localhost:8000/readyz
```

The API service runs migrations before starting Uvicorn. The worker runs the same migrations command and then performs one local outbox/worker pass. The current local queue is process-local and is intentionally replaced with SQS in the AWS messaging batch.

## Inspect logs

```bash
docker compose logs -f api
docker compose logs -f worker
docker compose logs postgres
```

## Stop and remove local data

```bash
docker compose down
# The following removes the local PostgreSQL volume and its data:
docker compose down -v
```

The volume-removal command is destructive to local database data and must only be used when that data is disposable.

## Verification status

Docker was not available in the Manus Sandbox during implementation. The Dockerfile and Compose configuration are therefore statically reviewed but require runtime verification on a machine with an active Docker daemon. The target verification is a healthy PostgreSQL service, a reachable API, successful migrations, and independently inspectable API and worker logs.
