package aws.s3_security

import future.keywords.in

# S3 buckets must block all public access
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_s3_bucket_public_access_block"
  resource.change.after != null

  resource.change.after.block_public_acls == false

  msg := sprintf(
    "POLICY VIOLATION [s3-security]: '%s' must have block_public_acls = true. Public ACLs on S3 buckets are not permitted.",
    [resource.address]
  )
}

deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_s3_bucket_public_access_block"
  resource.change.after != null

  resource.change.after.block_public_policy == false

  msg := sprintf(
    "POLICY VIOLATION [s3-security]: '%s' must have block_public_policy = true.",
    [resource.address]
  )
}

deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_s3_bucket_public_access_block"
  resource.change.after != null

  resource.change.after.restrict_public_buckets == false

  msg := sprintf(
    "POLICY VIOLATION [s3-security]: '%s' must have restrict_public_buckets = true.",
    [resource.address]
  )
}

# S3 buckets must have encryption enabled
deny[msg] {
  bucket := input.resource_changes[_]
  bucket.type == "aws_s3_bucket"
  bucket.change.after != null

  # Check if corresponding encryption config exists
  encryption_configs := {r.address |
    r := input.resource_changes[_]
    r.type == "aws_s3_bucket_server_side_encryption_configuration"
  }

  bucket_name := bucket.change.after.bucket
  not any_encryption_for_bucket(encryption_configs, bucket.address)

  msg := sprintf(
    "POLICY VIOLATION [s3-security]: S3 bucket '%s' has no server-side encryption configuration. Add aws_s3_bucket_server_side_encryption_configuration.",
    [bucket.address]
  )
}

any_encryption_for_bucket(configs, bucket_address) {
  config := input.resource_changes[_]
  config.type == "aws_s3_bucket_server_side_encryption_configuration"
  config.address in configs
}

# S3 buckets must have versioning enabled for state buckets
warn[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_s3_bucket_versioning"
  resource.change.after != null

  resource.change.after.versioning_configuration[_].status != "Enabled"

  msg := sprintf(
    "WARNING [s3-security]: '%s' has versioning disabled. Consider enabling for accidental deletion protection.",
    [resource.address]
  )
}
