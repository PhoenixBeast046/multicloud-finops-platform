"""
Tag Compliance Scanner — Lambda handler.

Scans all AWS resources for missing required tags.
Auto-tags resources where the name pattern reveals service/team.
Reports untaggable resources for manual review.
Saves compliance report to S3 for the dashboard.

Triggered daily via EventBridge schedule.
"""
import json
import logging
import os
import re
from datetime import datetime

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

REQUIRED_TAGS = {"Environment", "Team", "Service", "CostCenter"}


def handler(event, context):
    """Lambda entry point."""
    logger.info("Starting tag compliance scan")

    region = os.environ.get("AWS_REGION", "us-east-1")

    results = {
        "run_date": datetime.now().strftime("%Y-%m-%d"),
        "fully_compliant": [],
        "auto_tagged": [],
        "needs_manual_tagging": [],
        "compliance_pct": 0.0
    }

    non_compliant = scan_resources(region)

    auto_tagged_count = 0
    for resource in non_compliant:
        inferred = _infer_tags_from_name(resource.get("name", ""), resource.get("arn", ""))
        if inferred:
            _apply_tags(resource["arn"], inferred, region)
            resource["auto_applied_tags"] = inferred
            results["auto_tagged"].append(resource)
            auto_tagged_count += 1
        else:
            results["needs_manual_tagging"].append(resource)

    total = _count_total_resources(region)
    compliant = total - len(results["needs_manual_tagging"])
    results["compliance_pct"] = round(compliant / max(total, 1) * 100, 1)
    results["total_resources"] = total
    results["compliant_count"] = compliant
    results["non_compliant_count"] = len(results["needs_manual_tagging"])
    results["auto_tagged_count"] = auto_tagged_count

    _save_to_s3(results, "data/tag-compliance.json")

    logger.info(
        f"Tag compliance: {results['compliance_pct']}% "
        f"({compliant}/{total} resources). "
        f"{auto_tagged_count} auto-tagged, {len(results['needs_manual_tagging'])} need manual review."
    )

    return {"statusCode": 200, **results}


def scan_resources(region: str) -> list[dict]:
    """
    Scan EC2, RDS, S3, Lambda for missing required tags.
    Returns list of non-compliant resources.
    """
    non_compliant = []
    non_compliant.extend(_scan_ec2(region))
    non_compliant.extend(_scan_rds(region))
    non_compliant.extend(_scan_lambda(region))
    non_compliant.extend(_scan_s3())
    return non_compliant


def _scan_ec2(region: str) -> list[dict]:
    ec2 = boto3.client("ec2", region_name=region)
    paginator = ec2.get_paginator("describe_instances")

    non_compliant = []
    for page in paginator.paginate():
        for reservation in page["Reservations"]:
            for instance in reservation["Instances"]:
                if instance["State"]["Name"] == "terminated":
                    continue

                tags = {t["Key"]: t["Value"] for t in instance.get("Tags", [])}
                missing = REQUIRED_TAGS - set(tags.keys())

                if missing:
                    name = tags.get("Name", instance["InstanceId"])
                    non_compliant.append({
                        "resource_type": "ec2:instance",
                        "resource_id": instance["InstanceId"],
                        "name": name,
                        "arn": f"arn:aws:ec2:{region}:instance/{instance['InstanceId']}",
                        "missing_tags": list(missing),
                        "existing_tags": tags
                    })

    return non_compliant


def _scan_rds(region: str) -> list[dict]:
    rds = boto3.client("rds", region_name=region)
    non_compliant = []

    for instance in rds.describe_db_instances()["DBInstances"]:
        tags = {t["Key"]: t["Value"] for t in instance.get("TagList", [])}
        missing = REQUIRED_TAGS - set(tags.keys())

        if missing:
            non_compliant.append({
                "resource_type": "rds:db",
                "resource_id": instance["DBInstanceIdentifier"],
                "name": instance["DBInstanceIdentifier"],
                "arn": instance["DBInstanceArn"],
                "missing_tags": list(missing),
                "existing_tags": tags
            })

    return non_compliant


def _scan_lambda(region: str) -> list[dict]:
    lm = boto3.client("lambda", region_name=region)
    non_compliant = []

    paginator = lm.get_paginator("list_functions")
    for page in paginator.paginate():
        for fn in page["Functions"]:
            tags_response = lm.list_tags(Resource=fn["FunctionArn"])
            tags = tags_response.get("Tags", {})
            missing = REQUIRED_TAGS - set(tags.keys())

            if missing:
                non_compliant.append({
                    "resource_type": "lambda:function",
                    "resource_id": fn["FunctionName"],
                    "name": fn["FunctionName"],
                    "arn": fn["FunctionArn"],
                    "missing_tags": list(missing),
                    "existing_tags": tags
                })

    return non_compliant


def _scan_s3() -> list[dict]:
    s3 = boto3.client("s3")
    non_compliant = []

    for bucket in s3.list_buckets()["Buckets"]:
        name = bucket["Name"]
        try:
            tags_response = s3.get_bucket_tagging(Bucket=name)
            tags = {t["Key"]: t["Value"] for t in tags_response.get("TagSet", [])}
        except s3.exceptions.NoSuchTagSet:
            tags = {}
        except Exception:
            continue

        missing = REQUIRED_TAGS - set(tags.keys())
        if missing:
            non_compliant.append({
                "resource_type": "s3:bucket",
                "resource_id": name,
                "name": name,
                "arn": f"arn:aws:s3:::{name}",
                "missing_tags": list(missing),
                "existing_tags": tags
            })

    return non_compliant


def _infer_tags_from_name(name: str, arn: str) -> dict:
    """
    Attempt to infer missing tags from resource name patterns.
    Returns a dict of inferred tags (may be empty).
    """
    inferred = {}

    # Pattern: {env}-{team}-{service} (e.g. prod-platform-order-service)
    env_pattern = re.match(r"^(dev|staging|prod|test)-(.+)", name)
    if env_pattern:
        inferred["Environment"] = env_pattern.group(1)

    # Pattern: common team names in resource name
    for team in ["platform", "backend", "data", "frontend", "ml", "infra", "security"]:
        if team in name.lower():
            inferred["Team"] = team
            break

    return inferred


def _apply_tags(arn: str, tags: dict, region: str) -> None:
    """Apply tags to a resource by ARN using the Resource Groups Tagging API."""
    try:
        tagging = boto3.client("resourcegroupstaggingapi", region_name=region)
        tagging.tag_resources(
            ResourceARNList=[arn],
            Tags=tags
        )
        logger.info(f"Auto-tagged {arn}: {tags}")
    except Exception as e:
        logger.warning(f"Failed to auto-tag {arn}: {e}")


def _count_total_resources(region: str) -> int:
    """Approximate total resource count for compliance percentage calculation."""
    try:
        tagging = boto3.client("resourcegroupstaggingapi", region_name=region)
        paginator = tagging.get_paginator("get_resources")
        count = 0
        for page in paginator.paginate():
            count += len(page["ResourceTagMappingList"])
        return count
    except Exception:
        return 1  # Avoid division by zero


def _save_to_s3(data: dict, key: str) -> None:
    bucket = os.environ.get("DASHBOARD_BUCKET")
    if not bucket:
        return

    s3 = boto3.client("s3")
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(data, indent=2),
        ContentType="application/json",
        CacheControl="max-age=3600"
    )
