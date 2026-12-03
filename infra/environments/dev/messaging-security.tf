# Batch 14 — SQS, DLQ, S3 archive foundation, IAM and alarms

resource "aws_sqs_queue" "dlq" {
  name                      = "${local.name}-events-dlq"
  message_retention_seconds = var.sqs_message_retention_seconds
  sqs_managed_sse_enabled   = true

  tags = merge(
    local.common_tags,
    { Name = "${local.name}-events-dlq" },
  )
}

resource "aws_sqs_queue" "events" {
  name                       = "${local.name}-events"
  visibility_timeout_seconds = var.sqs_visibility_timeout_seconds
  message_retention_seconds  = var.sqs_message_retention_seconds
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 5
  })

  tags = merge(
    local.common_tags,
    { Name = "${local.name}-events" },
  )
}


# S3 archive foundation is retained for a later archival implementation.
# The current application does not yet write event archives to this bucket.

resource "aws_s3_bucket" "archive" {
  bucket = (
    var.archive_bucket_name != ""
    ? var.archive_bucket_name
    : null
  )

  tags = merge(
    local.common_tags,
    { Name = "${local.name}-archive" },
  )
}

resource "aws_s3_bucket_public_access_block" "archive" {
  bucket = aws_s3_bucket.archive.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "archive" {
  bucket = aws_s3_bucket.archive.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "archive" {
  bucket = aws_s3_bucket.archive.id

  rule {
    id     = "expire-archived-events"
    status = "Enabled"

    filter {
      prefix = "events/"
    }

    expiration {
      days = 365
    }
  }
}


# -------------------------------------------------------------------
# Secrets Manager — database URL
# -------------------------------------------------------------------

resource "aws_secretsmanager_secret" "database_url" {
  name = "${local.name}-database-url"

  tags = merge(
    local.common_tags,
    { Name = "${local.name}-database-url" },
  )
}


# -------------------------------------------------------------------
# ECS task runtime permissions
# -------------------------------------------------------------------

resource "aws_iam_role_policy" "ecs_task_runtime" {
  name = "${local.name}-ecs-runtime"
  role = aws_iam_role.ecs_task.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid    = "PublishAndConsumeApplicationEvents"
        Effect = "Allow"

        Action = [
          "sqs:SendMessage",
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
        ]

        # The worker consumes from the main queue. DLQ inspection and
        # replay remain separate operational actions.
        Resource = [
          aws_sqs_queue.events.arn,
        ]
      },
    ]
  })
}


# -------------------------------------------------------------------
# ECS execution role access to the RDS-managed password secret
# -------------------------------------------------------------------

resource "aws_iam_role_policy" "ecs_execution_secrets" {
  name = "${local.name}-ecs-execution-secrets"
  role = aws_iam_role.ecs_execution.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Action = [
          "secretsmanager:GetSecretValue",
        ]

        Resource = [
          aws_db_instance.this.master_user_secret[0].secret_arn,
        ]
      }
    ]
  })
}


# -------------------------------------------------------------------
# Operational alarms
# -------------------------------------------------------------------

resource "aws_cloudwatch_metric_alarm" "dlq_messages" {
  alarm_name        = "${local.name}-dlq-messages"
  alarm_description = "Events require investigation or controlled replay"

  namespace   = "AWS/SQS"
  metric_name = "ApproximateNumberOfMessagesVisible"

  dimensions = {
    QueueName = aws_sqs_queue.dlq.name
  }

  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "api_unhealthy" {
  alarm_name        = "${local.name}-api-unhealthy-tasks"
  alarm_description = "ECS API service has fewer running tasks than desired"

  namespace   = "ECS/ContainerInsights"
  metric_name = "RunningTaskCount"

  dimensions = {
    ClusterName = aws_ecs_cluster.this.name
    ServiceName = aws_ecs_service.api.name
  }

  statistic           = "Minimum"
  period              = 60
  evaluation_periods  = 2
  threshold           = var.api_desired_count
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
}