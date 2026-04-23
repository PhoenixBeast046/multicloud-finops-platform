package gcp.vm_size_limits

import future.keywords.in

# GCP machine types that require FinOps approval
restricted_machine_types := {
  "n2-standard-16", "n2-standard-32", "n2-standard-48", "n2-standard-64",
  "n2-highmem-16",  "n2-highmem-32",  "n2-highmem-48",
  "c2-standard-30", "c2-standard-60",
  "m1-ultramem-40", "m1-ultramem-80", "m1-megamem-96",
  "a2-highgpu-1g",  "a2-highgpu-2g",  "a2-highgpu-4g", "a2-highgpu-8g"
}

deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "google_compute_instance_template"
  resource.change.after != null

  resource.change.after.machine_type in restricted_machine_types
  labels := resource.change.after.labels
  not labels["approved-large-instance"]

  msg := sprintf(
    "POLICY VIOLATION [gcp-vm-size-limits]: Instance template '%s' uses restricted machine type '%s'. Add label 'approved-large-instance=true' after FinOps team approval.",
    [resource.address, resource.change.after.machine_type]
  )
}

deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "google_compute_instance"
  resource.change.after != null

  resource.change.after.machine_type in restricted_machine_types
  labels := resource.change.after.labels
  not labels["approved-large-instance"]

  msg := sprintf(
    "POLICY VIOLATION [gcp-vm-size-limits]: Instance '%s' uses restricted machine type '%s'. Requires FinOps approval label.",
    [resource.address, resource.change.after.machine_type]
  )
}
