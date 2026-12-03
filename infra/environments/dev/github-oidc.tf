
# Batch 15 — GitHub Actions OIDC deployment role

resource "aws_iam_openid_connect_provider" "github" {
  count = var.github_repository == "" ? 0 : 1

  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1"]

  tags = local.common_tags
}


resource "aws_iam_role" "github_actions" {
  count = var.github_repository == "" ? 0 : 1

  name = "${local.name}-github-actions"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Principal = {
          Federated = aws_iam_openid_connect_provider.github[0].arn
        }

        Action = "sts:AssumeRoleWithWebIdentity"

        Condition = {
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          }

          StringLike = {
            "token.actions.githubusercontent.com:sub" = (
              "repo:${var.github_repository}:ref:refs/heads/${var.github_branch}"
            )
          }
        }
      }
    ]
  })

  tags = local.common_tags
}


resource "aws_iam_role_policy" "github_actions" {
  count = var.github_repository == "" ? 0 : 1

  name = "${local.name}-github-actions-deploy"
  role = aws_iam_role.github_actions[0].id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid    = "EcrAuthorization"
        Effect = "Allow"

        Action = [
          "ecr:GetAuthorizationToken",
        ]

        Resource = "*"
      },

      {
        Sid    = "PushApplicationImages"
        Effect = "Allow"

        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:CompleteLayerUpload",
          "ecr:InitiateLayerUpload",
          "ecr:PutImage",
          "ecr:UploadLayerPart",
          "ecr:BatchGetImage",
          "ecr:GetDownloadUrlForLayer",
        ]

        Resource = values(module.ecr.repository_arns)
      },

      {
        Sid    = "RegisterTaskDefinitions"
        Effect = "Allow"

        Action = [
          "ecs:RegisterTaskDefinition",
          "ecs:DescribeTaskDefinition",
        ]

        Resource = "*"
      },

      {
        Sid    = "DeployEcsServices"
        Effect = "Allow"

        Action = [
          "ecs:DescribeServices",
          "ecs:UpdateService",
        ]

        Resource = [
          aws_ecs_service.api.id,
          aws_ecs_service.worker.id,
        ]
      },

      {
        Sid    = "PassOnlyEcsRuntimeRoles"
        Effect = "Allow"

        Action = [
          "iam:PassRole",
        ]

        Resource = [
          aws_iam_role.ecs_execution.arn,
          aws_iam_role.ecs_task.arn,
        ]

        Condition = {
          StringEquals = {
            "iam:PassedToService" = "ecs-tasks.amazonaws.com"
          }
        }
      },
    ]
  })
}
