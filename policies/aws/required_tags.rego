package aws.required_tags

import future.keywords.in

required_tags := {"Environment", "Team", "Service", "CostCenter"}

# Resources that must carry required tags
tagged_resource_types := {
  "aws_instance",
  "aws_autoscaling_group",
  "aws_s3_bucket",
  "aws_db_instance",
  "aws_eks_cluster",
  "aws_lambda_function"
}

deny[msg] {
  resource := input.resource_changes[_]
  resource.type in tagged_resource_types
  resource.change.after != null

  existing_tags := {key | resource.change.after.tags[key]}
  missing := required_tags - existing_tags
  count(missing) > 0

  msg := sprintf(
    "POLICY VIOLATION [required-tags]: Resource '%s' (type: %s) is missing required tags: %v. All resources must carry: Environment, Team, Service, CostCenter.",
    [resource.address, resource.type, missing]
  )
}

# Also check tag_specifications in launch templates
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_launch_template"
  resource.change.after != null

  tag_specs := resource.change.after.tag_specifications
  count(tag_specs) == 0

  msg := sprintf(
    "POLICY VIOLATION [required-tags]: Launch template '%s' has no tag_specifications. EC2 instances must propagate required tags.",
    [resource.address]
  )
}
