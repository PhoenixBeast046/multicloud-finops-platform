locals {
  is_prod = var.environment == "prod"
  required_labels = {
    environment  = var.environment
    team         = var.team
    service-name = var.service_name
    cost-center  = replace(var.cost_center, "_", "-")
    managed-by   = "terraform"
  }
}

resource "random_password" "db_password" {
  length  = 32
  special = false
}

resource "google_secret_manager_secret" "db_password" {
  project   = var.project_id
  secret_id = "${var.instance_name}-db-password"

  replication {
    auto {}
  }

  labels = local.required_labels
}

resource "google_secret_manager_secret_version" "db_password" {
  secret      = google_secret_manager_secret.db_password.id
  secret_data = random_password.db_password.result
}

resource "google_sql_database_instance" "main" {
  project          = var.project_id
  name             = var.instance_name
  database_version = var.database_version
  region           = var.region

  deletion_protection = local.is_prod  # Required by OPA policy in prod

  settings {
    tier      = var.tier
    user_labels = local.required_labels

    backup_configuration {
      enabled                        = true
      start_time                     = "03:00"
      point_in_time_recovery_enabled = local.is_prod
      transaction_log_retention_days = local.is_prod ? 7 : 1
      backup_retention_settings {
        retained_backups = local.is_prod ? 30 : 7
      }
    }

    ip_configuration {
      ipv4_enabled    = false
      private_network = var.network_id
    }

    availability_type = local.is_prod ? "REGIONAL" : "ZONAL"

    insights_config {
      query_insights_enabled = local.is_prod
    }
  }
}

resource "google_sql_database" "main" {
  project  = var.project_id
  name     = var.db_name
  instance = google_sql_database_instance.main.name
}

resource "google_sql_user" "main" {
  project  = var.project_id
  name     = "dbadmin"
  instance = google_sql_database_instance.main.name
  password = random_password.db_password.result
}
