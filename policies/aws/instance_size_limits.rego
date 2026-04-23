package aws.instance_size_limits

import future.keywords.in

# Instance types above this threshold require explicit approval tag
restricted_instance_types := {
  "m5.4xlarge",  "m5.8xlarge",  "m5.12xlarge", "m5.16xlarge", "m5.24xlarge",
  "m6i.4xlarge", "m6i.8xlarge", "m6i.12xlarge",
  "c5.4xlarge",  "c5.9xlarge",  "c5.18xlarge",
  "r5.4xlarge",  "r5.8xlarge",  "r5.12xlarge",
  "r6i.4xlarge", "r6i.8xlarge",
  "x1.16xlarge", "x1.32xlarge",
  "p3.2xlarge",  "p3.8xlarge",  "p3.16xlarge",
  "g4dn.4xlarge","g4dn.8xlarge","g4dn.12xlarge"
}

deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_instance"
  resource.change.after != null

  resource.change.after.instance_type in restricted_instance_types
  not resource.change.after.tags["approved-large-instance"]

  msg := sprintf(
    "POLICY VIOLATION [instance-size-limits]: Instance type '%s' in resource '%s' exceeds size limit. Add tag 'approved-large-instance=true' after getting FinOps team approval.",
    [resource.change.after.instance_type, resource.address]
  )
}

# Also check launch templates
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_launch_template"
  resource.change.after != null

  resource.change.after.instance_type in restricted_instance_types
  not resource.change.after.tags["approved-large-instance"]

  msg := sprintf(
    "POLICY VIOLATION [instance-size-limits]: Launch template '%s' uses restricted instance type '%s'. Requires FinOps approval tag.",
    [resource.address, resource.change.after.instance_type]
  )
}
