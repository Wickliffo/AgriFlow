
# Batch 13 — application deployment variables

variable "database_master_username" {
  type    = string
  default = "agriflow"
}

variable "database_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "database_allocated_storage" {
  type    = number
  default = 20
}

variable "api_image_tag" {
  type    = string
  default = "dev"
}

variable "worker_image_tag" {
  type    = string
  default = "dev"
}

variable "api_cpu" {
  type    = number
  default = 256
}

variable "api_memory" {
  type    = number
  default = 512
}

variable "worker_cpu" {
  type    = number
  default = 256
}

variable "worker_memory" {
  type    = number
  default = 512
}

variable "api_desired_count" {
  type    = number
  default = 1
}

variable "worker_desired_count" {
  type    = number
  default = 1
}

variable "alb_certificate_arn" {
  type        = string
  default     = null
  nullable    = true
  description = "Optional ACM certificate ARN. When set, HTTP redirects to HTTPS."
}
