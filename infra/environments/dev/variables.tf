# Batch 12 — Terraform environment variables
variable "aws_region" {
  type    = string
  default = "af-south-1"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "owner" {
  type    = string
  default = "agriflow-portfolio"
}

variable "vpc_cidr" {
  type    = string
  default = "10.30.0.0/16"
}

variable "availability_zones" {
  type = list(string)
}

variable "public_subnet_cidrs" {
  type = list(string)
}

variable "private_app_subnet_cidrs" {
  type = list(string)
}

variable "private_db_subnet_cidrs" {
  type = list(string)
}

variable "enable_nat_gateway" {
  type    = bool
  default = false
}

variable "alb_ingress_cidrs" {
  type        = list(string)
  default     = []
  description = "Explicit trusted client CIDRs allowed to reach the ALB."
}

variable "alb_certificate_arn" {
  type        = string
  default     = null
  description = "Optional ACM certificate ARN for the ALB HTTPS listener."
}