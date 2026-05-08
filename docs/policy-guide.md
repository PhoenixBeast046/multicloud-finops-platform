# Policy Guide — OPA + Conftest

This guide explains how to add, test, and maintain OPA policies for the FinOps platform.

## How It Works

1. On every Terraform PR, CI runs `terraform plan -json > tfplan.json`
2. `conftest test tfplan.json` evaluates the plan against all `.rego` files in `policies/`
3. Any `deny` rules that match fail the pipeline and post a PR comment
4. `warn` rules post a comment but do not block the merge

## Policy File Structure

```
policies/
├── aws/
│   ├── required_tags.rego         # All AWS resources must carry 4 required tags
│   ├── s3_security.rego           # S3 encryption + public access block
│   ├── instance_size_limits.rego  # Block oversized EC2 without approval tag
│   └── rds_production.rego        # RDS: deletion protection + multi-AZ in prod
├── gcp/
│   ├── required_labels.rego       # GCP equivalent of required_tags
│   └── vm_size_limits.rego        # Block oversized GCE without approval label
└── shared/
    └── cost_threshold.rego        # Block resources estimated > $500/month
```

## Adding a New Policy

### 1. Create the `.rego` file

```rego
# policies/aws/my_new_policy.rego
package aws.my_new_policy

import future.keywords.in

# Deny rule — causes pipeline failure
deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_some_resource"
  resource.change.after != null

  # Your condition here
  resource.change.after.some_field != "expected_value"

  msg := sprintf(
    "POLICY VIOLATION [my-policy]: Resource '%s' violates policy. Reason: ...",
    [resource.address]
  )
}

# Warn rule — posts comment but does not block
warn[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_some_resource"
  resource.change.after != null

  resource.change.after.some_field == "risky_value"

  msg := sprintf("WARNING [my-policy]: '%s' uses a risky configuration.", [resource.address])
}
```

### 2. Test the policy locally

```bash
# Install conftest
brew install conftest   # macOS
# or download from https://github.com/open-policy-agent/conftest/releases

# Generate a test plan
cd terraform/environments/aws-dev
terraform init && terraform plan -out=tfplan.binary
terraform show -json tfplan.binary > /tmp/tfplan.json

# Run your new policy
conftest test /tmp/tfplan.json --policy ../../policies/aws/my_new_policy.rego --no-color
```

### 3. Write a unit test for the policy

OPA has a built-in test framework:

```rego
# policies/aws/my_new_policy_test.rego
package aws.my_new_policy

# Test that policy fires when condition is violated
test_deny_when_field_wrong {
  deny[_] with input as {
    "resource_changes": [{
      "address": "aws_some_resource.example",
      "type": "aws_some_resource",
      "change": {
        "after": { "some_field": "wrong_value" }
      }
    }]
  }
}

# Test that policy passes when condition is satisfied
test_allow_when_field_correct {
  not deny[_] with input as {
    "resource_changes": [{
      "address": "aws_some_resource.example",
      "type": "aws_some_resource",
      "change": {
        "after": { "some_field": "expected_value" }
      }
    }]
  }
}
```

Run OPA tests:
```bash
opa test policies/aws/my_new_policy.rego policies/aws/my_new_policy_test.rego -v
```

### 4. Update CI workflow

The `terraform-pr.yml` workflow automatically picks up all `.rego` files in `policies/aws/` and `policies/gcp/`. No changes needed unless you add a new policy directory.

## Approval Tag Pattern

For policies that can be overridden by an approval tag, use this pattern:

```rego
deny[msg] {
  # ... conditions ...
  not resource.change.after.tags["approved-POLICY-NAME"]

  msg := "... Add tag 'approved-POLICY-NAME=true' after team review."
}
```

Approval tags used in this repo:
- `approved-large-instance=true` — oversized EC2/GCE instances
- `approved-high-cost=true` — resources estimated > $500/month

## Debugging Tips

- Use `conftest test --trace` to see evaluation steps
- Use `conftest parse` to validate `.rego` syntax
- The `input.resource_changes[_]` array contains all planned changes
- `resource.change.after` is the state after apply (null if resource is being destroyed)
- `resource.change.before` is the current state (null for new resources)
