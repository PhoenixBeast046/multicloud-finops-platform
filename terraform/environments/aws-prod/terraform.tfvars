environment  = "prod"
team         = "platform"
service_name = "finops-platform"
cost_center  = "CC-001"

aws_region = "us-east-1"

vpc_cidr             = "10.4.0.0/16"
public_subnet_cidrs  = ["10.4.1.0/24", "10.4.2.0/24"]
private_subnet_cidrs = ["10.4.10.0/24", "10.4.11.0/24"]
availability_zones   = ["us-east-1a", "us-east-1b"]

instance_type = "m5.large"
min_instances = 2
max_instances = 10
use_spot      = true

dashboard_bucket_name = "finops-platform-dashboard-prod-CHANGEME"
