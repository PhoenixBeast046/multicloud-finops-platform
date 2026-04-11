variable "environment" { type = string }
variable "team"        { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }

variable "bucket_name" {
  type        = string
  description = "S3 bucket name (must be globally unique)"
}

variable "versioning_enabled" {
  type        = bool
  description = "Enable S3 versioning"
  default     = true
}

variable "lifecycle_days_to_ia" {
  type        = number
  description = "Days before transitioning objects to STANDARD_IA"
  default     = 30
}

variable "lifecycle_days_to_glacier" {
  type        = number
  description = "Days before transitioning objects to GLACIER"
  default     = 90
}

variable "expiration_days" {
  type        = number
  description = "Days before objects expire (0 = no expiration)"
  default     = 0
}
