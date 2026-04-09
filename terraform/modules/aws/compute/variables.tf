variable "environment" {
  type        = string
  description = "Deployment environment (dev, staging, prod)"
}

variable "team" {
  type        = string
  description = "Owning team (platform, backend, data, etc.)"
}

variable "service_name" {
  type        = string
  description = "Service identifier used in tags and resource names"
}

variable "cost_center" {
  type        = string
  description = "Cost center code for billing attribution (e.g. CC-001)"
}

variable "instance_type" {
  type        = string
  description = "Primary EC2 instance type"
  default     = "t3.medium"
}

variable "spot_instance_types" {
  type        = list(string)
  description = "Additional instance types for Spot diversification"
  default     = ["t3.medium", "t3.large", "t3a.medium"]
}

variable "min_instances" {
  type        = number
  description = "Minimum number of instances in the ASG"
  default     = 1
}

variable "max_instances" {
  type        = number
  description = "Maximum number of instances in the ASG"
  default     = 3
}

variable "use_spot" {
  type        = bool
  description = "Enable mixed On-Demand/Spot strategy (70% Spot, 30% On-Demand)"
  default     = false
}

variable "subnet_ids" {
  type        = list(string)
  description = "List of subnet IDs for the ASG"
}

variable "vpc_id" {
  type        = string
  description = "VPC ID for security group attachment"
}

variable "ami_id" {
  type        = string
  description = "AMI ID for launch template (defaults to latest Amazon Linux 2)"
  default     = ""
}
