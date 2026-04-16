locals {
  # GCP labels = AWS tags equivalent (same keys, lowercase)
  required_labels = {
    environment  = var.environment
    team         = var.team
    service-name = var.service_name
    cost-center  = replace(var.cost_center, "_", "-")
    managed-by   = "terraform"
  }
}

data "google_compute_image" "debian" {
  family  = "debian-12"
  project = "debian-cloud"
}

resource "google_service_account" "compute" {
  project      = var.project_id
  account_id   = "${var.service_name}-compute"
  display_name = "${var.service_name} Compute SA"
}

resource "google_project_iam_member" "compute_monitoring" {
  project = var.project_id
  role    = "roles/monitoring.metricWriter"
  member  = "serviceAccount:${google_service_account.compute.email}"
}

resource "google_project_iam_member" "compute_logging" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.compute.email}"
}

resource "google_compute_instance_template" "main" {
  project      = var.project_id
  name_prefix  = "${var.service_name}-"
  machine_type = var.instance_type
  region       = var.region

  labels = local.required_labels

  disk {
    source_image = data.google_compute_image.debian.self_link
    auto_delete  = true
    boot         = true
    disk_size_gb = var.disk_size_gb
    disk_type    = "pd-ssd"
  }

  network_interface {
    network    = var.network
    subnetwork = var.subnetwork
  }

  scheduling {
    preemptible         = var.use_spot
    automatic_restart   = !var.use_spot
    on_host_maintenance = var.use_spot ? "TERMINATE" : "MIGRATE"
  }

  service_account {
    email  = google_service_account.compute.email
    scopes = ["cloud-platform"]
  }

  metadata = {
    service-name = var.service_name
    team         = var.team
    environment  = var.environment
  }

  metadata_startup_script = <<-EOF
    #!/bin/bash
    # Install Cloud Ops agent for rightsizing metrics
    curl -sSO https://dl.google.com/cloudagents/add-google-cloud-ops-agent-repo.sh
    sudo bash add-google-cloud-ops-agent-repo.sh --also-install
  EOF

  lifecycle {
    create_before_destroy = true
  }
}

resource "google_compute_instance_group_manager" "main" {
  project = var.project_id
  name    = "${var.service_name}-igm"
  zone    = var.zone

  base_instance_name = var.service_name
  target_size        = var.min_instances

  version {
    instance_template = google_compute_instance_template.main.id
  }

  auto_healing_policies {
    health_check      = google_compute_health_check.main.id
    initial_delay_sec = 300
  }

  update_policy {
    type                  = "PROACTIVE"
    minimal_action        = "REPLACE"
    max_unavailable_fixed = 1
  }
}

resource "google_compute_autoscaler" "main" {
  project = var.project_id
  name    = "${var.service_name}-autoscaler"
  zone    = var.zone
  target  = google_compute_instance_group_manager.main.id

  autoscaling_policy {
    min_replicas    = var.min_instances
    max_replicas    = var.max_instances
    cooldown_period = 60

    cpu_utilization {
      target = 0.6
    }
  }
}

resource "google_compute_health_check" "main" {
  project = var.project_id
  name    = "${var.service_name}-health-check"

  http_health_check {
    port         = 80
    request_path = "/health"
  }

  check_interval_sec  = 30
  timeout_sec         = 10
  healthy_threshold   = 2
  unhealthy_threshold = 3
}
