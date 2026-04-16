output "instance_group_manager_name" {
  description = "Instance group manager name"
  value       = google_compute_instance_group_manager.main.name
}

output "instance_template_id" {
  description = "Instance template self link"
  value       = google_compute_instance_template.main.id
}

output "service_account_email" {
  description = "Service account email for compute instances"
  value       = google_service_account.compute.email
}
