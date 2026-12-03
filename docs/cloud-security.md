<!-- Batch 14 — cloud messaging and security guide -->
# Cloud Messaging and Security

The cloud event path uses an encrypted SQS standard queue with a dead-letter queue and a redrive policy. Messages that exceed the receive threshold are visible in the DLQ for investigation or controlled replay. S3 is private, encrypted, public-access blocked, and lifecycle-managed for archived events.

The ECS task definition reads `DATABASE_URL` from Secrets Manager rather than embedding it in the image or task definition environment. The ECS execution role retrieves the secret during task startup; the runtime task role is separately limited to the secret, queue operations, and event archival paths.

The database secret resource is created by Terraform, but its value must be populated through an approved secret-management workflow before ECS tasks can become healthy. Never commit the secret value or put it in a tracked `.tfvars` file.

CloudWatch alarms cover DLQ visibility and a low running-task count for the API service. Add notification targets only after an account-specific alerting decision has been made.

The current application still uses the local queue implementation by default. The AWS adapter is added behind the queue boundary and is enabled only when the cloud deployment configuration selects SQS.
