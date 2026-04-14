variable "environment"  { type = string }
variable "team"         { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }

variable "cluster_name" {
  type        = string
  description = "EKS cluster name"
}

variable "kubernetes_version" {
  type        = string
  description = "Kubernetes version"
  default     = "1.29"
}

variable "subnet_ids" {
  type        = list(string)
  description = "Private subnet IDs for EKS nodes"
}

variable "vpc_id" {
  type        = string
  description = "VPC ID"
}

variable "node_instance_types" {
  type        = list(string)
  description = "EC2 instance types for the managed node group"
  default     = ["m5.large"]
}

variable "node_min_size" {
  type    = number
  default = 1
}

variable "node_max_size" {
  type    = number
  default = 5
}

variable "node_desired_size" {
  type    = number
  default = 2
}
