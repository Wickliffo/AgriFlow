variable "subscription_id" {
  description = "Azure subscription ID."
  type        = string
  sensitive   = true
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", var.subscription_id))
    error_message = "subscription_id must be a valid UUID."
  }
}

variable "location" {
  description = "Azure deployment region."
  type        = string
  default     = "South Africa North"
  nullable    = false
}

variable "environment" {
  description = "Deployment environment."
  type        = string
  default     = "dev"
  nullable    = false

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod."
  }
}

variable "owner" {
  description = "Project owner identifier."
  type        = string
  default     = "agriflow-portfolio"
  nullable    = false
}

variable "postgres_sku" {
  description = "PostgreSQL Flexible Server compute SKU."
  type        = string
  default     = "B_Standard_B1ms"
  nullable    = false
}

variable "postgres_storage_mb" {
  description = "PostgreSQL storage allocation in megabytes."
  type        = number
  default     = 32768
  nullable    = false

  validation {
    condition     = var.postgres_storage_mb >= 32768
    error_message = "postgres_storage_mb must be at least 32768 MB (32 GiB)."
  }
}

variable "postgres_backup_retention_days" {
  description = "PostgreSQL automated backup retention period in days."
  type        = number
  default     = 7
  nullable    = false

  validation {
    condition     = var.postgres_backup_retention_days >= 7 && var.postgres_backup_retention_days <= 35
    error_message = "postgres_backup_retention_days must be between 7 and 35."
  }
}

variable "servicebus_sku" {
  description = "Service Bus namespace tier."
  type        = string
  default     = "Basic"
  nullable    = false

  validation {
    condition     = contains(["Basic", "Standard", "Premium"], var.servicebus_sku)
    error_message = "servicebus_sku must be one of: Basic, Standard, Premium."
  }
}

variable "api_image_tag" {
  description = "Container image tag for the AgriFlow API."
  type        = string
  default     = "dev"
  nullable    = false
}

variable "worker_image_tag" {
  description = "Container image tag for the AgriFlow worker."
  type        = string
  default     = "dev"
  nullable    = false
}

variable "github_repository" {
  description = "GitHub repository in owner/repository format."
  type        = string
  default     = "Wickliffo/AgriFlow"
  nullable    = false

  validation {
    condition     = can(regex("^[^/]+/[^/]+$", var.github_repository))
    error_message = "github_repository must follow the owner/repository format."
  }
}

variable "github_branch" {
  description = "Branch permitted to authenticate through GitHub OIDC."
  type        = string
  default     = "azure-migration"
  nullable    = false
}

variable "deploy_container_apps" {
  description = "Enable application deployment after images have been pushed to ACR."
  type        = bool
  default     = false
  nullable    = false
}