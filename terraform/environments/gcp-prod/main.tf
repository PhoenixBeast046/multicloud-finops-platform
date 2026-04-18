terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }

  backend "gcs" {
    bucket = "finops-platform-tf-state"
    prefix = "gcp-prod"
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

variable "environment"    { type = string }
variable "team"           { type = string }
variable "service_name"   { type = string }
variable "cost_center"    { type = string }
variable "gcp_project_id" { type = string }
variable "gcp_region"     { type = string; default = "us-central1" }
variable "subnet_cidr"    { type = string }
variable "pods_cidr"      { type = string }
variable "services_cidr"  { type = string }
variable "instance_type"  { type = string }
variable "min_instances"  { type = number }
variable "max_instances"  { type = number }
variable "use_spot"       { type = bool }

module "networking" {
  source = "../../modules/gcp/networking"

  environment   = var.environment
  team          = var.team
  service_name  = var.service_name
  cost_center   = var.cost_center
  project_id    = var.gcp_project_id
  region        = var.gcp_region
  subnet_cidr   = var.subnet_cidr
  pods_cidr     = var.pods_cidr
  services_cidr = var.services_cidr
}

module "compute" {
  source = "../../modules/gcp/compute"

  environment   = var.environment
  team          = var.team
  service_name  = var.service_name
  cost_center   = var.cost_center
  project_id    = var.gcp_project_id
  region        = var.gcp_region
  zone          = "${var.gcp_region}-a"
  instance_type = var.instance_type
  min_instances = var.min_instances
  max_instances = var.max_instances
  use_spot      = var.use_spot
  network       = module.networking.network_name
  subnetwork    = module.networking.subnetwork_name
}

output "network_name" { value = module.networking.network_name }
output "igm_name"     { value = module.compute.instance_group_manager_name }
