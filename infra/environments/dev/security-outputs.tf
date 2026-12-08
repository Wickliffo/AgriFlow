# Batch 14 — messaging and security outputs
output "events_queue_url" {
  value = aws_sqs_queue.events.url
}

output "events_dlq_url" {
  value = aws_sqs_queue.dlq.url
}

output "archive_bucket_name" {
  value = aws_s3_bucket.archive.bucket
}

output "database_url_secret_arn" {
  value = aws_secretsmanager_secret.database_url.arn
}
