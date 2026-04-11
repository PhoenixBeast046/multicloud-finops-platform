# Activate Cost Allocation Tags so Cost Explorer can group by them.
# NOTE: Tags must exist on resources before they appear in Cost Explorer.
# There is no Terraform resource for this — it's done via AWS CLI in bootstrap.
# This file documents the required tags and serves as infrastructure-as-code reference.

# Required cost allocation tags (activate via AWS Console or bootstrap-aws.sh):
# - Environment
# - Team
# - Service
# - CostCenter

# Cost Explorer configuration is managed in bootstrap-aws.sh:
#   aws ce create-cost-category-definition ...
#   aws ce update-cost-allocation-tags-status ...

# This resource creates a local file listing which tags to activate.
resource "local_file" "cost_allocation_tags" {
  filename = "${path.root}/cost-allocation-tags.txt"
  content  = <<-EOF
    Required Cost Allocation Tags (activate in AWS Console > Billing > Cost Allocation Tags):
    - Environment
    - Team
    - Service
    - CostCenter
    - ManagedBy
  EOF
}
