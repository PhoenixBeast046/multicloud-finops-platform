#!/usr/bin/env bash
# Bootstrap GCP prerequisites for multicloud-finops-platform.
# Run this ONCE before first terraform apply for GCP environments.
#
# What this creates:
#   - GCS backend bucket for Terraform state
#   - Service account for Terraform with required roles
#   - Enables required GCP APIs
#   - Sets up billing export (manual step — instructions provided)
#
# Prerequisites: gcloud CLI authenticated with Owner/Editor privileges
# Usage: ./scripts/bootstrap-gcp.sh <project-id> [region]

set -euo pipefail

PROJECT_ID="${1:?Usage: ./scripts/bootstrap-gcp.sh <project-id> [region]}"
REGION="${2:-us-central1}"
BUCKET="finops-platform-tf-state-${PROJECT_ID}"
SA_NAME="finops-terraform"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

echo "Bootstrapping GCP project: ${PROJECT_ID}..."

# ── Enable APIs ──────────────────────────────────────────────────
echo "Enabling required GCP APIs..."
gcloud services enable \
  compute.googleapis.com \
  container.googleapis.com \
  sqladmin.googleapis.com \
  storage.googleapis.com \
  cloudbilling.googleapis.com \
  monitoring.googleapis.com \
  logging.googleapis.com \
  secretmanager.googleapis.com \
  cloudresourcemanager.googleapis.com \
  iam.googleapis.com \
  bigquery.googleapis.com \
  --project="${PROJECT_ID}"

echo "  APIs enabled."

# ── GCS State Backend ────────────────────────────────────────────
echo "Creating GCS backend bucket: ${BUCKET}..."
if gcloud storage buckets describe "gs://${BUCKET}" 2>/dev/null; then
  echo "  Bucket already exists."
else
  gcloud storage buckets create "gs://${BUCKET}" \
    --project="${PROJECT_ID}" \
    --location="${REGION}" \
    --uniform-bucket-level-access \
    --public-access-prevention

  gcloud storage buckets update "gs://${BUCKET}" \
    --versioning

  echo "  Bucket created: gs://${BUCKET}"
fi

# ── Terraform Service Account ────────────────────────────────────
echo "Creating Terraform service account: ${SA_NAME}..."
if gcloud iam service-accounts describe "${SA_EMAIL}" --project="${PROJECT_ID}" 2>/dev/null; then
  echo "  Service account already exists."
else
  gcloud iam service-accounts create "${SA_NAME}" \
    --project="${PROJECT_ID}" \
    --display-name="Terraform Service Account for FinOps Platform"
  echo "  Service account created."
fi

echo "Assigning IAM roles to Terraform SA..."
ROLES=(
  "roles/compute.admin"
  "roles/container.admin"
  "roles/cloudsql.admin"
  "roles/storage.admin"
  "roles/iam.serviceAccountAdmin"
  "roles/iam.roleAdmin"
  "roles/resourcemanager.projectIamAdmin"
  "roles/secretmanager.admin"
  "roles/monitoring.admin"
  "roles/logging.admin"
)

for ROLE in "${ROLES[@]}"; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="${ROLE}" \
    --quiet 2>/dev/null || echo "  Warning: failed to add role ${ROLE}"
done

# Grant bucket access to Terraform SA
gcloud storage buckets add-iam-policy-binding "gs://${BUCKET}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectAdmin"

echo "  IAM roles assigned."

# ── Billing Export Instructions ──────────────────────────────────
echo ""
echo "MANUAL STEP REQUIRED: Set up BigQuery Billing Export"
echo "  1. Go to: https://console.cloud.google.com/billing"
echo "  2. Select your billing account → Billing Export"
echo "  3. Enable 'Standard usage cost' export to BigQuery"
echo "  4. Dataset: billing_export, Table prefix: gcp_billing_export_v1"
echo "  5. Set env vars in Lambda: GCP_PROJECT_ID, GCP_BILLING_DATASET, GCP_BILLING_TABLE"
echo ""
echo "GCP bootstrap complete!"
echo ""
echo "Next steps:"
echo "  1. Complete the BigQuery billing export setup above"
echo "  2. Update gcp-dev/terraform.tfvars with your project ID: ${PROJECT_ID}"
echo "  3. Run: cd terraform/environments/gcp-dev && terraform init && terraform plan"
