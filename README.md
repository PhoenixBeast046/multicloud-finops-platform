# multicloud-finops-platform

> Terraform-based multi-cloud platform (AWS + GCP) with automated cost intelligence: anomaly detection, rightsizing recommendations, Spot interruption handling, OPA policy enforcement, and a public cost dashboard.

![Terraform](https://img.shields.io/badge/Terraform-1.6+-7B42BC?logo=terraform)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python)
![AWS](https://img.shields.io/badge/AWS-Lambda%20%7C%20EKS%20%7C%20Cost%20Explorer-FF9900?logo=amazonaws)
![GCP](https://img.shields.io/badge/GCP-GKE%20%7C%20Cloud%20Billing-4285F4?logo=googlecloud)
![OPA](https://img.shields.io/badge/OPA-Conftest-7D3C98)

---

## What this demonstrates

| Area | What's built |
|------|-------------|
| **Multi-cloud IaC** | Single Terraform variable interface (`environment`, `team`, `service_name`, `use_spot`) works identically on AWS and GCP — teams don't need to know which cloud they're on |
| **Policy-as-code** | OPA + Conftest blocks non-compliant resources in CI: missing tags, public S3 buckets, oversized instances without approval, RDS without deletion protection in prod |
| **Cost anomaly detection** | 2-sigma rolling 30-day statistical analysis per service — flags spend spikes with < $10/day noise floor |
| **Rightsizing** | CloudWatch 14-day CPU analysis flags < 10% average utilization, recommends downsizes with $ savings estimates |
| **Spot management** | EventBridge → Lambda → kubectl cordon+drain in the 2-minute interruption window |
| **Drift detection** | Daily `terraform plan -detailed-exitcode` across all environments, creates GitHub issues when infrastructure diverges |
| **Public dashboard** | Static HTML/Chart.js — anomalies, rightsizing table, cloud spend breakdown, Spot ratio — served via S3 + CloudFront |

---

## Architecture

```
GitHub PR
  └── OPA/Conftest: block non-compliant Terraform before apply
  └── Infracost: show cost delta on every PR

EventBridge (daily)
  ├── anomaly_detector   → Cost Explorer + GCP Billing → alert if 2σ spike
  ├── rightsizing_engine → CloudWatch CPU (14d) → flag < 10% avg utilization
  ├── tag_compliance     → scan all resources for missing tags → auto-tag or report
  └── cost_report        → weekly spend by team + cloud → S3 HTML report + Slack

EventBridge (Spot interruption)
  └── spot_manager → kubectl cordon + drain in 90s

S3 + CloudFront
  └── Static dashboard: anomalies, rightsizing, team spend, Spot ratio

GitHub Actions (daily)
  └── terraform plan -detailed-exitcode → open issue if drift detected
```

See [docs/architecture.md](docs/architecture.md) for the full system diagram.

---

## Repository Structure

```
multicloud-finops-platform/
├── terraform/
│   ├── modules/
│   │   ├── aws/          # compute, networking, storage, database, kubernetes
│   │   ├── gcp/          # compute, networking, storage, database, kubernetes
│   │   └── shared/       # tagging (AWS + GCP label maps), cost-estimate
│   └── environments/
│       ├── aws-dev/      # terraform.tfvars + main.tf
│       ├── aws-prod/
│       ├── gcp-dev/
│       └── gcp-prod/
├── policies/
│   ├── aws/              # required_tags, s3_security, instance_size_limits, rds_production
│   ├── gcp/              # required_labels, vm_size_limits
│   └── shared/           # cost_threshold (Infracost-based)
├── cost-engine/
│   ├── src/              # anomaly_detector, rightsizing_engine, spot_manager,
│   │   │                 # tag_compliance, cost_report
│   │   └── utils/        # aws_cost_explorer, gcp_billing, cloudwatch, notifier
│   ├── tests/            # unit tests + fixtures
│   └── Dockerfile        # Lambda container image (single image, 5 functions)
├── dashboard/            # index.html, CSS, Chart.js — static cost dashboard
├── scripts/
│   ├── bootstrap-aws.sh  # create S3 backend, DynamoDB, ECR, activate Cost Allocation Tags
│   ├── bootstrap-gcp.sh  # enable APIs, create GCS backend, service account
│   └── demo-anomaly.sh   # launch 5x m5.2xlarge to simulate a cost spike
└── docs/
    ├── architecture.md
    ├── policy-guide.md
    ├── cost-engine-guide.md
    └── multi-cloud-guide.md
```

---

## Stack

**Infrastructure:** Terraform 1.6+ · AWS (EC2/ASG, EKS, Lambda, EventBridge, Cost Explorer, CloudWatch, S3, CloudFront, RDS, Secrets Manager) · GCP (GCE, GKE, Cloud SQL, Cloud Storage, Cloud Billing API)

**Cost Intelligence:** Python 3.12 · boto3 · google-cloud-bigquery · Lambda container image

**Policy-as-Code:** OPA · Conftest · Infracost

**CI/CD:** GitHub Actions · OIDC auth (no static AWS/GCP credentials stored)

**Dashboard:** Chart.js 4 · Vanilla JS · CSS custom properties · S3 + CloudFront

---

## Getting Started

### Prerequisites

- AWS CLI configured with admin access
- GCP `gcloud` CLI authenticated
- Terraform 1.6+
- Docker (for cost-engine container builds)
- `conftest` (for local policy testing)

### 1. Bootstrap cloud backends

```bash
# AWS (creates S3 state bucket, DynamoDB lock table, ECR repo)
./scripts/bootstrap-aws.sh us-east-1

# GCP (enables APIs, creates GCS bucket, service account)
./scripts/bootstrap-gcp.sh your-gcp-project-id
```

### 2. Configure environments

```bash
# Update bucket names in tfvars (must be globally unique)
vim terraform/environments/aws-dev/terraform.tfvars
vim terraform/environments/gcp-dev/terraform.tfvars
```

### 3. Deploy infrastructure

```bash
# AWS dev
cd terraform/environments/aws-dev
terraform init && terraform plan && terraform apply

# GCP dev
cd terraform/environments/gcp-dev
terraform init && terraform plan && terraform apply
```

### 4. Deploy the cost engine

```bash
# Build and push the Lambda container image
cd cost-engine
docker build -t finops-cost-engine .
aws ecr get-login-password | docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com
docker tag finops-cost-engine <account>.dkr.ecr.us-east-1.amazonaws.com/finops-cost-engine:latest
docker push <account>.dkr.ecr.us-east-1.amazonaws.com/finops-cost-engine:latest
```

### 5. Deploy the dashboard

```bash
./dashboard/deploy.sh your-dashboard-bucket-name your-cloudfront-distribution-id
```

### 6. Trigger your first cost analysis

```bash
# Trigger anomaly detection manually
aws lambda invoke \
  --function-name finops-anomaly-detector \
  --payload '{}' \
  /tmp/response.json

cat /tmp/response.json
```

---

## Running Tests

```bash
# Python unit tests (no AWS credentials required)
cd cost-engine
pip install -r requirements.txt pytest
pytest tests/ -v

# OPA policy tests
opa test policies/ -v

# Terraform validation
terraform -chdir=terraform/environments/aws-dev validate
```

---

## Key Interview Talking Points

**"How do you handle multi-cloud Terraform?"**
Shared variable contract: same input names across AWS and GCP modules. `cloud_provider` variable switches which module set is called. Teams consume the compute/networking/storage modules without needing to know which cloud they're running on.

**"Tell me about cost optimization work you've done."**
Anomaly detection compares rolling 7-day vs 30-day average per service using 2-sigma thresholds. Rightsizing engine uses 14-day CloudWatch metrics to flag instances with < 10% avg CPU. Built public dashboard showing live spend by team and cloud.

**"How do you prevent cost overruns before they happen?"**
Infracost on every PR shows estimated monthly cost delta. OPA policies block oversized instances without an approval tag and flag resources estimated > $500/month. Tag compliance ensures every resource is attributable to a team.

**"How do you handle Spot interruptions?"**
EventBridge rule fires on the 2-minute AWS warning. Lambda cordons the K8s node (stops new scheduling), then drains with a 90s timeout — 30s buffer before termination. ASG automatically launches an On-Demand replacement.

**"What's your policy-as-code approach?"**
OPA + Conftest run against `terraform plan -json` output in CI — before resources exist. Policies cover tag compliance, S3 security baselines, cost guardrails, and prod-specific requirements (RDS deletion protection, Multi-AZ). Blocking policies fail the PR; warnings post a comment.

---

## Live Dashboard

[Link to CloudFront URL — deploy and update this]

---

## Related Projects

- [eks-gitops-platform](https://github.com/PhoenixBeast046/eks-gitops-platform) — Production-grade EKS with GitOps, canary deployments, and full observability
