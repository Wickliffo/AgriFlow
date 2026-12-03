<!-- Batch 11 — AWS foundation and networking design -->
# AWS Foundations and Networking

The development environment uses one VPC with three subnet tiers: public subnets for the future Application Load Balancer, private application subnets for ECS tasks, and private database subnets for RDS. The database security group accepts PostgreSQL only from the application security group. The application security group accepts API traffic only from the ALB security group.

The default development configuration disables NAT gateways because NAT gateways create recurring charges. Private tasks that require outbound internet access will need a deliberate decision: enable NAT, use VPC endpoints where practical, or provide another approved egress design. This must be reviewed before applying.

The Terraform configuration is in `infra/environments/dev` and the reusable VPC code is in `infra/modules/network`. Use a copied `terraform.tfvars` file locally; do not commit it if it contains account-specific values.

## Planned commands

```bash
cd infra/environments/dev
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform fmt -recursive
terraform validate
terraform plan -var-file=terraform.tfvars
```

No AWS resources should be created until the AWS CLI identity, region, budget, and teardown plan are confirmed. The deployment checkpoint will require AWS credentials or an approved short-lived role/session. Long-lived credentials must not be committed to the repository.
