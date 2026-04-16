locals {
  required_labels = {
    environment  = var.environment
    team         = var.team
    service-name = var.service_name
    cost-center  = replace(var.cost_center, "_", "-")
    managed-by   = "terraform"
  }
}

resource "google_storage_bucket" "main" {
  project       = var.project_id
  name          = var.bucket_name
  location      = var.location
  storage_class = var.storage_class
  labels        = local.required_labels

  uniform_bucket_level_access = true

  versioning {
    enabled = var.versioning_enabled
  }

  encryption {
    default_kms_key_name = null  # Uses Google-managed key by default
  }

  lifecycle_rule {
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
    condition {
      age = 30
    }
  }

  lifecycle_rule {
    action {
      type          = "SetStorageClass"
      storage_class = "COLDLINE"
    }
    condition {
      age = 90
    }
  }

  # Block public access — equivalent to AWS S3 public access block
  public_access_prevention = "enforced"
}
