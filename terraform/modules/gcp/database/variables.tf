variable "environment"  { type = string }
variable "team"         { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }

variable "project_id"   { type = string }
variable "region"       { type = string; default = "us-central1" }

variable "instance_name" {
  type        = string
  description = "Cloud SQL instance name"
}

variable "database_version" {
  type        = string
  description = "Database engine version"
  default     = "POSTGRES_15"
}

variable "tier" {
  type        = string
  description = "Cloud SQL machine tier"
  default     = "db-g1-small"
}

variable "network_id" {
  type        = string
  description = "VPC network self link for private IP"
}

variable "db_name" {
  type        = string
  description = "Initial database name"
}
