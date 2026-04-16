locals {
  required_labels = {
    environment  = var.environment
    team         = var.team
    service-name = var.service_name
    cost-center  = replace(var.cost_center, "_", "-")
    managed-by   = "terraform"
  }
}

resource "google_compute_network" "main" {
  project                 = var.project_id
  name                    = "${var.service_name}-vpc"
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
}

resource "google_compute_subnetwork" "main" {
  project       = var.project_id
  name          = "${var.service_name}-subnet"
  ip_cidr_range = var.subnet_cidr
  region        = var.region
  network       = google_compute_network.main.id

  private_ip_google_access = true

  log_config {
    aggregation_interval = "INTERVAL_5_MIN"
    flow_sampling        = 0.5
    metadata             = "INCLUDE_ALL_METADATA"
  }

  # Secondary ranges for GKE
  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = var.pods_cidr
  }

  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = var.services_cidr
  }
}

# Cloud Router + NAT for private instance egress
resource "google_compute_router" "main" {
  project = var.project_id
  name    = "${var.service_name}-router"
  region  = var.region
  network = google_compute_network.main.id
}

resource "google_compute_router_nat" "main" {
  project                            = var.project_id
  name                               = "${var.service_name}-nat"
  router                             = google_compute_router.main.name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"

  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

# Firewall: deny all ingress by default
resource "google_compute_firewall" "deny_all_ingress" {
  project  = var.project_id
  name     = "${var.service_name}-deny-all-ingress"
  network  = google_compute_network.main.id
  priority = 65534
  direction = "INGRESS"

  deny {
    protocol = "all"
  }

  source_ranges = ["0.0.0.0/0"]
}

# Firewall: allow internal traffic
resource "google_compute_firewall" "allow_internal" {
  project   = var.project_id
  name      = "${var.service_name}-allow-internal"
  network   = google_compute_network.main.id
  priority  = 1000
  direction = "INGRESS"

  allow {
    protocol = "tcp"
  }

  allow {
    protocol = "udp"
  }

  allow {
    protocol = "icmp"
  }

  source_ranges = [var.subnet_cidr, var.pods_cidr]
}

# Firewall: allow SSH via IAP
resource "google_compute_firewall" "allow_iap_ssh" {
  project   = var.project_id
  name      = "${var.service_name}-allow-iap-ssh"
  network   = google_compute_network.main.id
  direction = "INGRESS"

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  # IAP's IP range
  source_ranges = ["35.235.240.0/20"]
}
