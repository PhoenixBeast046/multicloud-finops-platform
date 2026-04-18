environment  = "dev"
team         = "platform"
service_name = "finops-platform"
cost_center  = "CC-001"

# AWS-specific
aws_region = "us-east-1"

# Networking
vpc_cidr             = "10.0.0.0/16"
public_subnet_cidrs  = ["10.0.1.0/24", "10.0.2.0/24"]
private_subnet_cidrs = ["10.0.10.0/24", "10.0.11.0/24"]
availability_zones   = ["us-east-1a", "us-east-1b"]

# Compute
instance_type = "t3.medium"
min_instances = 1
max_instances = 2
use_spot      = true  # Use Spot in dev to save cost

# Dashboard bucket (must be globally unique)
dashboard_bucket_name = "finops-platform-dashboard-dev-CHANGEME"
