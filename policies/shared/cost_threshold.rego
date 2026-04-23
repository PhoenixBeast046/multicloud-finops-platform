package shared.cost_threshold

# Resources estimated to cost > $500/month require explicit approval.
# Infracost must be run before Conftest to produce cost estimates.
# This policy reads from the Infracost JSON output (infracost.json).
#
# Usage:
#   infracost breakdown --path . --format json --out-file infracost.json
#   conftest test infracost.json --policy policies/shared/ --input infracost

deny[msg] {
  # Parse Infracost JSON output format
  project := input.projects[_]
  resource := project.breakdown.resources[_]

  monthly_cost := to_number(resource.monthlyCost)
  monthly_cost > 500

  tags := resource.tags
  not tags["approved-high-cost"]

  msg := sprintf(
    "POLICY VIOLATION [cost-threshold]: Resource '%s' has estimated monthly cost of $%.2f which exceeds $500 limit. Add tag 'approved-high-cost=true' (or label for GCP) after FinOps review.",
    [resource.name, monthly_cost]
  )
}

warn[msg] {
  project := input.projects[_]
  resource := project.breakdown.resources[_]

  monthly_cost := to_number(resource.monthlyCost)
  monthly_cost > 200
  monthly_cost <= 500

  msg := sprintf(
    "WARNING [cost-threshold]: Resource '%s' has estimated monthly cost of $%.2f. Review with team before merging.",
    [resource.name, monthly_cost]
  )
}
