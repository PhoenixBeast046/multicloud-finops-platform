package aws.rds_production

import future.keywords.in

# RDS instances in prod must have deletion protection enabled
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_db_instance"
  resource.change.after != null

  # Check if this is a prod resource
  tags := resource.change.after.tags
  tags.Environment == "prod"

  resource.change.after.deletion_protection != true

  msg := sprintf(
    "POLICY VIOLATION [rds-prod]: RDS instance '%s' is tagged Environment=prod but deletion_protection is not enabled. Production databases must have deletion_protection = true.",
    [resource.address]
  )
}

# RDS in prod must have Multi-AZ
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_db_instance"
  resource.change.after != null

  tags := resource.change.after.tags
  tags.Environment == "prod"

  resource.change.after.multi_az != true

  msg := sprintf(
    "POLICY VIOLATION [rds-prod]: RDS instance '%s' is in prod but multi_az is not enabled. Production databases require Multi-AZ for high availability.",
    [resource.address]
  )
}

# RDS must have encryption enabled everywhere
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_db_instance"
  resource.change.after != null

  resource.change.after.storage_encrypted != true

  msg := sprintf(
    "POLICY VIOLATION [rds-encryption]: RDS instance '%s' does not have storage_encrypted = true. All RDS instances must use encrypted storage.",
    [resource.address]
  )
}

# RDS must have automated backups (retention > 0)
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_db_instance"
  resource.change.after != null

  resource.change.after.backup_retention_period == 0

  msg := sprintf(
    "POLICY VIOLATION [rds-backup]: RDS instance '%s' has backup_retention_period = 0. Automated backups must be enabled (minimum 7 days recommended).",
    [resource.address]
  )
}
