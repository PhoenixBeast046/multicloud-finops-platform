# Infracost integration module
# This module documents how Infracost is wired into the CI pipeline.
# Actual cost estimation runs in .github/workflows/infracost.yml.
#
# To run locally:
#   infracost breakdown --path terraform/environments/aws-prod
#   infracost diff --path terraform/environments/aws-prod --compare-to infracost-base.json
#
# Cost guardrails:
#   - Any resource estimated > $500/month requires tag: approved-high-cost=true
#   - Enforced via policies/shared/cost_threshold.rego

output "usage_notes" {
  description = "Infracost integration notes"
  value       = "Run: infracost breakdown --path terraform/environments/<env>"
}
