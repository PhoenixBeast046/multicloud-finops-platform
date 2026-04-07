# Terraform backend configuration reference
# Each environment configures its own backend in its main.tf.
# This file documents the shared backend resources.
#
# AWS backend resources (created by scripts/bootstrap-aws.sh):
#   S3 bucket:      finops-platform-tf-state (us-east-1, versioning+encryption enabled)
#   DynamoDB table: finops-platform-tf-locks (LockID partition key, PAY_PER_REQUEST)
#
# GCP backend resources (created by scripts/bootstrap-gcp.sh):
#   GCS bucket: finops-platform-tf-state (uniform access, versioning enabled)
#
# State key structure:
#   aws-dev/terraform.tfstate
#   aws-prod/terraform.tfstate
#   gcp-dev/terraform.tfstate
#   gcp-prod/terraform.tfstate
