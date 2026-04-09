variable "environment" {
  type        = string
  description = "Deployment environment"
}

variable "team" {
  type        = string
  description = "Owning team"
}

variable "service_name" {
  type        = string
  description = "Service identifier"
}

variable "cost_center" {
  type        = string
  description = "Cost center code"
}

variable "vpc_cidr" {
  type        = string
  description = "CIDR block for the VPC"
  default     = "10.0.0.0/16"
}

variable "public_subnet_cidrs" {
  type        = list(string)
  description = "CIDRs for public subnets (one per AZ)"
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "private_subnet_cidrs" {
  type        = list(string)
  description = "CIDRs for private subnets (one per AZ)"
  default     = ["10.0.10.0/24", "10.0.11.0/24"]
}

variable "availability_zones" {
  type        = list(string)
  description = "Availability zones to deploy into"
  default     = ["us-east-1a", "us-east-1b"]
}

variable "enable_nat_gateway" {
  type        = bool
  description = "Create a NAT Gateway for private subnet egress"
  default     = true
}
