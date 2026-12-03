# Batch 15 — GitHub OIDC outputs
output "github_actions_role_arn" {
  value = var.github_repository == "" ? null : aws_iam_role.github_actions[0].arn
}
