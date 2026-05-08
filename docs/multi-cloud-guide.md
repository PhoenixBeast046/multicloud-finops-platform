# Multi-Cloud Guide

How to work with the Terraform multi-cloud abstraction, and how to add a new cloud provider.

## Shared Variable Contract

Every compute module (AWS and GCP) accepts the same variable names:

| Variable | Type | Description |
|----------|------|-------------|
| `environment` | string | `dev`, `staging`, or `prod` |
| `team` | string | Owning team (e.g. `platform`, `backend`) |
| `service_name` | string | Service identifier for naming and tagging |
| `cost_center` | string | Cost center code (e.g. `CC-001`) |
| `instance_type` | string | Compute instance type (e.g. `t3.medium`, `e2-medium`) |
| `min_instances` | number | Minimum ASG/MIG size |
| `max_instances` | number | Maximum ASG/MIG size |
| `use_spot` | bool | Enable Spot (AWS) or Preemptible (GCP) instances |

The `cloud_provider` variable selects which module to invoke in environment configs:

```hcl
# aws-dev/main.tf — calls AWS modules
module "compute" {
  source = "../../modules/aws/compute"
  # ... same vars as gcp/compute ...
}

# gcp-dev/main.tf — calls GCP modules
module "compute" {
  source = "../../modules/gcp/compute"
  # ... same vars as aws/compute ...
}
```

## Tag vs Label Naming Convention

AWS tags use PascalCase keys; GCP labels use lowercase-hyphenated keys.

| Concept | AWS Tag | GCP Label |
|---------|---------|-----------|
| Environment | `Environment` | `environment` |
| Team | `Team` | `team` |
| Service | `Service` | `service-name` |
| Cost Center | `CostCenter` | `cost-center` |
| Managed by | `ManagedBy` | `managed-by` |

The `terraform/modules/shared/tagging/main.tf` module generates both formats from the same input variables.

## Adding a New Cloud Provider

To add a third cloud (e.g. Azure), follow this pattern:

### 1. Create the module structure

```
terraform/modules/azure/
├── compute/
│   ├── main.tf      # Azure VM Scale Set with same variable contract
│   ├── variables.tf # Same variable names as aws/compute and gcp/compute
│   └── outputs.tf
├── networking/
├── storage/
└── database/
```

### 2. Map the shared variable contract

In `terraform/modules/azure/compute/variables.tf`, use **identical variable names** to the AWS/GCP modules. Only add Azure-specific variables (like `resource_group_name`) as additional optional variables.

### 3. Map tags to Azure tags

Azure uses the same key-value tagging model as AWS. Use the output from `modules/shared/tagging` directly:

```hcl
resource "azurerm_resource_group" "main" {
  tags = module.tagging.aws_tags  # Same format works for Azure
}
```

### 4. Create an environment config

```
terraform/environments/
└── azure-dev/
    ├── main.tf         # Calls azure/ modules
    └── terraform.tfvars
```

### 5. Add OPA policies

Create `policies/azure/` with `.rego` files following the same `deny[msg]` pattern. The `tfplan.json` format is provider-agnostic.

### 6. Add to CI matrix

In `.github/workflows/terraform-pr.yml`, add `azure-dev` and `azure-prod` to the `matrix.environment` list.

### 7. Update the cost engine

Add an Azure cost fetcher in `cost-engine/src/utils/azure_cost.py` using the Azure Cost Management API. Then call it from `anomaly_detector.py` alongside the AWS and GCP fetchers.

## Working with Multiple Clouds in One Project

The platform supports running on AWS-only, GCP-only, or both simultaneously.

**AWS-only setup:** Deploy `terraform/environments/aws-dev` and `aws-prod` only.

**GCP-only setup:** Deploy `terraform/environments/gcp-dev` and `gcp-prod` only.

**Multi-cloud setup (recommended):** Deploy all four environments. The cost engine aggregates spend from both clouds automatically.

The dashboard shows AWS and GCP costs side-by-side regardless of which environments are active.
