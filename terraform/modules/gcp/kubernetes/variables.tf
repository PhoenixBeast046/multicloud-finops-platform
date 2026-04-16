variable "environment"  { type = string }
variable "team"         { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }

variable "project_id"   { type = string }
variable "region"       { type = string; default = "us-central1" }

variable "cluster_name" {
  type        = string
  description = "GKE cluster name"
}

variable "kubernetes_version" {
  type        = string
  description = "GKE release channel"
  default     = "STABLE"
}

variable "network_name"    { type = string }
variable "subnetwork_name" { type = string }
variable "pods_range_name"     { type = string; default = "pods" }
variable "services_range_name" { type = string; default = "services" }

variable "node_machine_type" {
  type    = string
  default = "e2-standard-2"
}

variable "node_min_count" { type = number; default = 1 }
variable "node_max_count" { type = number; default = 5 }
