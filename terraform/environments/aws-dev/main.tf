terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }

  backend "s3" {
    bucket         = "finops-platform-tf-state"
    key            = "aws-dev/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "finops-platform-tf-locks"
    encrypt        = true
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = var.environment
      Team        = var.team
      Service     = var.service_name
      CostCenter  = var.cost_center
      ManagedBy   = "terraform"
    }
  }
}

variable "environment"  { type = string }
variable "team"         { type = string }
variable "service_name" { type = string }
variable "cost_center"  { type = string }
variable "aws_region"   { type = string; default = "us-east-1" }
variable "vpc_cidr"             { type = string }
variable "public_subnet_cidrs"  { type = list(string) }
variable "private_subnet_cidrs" { type = list(string) }
variable "availability_zones"   { type = list(string) }
variable "instance_type"        { type = string }
variable "min_instances"        { type = number }
variable "max_instances"        { type = number }
variable "use_spot"             { type = bool }
variable "dashboard_bucket_name" { type = string }

module "networking" {
  source = "../../modules/aws/networking"

  environment  = var.environment
  team         = var.team
  service_name = var.service_name
  cost_center  = var.cost_center

  vpc_cidr             = var.vpc_cidr
  public_subnet_cidrs  = var.public_subnet_cidrs
  private_subnet_cidrs = var.private_subnet_cidrs
  availability_zones   = var.availability_zones
  enable_nat_gateway   = true
}

module "compute" {
  source = "../../modules/aws/compute"

  environment  = var.environment
  team         = var.team
  service_name = var.service_name
  cost_center  = var.cost_center

  instance_type = var.instance_type
  min_instances = var.min_instances
  max_instances = var.max_instances
  use_spot      = var.use_spot

  subnet_ids = module.networking.private_subnet_ids
  vpc_id     = module.networking.vpc_id
}

module "dashboard_bucket" {
  source = "../../modules/aws/storage"

  environment  = var.environment
  team         = var.team
  service_name = var.service_name
  cost_center  = var.cost_center

  bucket_name        = var.dashboard_bucket_name
  versioning_enabled = false
  expiration_days    = 90
}

output "vpc_id"              { value = module.networking.vpc_id }
output "asg_name"            { value = module.compute.asg_name }
output "dashboard_bucket"    { value = module.dashboard_bucket.bucket_id }
