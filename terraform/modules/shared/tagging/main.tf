# Shared tagging module — generates consistent tag/label maps
# Used by both AWS and GCP modules to enforce the same metadata contract.

variable "environment"  { type = string }
variable "team"         { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }
variable "extra_tags"   { type = map(string); default = {} }

locals {
  # AWS-compatible tags (PascalCase keys)
  aws_tags = merge({
    Environment = var.environment
    Team        = var.team
    Service     = var.service_name
    CostCenter  = var.cost_center
    ManagedBy   = "terraform"
  }, var.extra_tags)

  # GCP-compatible labels (lowercase, hyphens only)
  gcp_labels = {
    environment  = lower(var.environment)
    team         = lower(var.team)
    service-name = lower(replace(var.service_name, "_", "-"))
    cost-center  = lower(replace(var.cost_center, "_", "-"))
    managed-by   = "terraform"
  }
}

output "aws_tags" {
  description = "AWS-compatible tag map (PascalCase keys)"
  value       = local.aws_tags
}

output "gcp_labels" {
  description = "GCP-compatible label map (lowercase-hyphenated keys)"
  value       = local.gcp_labels
}
