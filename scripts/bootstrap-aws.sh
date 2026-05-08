#!/usr/bin/env bash
# Bootstrap AWS prerequisites for multicloud-finops-platform.
# Run this ONCE before first terraform apply.
#
# What this creates:
#   - S3 backend bucket (versioning + encryption)
#   - DynamoDB lock table
#   - Activates Cost Allocation Tags
#   - Sets up Cost Explorer (24h activation delay is normal)
#   - Creates ECR repository for cost-engine container
#
# Prerequisites: AWS CLI configured with admin privileges
# Usage: ./scripts/bootstrap-aws.sh [region]

set -euo pipefail

REGION="${1:-us-east-1}"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
BUCKET="finops-platform-tf-state"
DYNAMO_TABLE="finops-platform-tf-locks"
ECR_REPO="finops-cost-engine"

echo "Bootstrapping AWS account ${ACCOUNT_ID} in region ${REGION}..."

# ── Terraform State Backend ──────────────────────────────────────
echo "Creating S3 backend bucket: ${BUCKET}..."
if aws s3api head-bucket --bucket "${BUCKET}" 2>/dev/null; then
  echo "  Bucket already exists, skipping."
else
  aws s3api create-bucket \
    --bucket "${BUCKET}" \
    --region "${REGION}" \
    $([ "${REGION}" != "us-east-1" ] && echo "--create-bucket-configuration LocationConstraint=${REGION}" || true)

  aws s3api put-bucket-versioning \
    --bucket "${BUCKET}" \
    --versioning-configuration Status=Enabled

  aws s3api put-bucket-encryption \
    --bucket "${BUCKET}" \
    --server-side-encryption-configuration '{
      "Rules": [{
        "ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"},
        "BucketKeyEnabled": true
      }]
    }'

  aws s3api put-public-access-block \
    --bucket "${BUCKET}" \
    --public-access-block-configuration \
      "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

  echo "  Bucket created: ${BUCKET}"
fi

echo "Creating DynamoDB lock table: ${DYNAMO_TABLE}..."
if aws dynamodb describe-table --table-name "${DYNAMO_TABLE}" --region "${REGION}" 2>/dev/null; then
  echo "  Table already exists, skipping."
else
  aws dynamodb create-table \
    --table-name "${DYNAMO_TABLE}" \
    --attribute-definitions AttributeName=LockID,AttributeType=S \
    --key-schema AttributeName=LockID,KeyType=HASH \
    --billing-mode PAY_PER_REQUEST \
    --region "${REGION}"
  echo "  DynamoDB table created: ${DYNAMO_TABLE}"
fi

# ── ECR Repository ───────────────────────────────────────────────
echo "Creating ECR repository: ${ECR_REPO}..."
if aws ecr describe-repositories --repository-names "${ECR_REPO}" --region "${REGION}" 2>/dev/null; then
  echo "  Repository already exists."
else
  aws ecr create-repository \
    --repository-name "${ECR_REPO}" \
    --image-scanning-configuration scanOnPush=true \
    --encryption-configuration encryptionType=AES256 \
    --region "${REGION}"
  echo "  ECR repository created."
fi

# ── Cost Explorer + Cost Allocation Tags ─────────────────────────
echo "Activating Cost Allocation Tags..."
echo "  NOTE: If first time enabling Cost Explorer, tags become available within 24 hours."

aws ce update-cost-allocation-tags-status \
  --cost-allocation-tags-status \
    TagKey=Environment,Status=Active \
    TagKey=Team,Status=Active \
    TagKey=Service,Status=Active \
    TagKey=CostCenter,Status=Active \
    TagKey=ManagedBy,Status=Active \
  --region us-east-1 \
  2>/dev/null || echo "  Cost allocation tag update skipped (may need Cost Explorer enabled first)."

# ── SSM Parameters (placeholders) ───────────────────────────────
echo "Creating SSM parameter placeholders..."

aws ssm put-parameter \
  --name "/finops/slack-webhook" \
  --type SecureString \
  --value "https://hooks.slack.com/services/REPLACE_ME" \
  --description "Slack webhook URL for FinOps alerts" \
  --overwrite \
  --region "${REGION}" \
  2>/dev/null || true

echo ""
echo "AWS bootstrap complete!"
echo ""
echo "Next steps:"
echo "  1. Update /finops/slack-webhook in SSM with your real Slack webhook URL"
echo "  2. Update terraform.tfvars files with your bucket name"
echo "  3. Run: cd terraform/environments/aws-dev && terraform init && terraform plan"
