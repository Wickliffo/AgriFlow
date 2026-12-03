# Batch 15 — GitHub OIDC variables
variable "github_repository" {
  type        = string
  default     = ""
  description = "owner/repository allowed to assume the deployment role; empty disables OIDC resources"
}

variable "github_branch" {
  type    = string
  default = "main"
}
