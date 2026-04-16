output "connection_name" {
  description = "Cloud SQL connection name (project:region:instance)"
  value       = google_sql_database_instance.main.connection_name
}

output "private_ip_address" {
  description = "Private IP address of the instance"
  value       = google_sql_database_instance.main.private_ip_address
  sensitive   = true
}

output "secret_id" {
  description = "Secret Manager secret ID holding the DB password"
  value       = google_secret_manager_secret.db_password.secret_id
}
