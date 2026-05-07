#!/usr/bin/env bash
# Deploy the FinOps dashboard to S3 + CloudFront
# Usage: ./deploy.sh <bucket-name> [cloudfront-distribution-id]
# Example: ./deploy.sh finops-dashboard-prod-abc123 E1234ABCDEFGH

set -euo pipefail

BUCKET="${1:?Usage: ./deploy.sh <bucket-name> [cloudfront-distribution-id]}"
CF_DIST="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Deploying FinOps dashboard to s3://${BUCKET}..."

# Sync dashboard files
aws s3 sync "${SCRIPT_DIR}/" "s3://${BUCKET}/" \
  --delete \
  --exclude ".DS_Store" \
  --exclude "deploy.sh" \
  --cache-control "public, max-age=300" \
  --content-type "text/html" \
  --include "*.html"

# Sync CSS and JS with longer cache
aws s3 sync "${SCRIPT_DIR}/css/" "s3://${BUCKET}/css/" \
  --cache-control "public, max-age=86400"

aws s3 sync "${SCRIPT_DIR}/js/" "s3://${BUCKET}/js/" \
  --cache-control "public, max-age=86400"

echo "Dashboard files uploaded."

# Invalidate CloudFront cache if distribution ID provided
if [[ -n "${CF_DIST}" ]]; then
  echo "Invalidating CloudFront distribution ${CF_DIST}..."
  aws cloudfront create-invalidation \
    --distribution-id "${CF_DIST}" \
    --paths "/*" \
    --no-cli-pager
  echo "CloudFront invalidation created."
fi

echo "Dashboard deployed successfully."
if [[ -n "${CF_DIST}" ]]; then
  echo "URL: https://$(aws cloudfront get-distribution --id "${CF_DIST}" --query 'Distribution.DomainName' --output text)"
fi
