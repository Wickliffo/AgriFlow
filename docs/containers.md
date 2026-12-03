
# Container Development

AgriFlow packages the API, migration command and worker from the same application image. PostgreSQL runs as a separate Compose service.

The API is the only service exposed to the host. The worker has no public endpoint.

## Start the local stack

```bash
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

The migration service waits for PostgreSQL health and runs Alembic once.

The API and worker wait for successful migration completion.

## Verify the API

```bash
curl -i http://localhost:8000/healthz
curl -i http://localhost:8000/readyz
```

`/healthz` checks application liveness.

`/readyz` checks database connectivity.

## Inspect logs

```bash
docker compose logs -f api
docker compose logs -f worker
docker compose logs migrate
docker compose logs postgres
```

## Stop the stack

```bash
docker compose down
```

This stops containers but preserves the PostgreSQL volume.

To remove the PostgreSQL volume and its data:

```bash
docker compose down -v
```

The volume-removal command is destructive. Use it only when the local database data is disposable.

## Image handling

The application services use the same Dockerfile.

Docker can reuse locally cached layers and images during builds. Do not use `docker compose pull` when the intention is to retain the existing local image cache.

If the application source changes, rebuild the application image without requesting a base-image pull.

## Verification

The local stack must demonstrate:

- PostgreSQL becomes healthy.
- Alembic reaches the latest revision.
- The API starts after migration completion.
- `/readyz` can connect to PostgreSQL.
- The worker starts independently.
- API and worker logs can be inspected separately.
