variable "environment"  { type = string }
variable "team"         { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }

variable "project_id" {
  type        = string
  description = "GCP project ID"
}

variable "bucket_name" {
  type        = string
  description = "GCS bucket name (must be globally unique)"
}

variable "location" {
  type        = string
  description = "GCS bucket location"
  default     = "US"
}

variable "storage_class" {
  type        = string
  description = "Default storage class"
  default     = "STANDARD"
}

variable "versioning_enabled" {
  type        = bool
  description = "Enable object versioning"
  default     = true
}
