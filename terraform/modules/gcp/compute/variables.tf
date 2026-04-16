# Same variable names as the AWS compute module — shared interface contract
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

variable "zone" {
  type        = string
  description = "GCP zone"
  default     = "us-central1-a"
}

variable "instance_type" {
  type        = string
  description = "GCE machine type (mirrors AWS instance_type variable name)"
  default     = "e2-medium"
}

variable "min_instances" {
  type        = number
  description = "Minimum number of instances"
  default     = 1
}

variable "max_instances" {
  type        = number
  description = "Maximum number of instances"
  default     = 3
}

variable "use_spot" {
  type        = bool
  description = "Use GCP Preemptible VMs (equivalent to AWS Spot)"
  default     = false
}

variable "network" {
  type        = string
  description = "VPC network name"
}

variable "subnetwork" {
  type        = string
  description = "Subnetwork name"
}

variable "disk_size_gb" {
  type        = number
  description = "Boot disk size in GB"
  default     = 50
}
