
# CI/CD and AWS OIDC

## Continuous integration

`.github/workflows/ci-cd.yml` runs the following checks on pull requests and pushes to `main`:

- Ruff
- pytest
- Python compilation
- Terraform formatting
- Terraform validation

The deployment job runs only after the checks succeed.

## Image delivery

The workflow builds separate API and worker images and tags both with the Git commit SHA.

Both images are pushed to their corresponding ECR repositories and scanned with Trivy.

## ECS deployment

The workflow reads the currently deployed task definitions, updates the corresponding container image references, registers new task-definition revisions and updates the ECS services.

It then waits for the API and worker services to become stable.

This avoids the previous problem where a service restart could continue using an older image reference.

## GitHub OIDC

The deployment job uses GitHub Actions OIDC instead of long-lived AWS access keys.

Set `github_repository` to the exact `owner/repository` and `github_branch` to the intended deployment branch.

Configure the generated role ARN as the GitHub environment secret:

`AWS_DEPLOY_ROLE_ARN`

The `dev` environment requires these variables:

- `AWS_REGION`
- `ECR_REGISTRY`
- `API_REPOSITORY`
- `WORKER_REPOSITORY`
- `ECS_CLUSTER`
- `API_SERVICE`
- `WORKER_SERVICE`

The ECR registry is normally:

`<account-id>.dkr.ecr.<region>.amazonaws.com`

Repository names, cluster name and service names must match Terraform outputs.

## Infrastructure changes

The workflow does not run `terraform apply`.

Infrastructure changes require a separately reviewed Terraform plan and an explicit apply decision.

## Rollback

1. Identify the last healthy ECS task-definition revision.
2. Update the affected ECS service to that task definition.
3. Wait for the service to stabilise.
4. Verify `/healthz` and `/readyz`.
5. Inspect worker logs, queue age and DLQ depth.
6. Run reconciliation for the affected period.

Keep previously deployed image tags available until the new deployment has been verified.
