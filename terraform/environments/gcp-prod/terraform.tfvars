environment  = "prod"
team         = "platform"
service_name = "finops-platform"
cost_center  = "CC-001"

gcp_project_id = "your-gcp-project-id"
gcp_region     = "us-central1"

subnet_cidr   = "10.5.0.0/24"
pods_cidr     = "10.6.0.0/16"
services_cidr = "10.7.0.0/20"

instance_type = "n2-standard-2"
min_instances = 2
max_instances = 10
use_spot      = false  # No preemptible in prod
