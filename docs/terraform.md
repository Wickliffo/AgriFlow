<!-- Batch 12 — Terraform provisioning and state guidance -->
# Terraform Provisioning

The Terraform environment in `infra/environments/dev` uses reusable network and ECR modules. The network module creates public, private application, and private database subnet tiers. The ECR module creates immutable, scan-on-push repositories for the API and worker images and retains a bounded number of images.

## Review workflow

```bash
cd infra/environments/dev
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform fmt -recursive
terraform validate
terraform plan -var-file=terraform.tfvars
```

Terraform state must be protected and must never be committed. The repository includes `backend.hcl.example` as a design template only. A real state bucket must be created with encryption, versioning, access controls, and a documented ownership/teardown plan before remote state is enabled. The `use_lockfile` setting requires a Terraform version that supports S3 lockfiles; verify this with the selected Terraform release before use.

## Image delivery

The ECR module creates separate `api` and `worker` repositories with immutable tags and scan-on-push enabled. Deployment automation must publish a unique, reviewable image tag such as a Git commit SHA rather than relying on `latest`.

## Apply checkpoint

No `terraform apply` is performed by the repository build process. Applying requires:

1. An authorized AWS identity or short-lived role/session.
2. A confirmed AWS region and account.
3. A reviewed plan.
4. A budget and cost limit.
5. Confirmation that the environment can be destroyed after testing.

Do not place AWS access keys, tokens, or account-specific secrets in Terraform files.
