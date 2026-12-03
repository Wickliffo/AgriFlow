
# Batch 14 — messaging and security variables

variable "archive_bucket_name" {
  type        = string
  default     = ""
  description = "Optional globally unique S3 archive bucket name."
}

variable "sqs_message_retention_seconds" {
  type    = number
  default = 345600
}

variable "sqs_visibility_timeout_seconds" {
  type    = number
  default = 120
}
