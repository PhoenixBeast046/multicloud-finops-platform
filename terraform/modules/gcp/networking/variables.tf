variable "environment"  { type = string }
variable "team"         { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }

variable "project_id" {
  type        = string
  description = "GCP project ID"
}

variable "region" {
  type        = string
  description = "GCP region"
  default     = "us-central1"
}

variable "subnet_cidr" {
  type        = string
  description = "CIDR for the primary subnet"
  default     = "10.1.0.0/24"
}

variable "pods_cidr" {
  type        = string
  description = "Secondary CIDR for GKE pods"
  default     = "10.2.0.0/16"
}

variable "services_cidr" {
  type        = string
  description = "Secondary CIDR for GKE services"
  default     = "10.3.0.0/20"
}
