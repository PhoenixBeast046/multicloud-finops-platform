# EventBridge rule to capture Spot interruption notices
resource "aws_cloudwatch_event_rule" "spot_interruption" {
  count       = var.use_spot ? 1 : 0
  name_prefix = "${var.service_name}-spot-interruption-"
  description = "Capture EC2 Spot interruption notices for ${var.service_name}"

  event_pattern = jsonencode({
    source      = ["aws.ec2"]
    detail-type = ["EC2 Spot Instance Interruption Warning"]
    detail = {
      "instance-action" = ["terminate"]
    }
  })

  tags = {
    Service     = var.service_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_cloudwatch_event_target" "spot_interruption_lambda" {
  count = var.use_spot ? 1 : 0
  rule  = aws_cloudwatch_event_rule.spot_interruption[0].name
  arn   = aws_lambda_function.spot_manager[0].arn
}

resource "aws_lambda_permission" "spot_interruption" {
  count         = var.use_spot ? 1 : 0
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.spot_manager[0].function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.spot_interruption[0].arn
}

resource "aws_iam_role" "spot_manager_lambda" {
  count       = var.use_spot ? 1 : 0
  name_prefix = "${var.service_name}-spot-manager-"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })

  tags = {
    Service     = var.service_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_iam_role_policy" "spot_manager_lambda" {
  count       = var.use_spot ? 1 : 0
  name_prefix = "${var.service_name}-spot-manager-"
  role        = aws_iam_role.spot_manager_lambda[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ec2:DescribeInstances",
          "ec2:CreateTags"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:*:*:*"
      },
      {
        Effect = "Allow"
        Action = [
          "eks:DescribeCluster"
        ]
        Resource = "*"
      }
    ]
  })
}

resource "aws_lambda_function" "spot_manager" {
  count         = var.use_spot ? 1 : 0
  function_name = "${var.service_name}-spot-manager"
  role          = aws_iam_role.spot_manager_lambda[0].arn
  package_type  = "Image"
  image_uri     = var.spot_manager_image_uri

  timeout     = 120
  memory_size = 256

  environment {
    variables = {
      SERVICE_NAME = var.service_name
      ENVIRONMENT  = var.environment
    }
  }

  tags = {
    Service     = var.service_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

variable "spot_manager_image_uri" {
  type        = string
  description = "ECR image URI for spot manager Lambda (required when use_spot=true)"
  default     = ""
}
