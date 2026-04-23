package gcp.required_labels

import future.keywords.in

required_labels := {"environment", "team", "service-name", "cost-center"}

# GCP resource types that must carry required labels
labeled_resource_types := {
  "google_compute_instance",
  "google_compute_instance_template",
  "google_compute_instance_group_manager",
  "google_sql_database_instance",
  "google_storage_bucket",
  "google_container_cluster",
  "google_container_node_pool"
}

deny[msg] {
  resource := input.resource_changes[_]
  resource.type in labeled_resource_types
  resource.change.after != null

  existing_labels := {key | resource.change.after.labels[key]}
  missing := required_labels - existing_labels
  count(missing) > 0

  msg := sprintf(
    "POLICY VIOLATION [gcp-required-labels]: Resource '%s' (type: %s) is missing required labels: %v. All GCP resources must carry: environment, team, service-name, cost-center.",
    [resource.address, resource.type, missing]
  )
}

# Node pool labels
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "google_container_node_pool"
  resource.change.after != null

  node_config := resource.change.after.node_config[_]
  existing_labels := {key | node_config.labels[key]}
  missing := required_labels - existing_labels
  count(missing) > 0

  msg := sprintf(
    "POLICY VIOLATION [gcp-required-labels]: GKE node pool '%s' node_config is missing required labels: %v.",
    [resource.address, missing]
  )
}
