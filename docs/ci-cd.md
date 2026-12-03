<!-- Batch 15 — CI/CD and OIDC guide -->
# CI/CD and AWS OIDC

`.github/workflows/ci-cd.yml` runs Ruff, pytest, Python compilation, Terraform formatting, and Terraform validation on pull requests and pushes to `main`. Pushes to `main` then build immutable SHA-tagged images, scan the API image with Trivy, and restart the ECS API and worker services.

The deployment job uses GitHub Actions OIDC rather than long-lived AWS access keys. Set `github_repository` to the exact `owner/repository` and keep `github_branch` at `main` unless a deliberate release branch is used. The generated role trust policy restricts both the repository and branch subject. Configure the resulting role ARN as the GitHub environment secret `AWS_DEPLOY_ROLE_ARN`.

Configure these GitHub environment variables for the `dev` environment: `AWS_REGION`, `ECR_REGISTRY`, `API_REPOSITORY`, `WORKER_REPOSITORY`, `ECS_CLUSTER`, `API_SERVICE`, and `WORKER_SERVICE`. The ECR registry is normally `<account-id>.dkr.ecr.<region>.amazonaws.com`; repository names must match the Terraform outputs.

The workflow does not run Terraform apply. Infrastructure changes require a separately reviewed plan and apply checkpoint. To roll back an application deployment, rerun the workflow from the desired commit or update the ECS services to a previously registered task definition/image tag. Keep the previous SHA available until the new service is healthy.

Before enabling the workflow, verify the OIDC thumbprint/provider with the selected AWS account and current GitHub Actions documentation. No AWS credentials are required for local tests; no deployment job should be enabled until account, region, budget, and teardown approval are confirmed.
