"""
Rightsizing Engine — Lambda handler.

Queries CloudWatch 14-day CPU metrics for all running EC2 instances.
Flags instances with < 10% average CPU as potentially oversized.
Generates downsize recommendations with estimated monthly savings.
Saves results to S3 for the dashboard.
"""
import json
import logging
import os
from datetime import datetime

import boto3

from utils.cloudwatch import get_ec2_cpu_avg, get_rds_cpu_avg

logger = logging.getLogger()
logger.setLevel(logging.INFO)

CPU_THRESHOLD_PCT = 10.0  # Flag instances with avg CPU below this
ANALYSIS_DAYS     = 14

# Downsize recommendations: current_type -> recommended_if_underused
RIGHTSIZING_MAP = {
    "t3.large":   "t3.medium",
    "t3.xlarge":  "t3.large",
    "t3a.large":  "t3a.medium",
    "m5.large":   "t3.large",
    "m5.xlarge":  "m5.large",
    "m5.2xlarge": "m5.xlarge",
    "m5.4xlarge": "m5.2xlarge",
    "m6i.large":  "t3.large",
    "m6i.xlarge": "m6i.large",
    "r5.large":   "m5.large",
    "r5.xlarge":  "m5.xlarge",
    "c5.large":   "t3.large",
    "c5.xlarge":  "m5.large",
    "c5.2xlarge": "c5.xlarge",
}

# Approximate monthly On-Demand prices (us-east-1, Linux)
MONTHLY_PRICES = {
    "t3.medium":  33,  "t3.large":  66,   "t3.xlarge":  133,
    "t3a.medium": 28,  "t3a.large": 56,
    "m5.large":   71,  "m5.xlarge": 142,  "m5.2xlarge": 284,  "m5.4xlarge": 568,
    "m6i.large":  76,  "m6i.xlarge": 153,
    "r5.large":   101, "r5.xlarge": 202,
    "c5.large":   68,  "c5.xlarge": 136,  "c5.2xlarge": 272,
}


def handler(event, context):
    """Lambda entry point."""
    logger.info("Starting rightsizing analysis")

    try:
        region = os.environ.get("AWS_REGION", "us-east-1")
        recommendations = analyze_ec2_rightsizing(region)
        rds_recommendations = analyze_rds_rightsizing(region)

        all_recommendations = recommendations + rds_recommendations

        _save_to_s3(all_recommendations, "data/rightsizing.json")

        total_savings = sum(r.get("estimated_savings_monthly", 0) for r in all_recommendations)
        logger.info(f"Found {len(all_recommendations)} rightsizing opportunities, ${total_savings:.0f}/month potential savings")

        return {
            "statusCode": 200,
            "recommendations": len(all_recommendations),
            "potential_monthly_savings": round(total_savings, 2)
        }

    except Exception as e:
        logger.error(f"Rightsizing analysis failed: {e}", exc_info=True)
        raise


def analyze_ec2_rightsizing(region: str = "us-east-1") -> list[dict]:
    """
    Analyze all running EC2 instances for rightsizing opportunities.
    """
    ec2 = boto3.client("ec2", region_name=region)

    paginator = ec2.get_paginator("describe_instances")
    pages = paginator.paginate(
        Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
    )

    recommendations = []

    for page in pages:
        for reservation in page["Reservations"]:
            for instance in reservation["Instances"]:
                instance_id   = instance["InstanceId"]
                instance_type = instance["InstanceType"]
                tags          = {t["Key"]: t["Value"] for t in instance.get("Tags", [])}

                if instance_type not in RIGHTSIZING_MAP:
                    continue  # No recommendation available for this type

                avg_cpu = get_ec2_cpu_avg(instance_id, days=ANALYSIS_DAYS, region=region)

                if avg_cpu is None:
                    logger.debug(f"No CPU data for {instance_id}, skipping")
                    continue

                if avg_cpu < CPU_THRESHOLD_PCT:
                    recommended_type = RIGHTSIZING_MAP[instance_type]
                    savings = _estimate_savings(instance_type, recommended_type)

                    recommendations.append({
                        "resource_type":           "ec2",
                        "instance_id":             instance_id,
                        "service":                 tags.get("Service", "unknown"),
                        "team":                    tags.get("Team", "unknown"),
                        "environment":             tags.get("Environment", "unknown"),
                        "current_type":            instance_type,
                        "recommended_type":        recommended_type,
                        "avg_cpu_pct":             round(avg_cpu, 1),
                        "analysis_days":           ANALYSIS_DAYS,
                        "estimated_savings_monthly": savings,
                        "current_monthly_cost":    MONTHLY_PRICES.get(instance_type, 0),
                        "recommended_monthly_cost": MONTHLY_PRICES.get(recommended_type, 0)
                    })

    return sorted(recommendations, key=lambda x: x["estimated_savings_monthly"], reverse=True)


def analyze_rds_rightsizing(region: str = "us-east-1") -> list[dict]:
    """
    Analyze all running RDS instances for rightsizing opportunities.
    """
    rds = boto3.client("rds", region_name=region)
    instances = rds.describe_db_instances()

    recommendations = []

    for instance in instances["DBInstances"]:
        if instance["DBInstanceStatus"] != "available":
            continue

        db_id    = instance["DBInstanceIdentifier"]
        db_class = instance["DBInstanceClass"]

        avg_cpu = get_rds_cpu_avg(db_id, days=ANALYSIS_DAYS, region=region)

        if avg_cpu is None or avg_cpu >= CPU_THRESHOLD_PCT:
            continue

        # RDS recommendation: downgrade one tier
        recommended = _get_rds_recommendation(db_class)
        if not recommended:
            continue

        tags = {t["Key"]: t["Value"] for t in instance.get("TagList", [])}

        recommendations.append({
            "resource_type":           "rds",
            "instance_id":             db_id,
            "service":                 tags.get("Service", "unknown"),
            "team":                    tags.get("Team", "unknown"),
            "environment":             tags.get("Environment", "unknown"),
            "current_type":            db_class,
            "recommended_type":        recommended,
            "avg_cpu_pct":             round(avg_cpu, 1),
            "analysis_days":           ANALYSIS_DAYS,
            "estimated_savings_monthly": 0  # RDS prices vary widely; use AWS Cost Explorer
        })

    return recommendations


def _estimate_savings(current: str, recommended: str) -> float:
    current_price     = MONTHLY_PRICES.get(current, 0)
    recommended_price = MONTHLY_PRICES.get(recommended, 0)
    return max(0, round(current_price - recommended_price, 2))


def _get_rds_recommendation(db_class: str) -> str | None:
    """Simple RDS class downgrade map."""
    rds_map = {
        "db.t3.medium":  None,  # Already smallest
        "db.t3.large":   "db.t3.medium",
        "db.m5.large":   "db.t3.large",
        "db.m5.xlarge":  "db.m5.large",
        "db.m5.2xlarge": "db.m5.xlarge",
        "db.r5.large":   "db.m5.large",
        "db.r5.xlarge":  "db.m5.xlarge",
    }
    return rds_map.get(db_class)


def _save_to_s3(data: list[dict], key: str) -> None:
    bucket = os.environ.get("DASHBOARD_BUCKET")
    if not bucket:
        logger.warning("DASHBOARD_BUCKET not set, skipping S3 save")
        return

    s3 = boto3.client("s3")
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(data, indent=2),
        ContentType="application/json",
        CacheControl="max-age=3600"
    )
    logger.info(f"Saved {len(data)} rightsizing records to s3://{bucket}/{key}")
