# Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                    TERRAFORM MULTI-CLOUD LAYER                      │
│                                                                     │
│   One variable switches cloud target: var.cloud_provider            │
│                                                                     │
│   ┌─────────────────────┐    ┌─────────────────────┐               │
│   │     AWS Modules      │    │     GCP Modules      │               │
│   │  VPC, EKS, EC2, RDS  │    │  VPC, GKE, GCE, SQL  │               │
│   │  S3, Lambda, SQS     │    │  GCS, Cloud Run      │               │
│   │  Cost Allocation Tags│    │  Labels (equivalent) │               │
│   └─────────────────────┘    └─────────────────────┘               │
│                                                                     │
│   Shared Interface:                                                 │
│   ├── inputs: environment, team, service_name, instance_type        │
│   ├── outputs: endpoint, resource_id, estimated_monthly_cost        │
│   └── tagging: enforced via OPA policy (blocks if missing)         │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  POLICY-AS-CODE LAYER (OPA + Conftest)              │
│                                                                     │
│   Runs in GitHub Actions on every Terraform PR                      │
│                                                                     │
│   Policies enforced:                                                │
│   ├── All resources must have tags: env, team, service, cost-center │
│   ├── S3 buckets must have encryption + block public access         │
│   ├── EC2 instances must not exceed m5.2xlarge without approval     │
│   ├── RDS must have deletion protection in prod                     │
│   ├── GCP: VMs must carry labels equivalent to AWS tags             │
│   └── Any resource estimated > $500/month requires approval tag    │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│               COST INTELLIGENCE ENGINE (Python + Lambda)            │
│                                                                     │
│   Runs daily via EventBridge schedule                               │
│                                                                     │
│   anomaly_detector.py                                               │
│   ├── Pulls AWS Cost Explorer + GCP Billing API (30 days)          │
│   ├── Builds per-service daily cost time series                     │
│   ├── Computes mean + 2σ threshold on baseline (days 1-23)         │
│   └── Flags services where 7-day avg > threshold AND > $10/day     │
│                                                                     │
│   rightsizing_engine.py                                             │
│   ├── Queries CloudWatch: CPU over last 14 days per instance        │
│   ├── Flags EC2/RDS instances with avg CPU < 10% as oversized      │
│   └── Generates: current → suggested type + monthly savings        │
│                                                                     │
│   spot_manager.py                                                   │
│   ├── Triggered by EventBridge on 2-minute Spot interruption notice │
│   ├── kubectl cordon: prevents new pod scheduling                   │
│   └── kubectl drain --timeout=90s: graceful pod eviction           │
│                                                                     │
│   tag_compliance.py                                                 │
│   ├── Scans EC2, RDS, S3, Lambda for missing required tags          │
│   ├── Auto-tags where pattern allows (env prefix, team in name)    │
│   └── Reports untaggable resources for manual review               │
│                                                                     │
│   cost_report.py                                                    │
│   ├── Weekly spend aggregation by team + service + cloud            │
│   ├── Uploads HTML report to S3                                     │
│   └── Posts Slack webhook summary                                   │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   PUBLIC COST DASHBOARD                             │
│                                                                     │
│   Static HTML/CSS/JS → S3 → CloudFront (HTTPS)                     │
│                                                                     │
│   Metric cards:                                                     │
│   ├── AWS weekly spend (+ delta vs prior week)                     │
│   ├── GCP weekly spend                                              │
│   ├── Anomaly count                                                 │
│   ├── Rightsizing savings available                                 │
│   ├── Spot usage % (EC2)                                            │
│   └── Tag compliance %                                              │
│                                                                     │
│   Charts (Chart.js):                                                │
│   ├── AWS vs GCP weekly spend (bar)                                 │
│   ├── Spend by team (doughnut)                                      │
│   ├── Spot vs On-Demand ratio (doughnut)                           │
│   └── Top services by weekly spend (horizontal bar)                │
│                                                                     │
│   Tables:                                                           │
│   ├── Cost anomalies (service, baseline, recent, spike%)           │
│   └── Rightsizing recommendations (type, CPU, savings)             │
└─────────────────────────────────────────────────────────────────────┘
```

## Key Design Decisions

### Multi-Cloud Terraform Abstraction
The AWS and GCP modules share the same variable names (`environment`, `team`, `service_name`, `cost_center`, `instance_type`, `min_instances`, `max_instances`, `use_spot`). Teams consume modules without needing to know which cloud they're running on.

AWS tags and GCP labels are normalized to the same semantic keys — the only difference is casing (`Environment` vs `environment`) and separators (`CostCenter` vs `cost-center`).

### Statistical Anomaly Detection
The detector uses a 30-day rolling window split into:
- **Baseline**: days 1-23 (compute mean and std)
- **Recent**: last 7 days (compare average to baseline)

A 2-sigma threshold was chosen as a balance: sensitive enough to catch genuine spikes, robust enough to ignore normal day-to-day variance. The $10/day noise floor prevents false positives on tiny services.

### OPA Policy-as-Code
Policies run against `terraform plan -json` output (not the live state), so enforcement happens before resources are created. This is the shift-left approach: block non-compliant infra at PR review time rather than reacting after deployment.

### Zero Static Credentials
- GitHub Actions → AWS: OIDC (no access keys stored)
- Lambda → AWS: IAM roles (IRSA pattern for EKS workloads)
- Lambda → GCP: Workload Identity (for GKE workloads)

### Spot Interruption Safety Window
AWS provides a 2-minute warning before Spot termination. The drain handler uses a 90-second timeout — leaving 30 seconds of buffer for the Lambda invocation overhead and kubectl API calls.

## Data Flow

```
EventBridge (daily 06:00 UTC)
    └── Lambda: anomaly_detector
            ├── Cost Explorer API (AWS)
            ├── BigQuery Billing Export (GCP)
            ├── → anomalies.json → S3
            └── → Slack alert (if anomalies found)

EventBridge (daily 06:30 UTC)
    └── Lambda: rightsizing_engine
            ├── EC2 describe-instances
            ├── CloudWatch CPU metrics (14d)
            └── → rightsizing.json → S3

EventBridge (daily 07:00 UTC)
    └── Lambda: tag_compliance
            ├── Resource Groups Tagging API
            └── → tag-compliance.json → S3

EventBridge (weekly Sunday 08:00 UTC)
    └── Lambda: cost_report
            ├── Cost Explorer + GCP Billing
            ├── → summary.json → S3
            ├── → HTML report → S3
            └── → Slack weekly summary

EventBridge (Spot interruption notice)
    └── Lambda: spot_manager
            ├── EC2 describe-instances (get node name)
            ├── kubectl cordon <node>
            ├── kubectl drain <node>
            └── EC2 create-tags (SpotInterrupted=true)

GitHub Actions (daily 08:00 UTC)
    └── terraform plan -detailed-exitcode
            └── exit 2 → create GitHub issue (drift detected)
```
