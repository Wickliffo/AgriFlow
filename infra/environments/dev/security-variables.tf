# Batch 14 — messaging and security variables
variable "database_url_secret_name" {
  type    = string
  default = "agriflow/dev/database-url"
}

variable "archive_bucket_name" {
  type    = string
  default = ""
}

variable "sqs_message_retention_seconds" {
  type    = number
  default = 345600
}

variable "sqs_visibility_timeout_seconds" {
  type    = number
  default = 120
}
