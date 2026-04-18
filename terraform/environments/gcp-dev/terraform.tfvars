environment  = "dev"
team         = "platform"
service_name = "finops-platform"
cost_center  = "CC-001"

gcp_project_id = "your-gcp-project-id"
gcp_region     = "us-central1"

subnet_cidr   = "10.1.0.0/24"
pods_cidr     = "10.2.0.0/16"
services_cidr = "10.3.0.0/20"

instance_type = "e2-medium"
min_instances = 1
max_instances = 2
use_spot      = true  # Preemptible in dev
