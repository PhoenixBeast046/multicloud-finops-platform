# Cost Engine Guide

How the detection algorithms work, how to tune them, and how to add new functions.

## Anomaly Detector

### Algorithm

The detector uses a **rolling 2-sigma threshold** per service:

```
1. Fetch 30 days of daily AWS Cost Explorer spend, grouped by Service tag
2. Split into:
   - Baseline: days 1–23 (older history)
   - Recent:   days 24–30 (last 7 days)
3. Compute baseline mean (μ) and standard deviation (σ)
4. Threshold = μ + (2 × σ)
5. Flag if: mean(recent) > threshold AND mean(recent) > $10/day
```

### Why 2 Standard Deviations?

- **1σ** catches ~68% of normal variation — too many false positives
- **2σ** catches ~95% of normal variation — good balance
- **3σ** is too conservative — misses real spikes until they're massive

The `$10/day` noise floor prevents alerting on micro-services where a $0.50 → $1.00 change is statistically significant but not worth waking anyone up.

### Tuning

Adjust in `cost-engine/src/anomaly_detector.py`:

```python
BASELINE_DAYS   = 30   # Total window size
RECENT_DAYS     = 7    # How many days to compare against baseline
STD_DEV_FACTOR  = 2.0  # Sigma multiplier (lower = more sensitive)
MIN_DAILY_COST  = 10.0 # Ignore services below this $/day
```

For services with high natural variance (e.g., ML training jobs), consider raising `STD_DEV_FACTOR` to 3.0 to reduce noise.

## Rightsizing Engine

### Algorithm

```
1. List all running EC2 instances
2. For each instance:
   a. Fetch 14-day CloudWatch CPU average (daily granularity)
   b. If avg CPU < 10% AND instance type is in RIGHTSIZING_MAP:
      → Generate recommendation: current → smaller type
      → Calculate monthly savings based on On-Demand price difference
3. Sort by savings descending
```

### CPU Threshold

The 10% threshold is conservative. AWS Compute Optimizer uses a similar baseline. In practice:

- **< 5% CPU**: Definitely oversized — strong recommendation
- **5–10% CPU**: Likely oversized — recommend with caution
- **> 10% CPU**: Within normal range — no recommendation

### Adding New Instance Type Mappings

Edit `RIGHTSIZING_MAP` in `cost-engine/src/rightsizing_engine.py`:

```python
RIGHTSIZING_MAP = {
    "m7i.large":   "t3.large",   # Add new types here
    "m7i.xlarge":  "m7i.large",
    # ...
}
```

Also add a price entry to `MONTHLY_PRICES` (us-east-1 On-Demand, Linux, monthly):

```python
MONTHLY_PRICES = {
    "m7i.large":  76,    # $/month approximate
    "m7i.xlarge": 153,
    # ...
}
```

> **Note:** Prices change over time. Use the [AWS Pricing Calculator](https://calculator.aws/) for current figures.

## Spot Manager

### Interruption Handling Timeline

```
T-2min  AWS sends EventBridge "EC2 Spot Instance Interruption Warning"
T-0     Lambda invoked (<1s latency typical)
T+1s    EC2 describe-instances → resolve K8s node name
T+2s    kubectl cordon <node> (marks node unschedulable)
T+5s    kubectl drain --timeout=90s begins pod eviction
T+95s   Drain timeout — any remaining pods are force-deleted
T+120s  AWS terminates the instance
```

The 30-second buffer (120s - 90s timeout) is sufficient for most cases. If drain takes > 90s, remaining pods are forcibly evicted — ensure your pods have `PodDisruptionBudgets` configured for graceful handling.

### Requirements

The Lambda execution role needs:
- `ec2:DescribeInstances`
- `ec2:CreateTags`
- `eks:DescribeCluster`
- Node must have tag `kubernetes.io/hostname` set by user data script

## Tag Compliance Scanner

### What Gets Auto-Tagged

The scanner uses name pattern inference to auto-tag resources:

| Pattern | Inferred Tag |
|---------|-------------|
| Name starts with `prod-`, `dev-`, `staging-` | `Environment` = matched prefix |
| Name contains `platform`, `backend`, `data`, `ml`, etc. | `Team` = matched team name |

**Manual tagging still required** for:
- Resources with generic names (no team/env pattern)
- `CostCenter` tag (requires human business decision)
- `Service` tag (requires knowing which service the resource belongs to)

### Extending Auto-Tag Logic

Add patterns in `cost-engine/src/tag_compliance.py`:

```python
def _infer_tags_from_name(name: str, arn: str) -> dict:
    inferred = {}

    # Add your patterns here
    if name.startswith("ml-"):
        inferred["Team"] = "ml"
    if "order" in name.lower():
        inferred["Service"] = "order-service"

    return inferred
```

## Adding a New Lambda Function

1. Create `cost-engine/src/my_function.py` with a `handler(event, context)` entrypoint
2. Add to `FUNCTION_MAP` in `cost-engine/docker-entrypoint.py`
3. Add unit tests in `cost-engine/tests/test_my_function.py`
4. Add a new Lambda resource in the Terraform infrastructure
5. Add an EventBridge rule to trigger it on a schedule

## Local Development

```bash
# Install dependencies
cd cost-engine
pip install -r requirements.txt

# Run all tests
pytest tests/ -v --tb=short

# Run a specific function locally (mocked AWS calls via moto)
python -c "
import os
os.environ['DASHBOARD_BUCKET'] = 'test-bucket'
from anomaly_detector import detect_anomalies
# Mock get_daily_costs to return fixture data
"

# Build and run the Docker image locally
docker build -t finops-cost-engine .
docker run \
  -e FUNCTION_NAME=anomaly_detector \
  -e AWS_DEFAULT_REGION=us-east-1 \
  -e AWS_ACCESS_KEY_ID=test \
  -e AWS_SECRET_ACCESS_KEY=test \
  finops-cost-engine
```
