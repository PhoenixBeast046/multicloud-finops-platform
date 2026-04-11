locals {
  is_prod = var.environment == "prod"
  base_tags = {
    Environment = var.environment
    Team        = var.team
    Service     = var.service_name
    CostCenter  = var.cost_center
    ManagedBy   = "terraform"
  }
}

resource "aws_db_subnet_group" "main" {
  name_prefix = "${var.identifier}-"
  subnet_ids  = var.subnet_ids
  tags        = merge(local.base_tags, { Name = "${var.identifier}-subnet-group" })
}

resource "aws_security_group" "rds" {
  name_prefix = "${var.identifier}-rds-"
  vpc_id      = var.vpc_id
  description = "Allow DB access for ${var.service_name}"

  dynamic "ingress" {
    for_each = var.allowed_security_group_ids
    content {
      from_port                = 5432
      to_port                  = 5432
      protocol                 = "tcp"
      source_security_group_id = ingress.value
      description              = "Allow Postgres from compute"
    }
  }

  tags = merge(local.base_tags, { Name = "${var.identifier}-rds-sg" })

  lifecycle { create_before_destroy = true }
}

resource "random_password" "master" {
  length  = 32
  special = false
}

resource "aws_secretsmanager_secret" "db_password" {
  name_prefix             = "${var.identifier}-db-password-"
  recovery_window_in_days = local.is_prod ? 30 : 0
  tags                    = local.base_tags
}

resource "aws_secretsmanager_secret_version" "db_password" {
  secret_id     = aws_secretsmanager_secret.db_password.id
  secret_string = random_password.master.result
}

resource "aws_db_instance" "main" {
  identifier     = var.identifier
  engine         = var.engine
  engine_version = var.engine_version
  instance_class = var.instance_class

  allocated_storage     = var.allocated_storage
  max_allocated_storage = var.max_allocated_storage > 0 ? var.max_allocated_storage : null
  storage_type          = "gp3"
  storage_encrypted     = true

  db_name  = var.db_name
  username = var.db_username
  password = random_password.master.result

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.rds.id]

  multi_az               = var.multi_az || local.is_prod
  deletion_protection    = local.is_prod  # Required by OPA policy in prod
  skip_final_snapshot    = !local.is_prod
  final_snapshot_identifier = local.is_prod ? "${var.identifier}-final-snapshot" : null

  backup_retention_period = var.backup_retention_days
  backup_window           = "03:00-04:00"
  maintenance_window      = "Mon:04:00-Mon:05:00"

  performance_insights_enabled          = local.is_prod
  performance_insights_retention_period = local.is_prod ? 7 : null

  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]

  auto_minor_version_upgrade = true

  tags = local.base_tags
}
