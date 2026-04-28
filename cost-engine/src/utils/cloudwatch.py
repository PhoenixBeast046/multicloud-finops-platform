"""
CloudWatch metrics helper for rightsizing analysis.
"""
import boto3
from datetime import datetime, timedelta
from typing import Optional


def get_client(region: str = "us-east-1"):
    return boto3.client("cloudwatch", region_name=region)


def get_ec2_cpu_avg(
    instance_id: str,
    days: int = 14,
    region: str = "us-east-1"
) -> Optional[float]:
    """
    Returns the average CPU utilization % for an EC2 instance over the past `days` days.
    Returns None if no data is available.
    """
    cw = get_client(region)

    response = cw.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=datetime.now() - timedelta(days=days),
        EndTime=datetime.now(),
        Period=86400,   # Daily granularity
        Statistics=["Average"]
    )

    datapoints = response.get("Datapoints", [])
    if not datapoints:
        return None

    return sum(d["Average"] for d in datapoints) / len(datapoints)


def get_ec2_memory_avg(
    instance_id: str,
    days: int = 14,
    region: str = "us-east-1",
    namespace: str = "CWAgent"
) -> Optional[float]:
    """
    Returns average memory utilization % for an EC2 instance.
    Requires CloudWatch agent with mem_used_percent metric.
    """
    cw = get_client(region)

    response = cw.get_metric_statistics(
        Namespace=namespace,
        MetricName="mem_used_percent",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=datetime.now() - timedelta(days=days),
        EndTime=datetime.now(),
        Period=86400,
        Statistics=["Average"]
    )

    datapoints = response.get("Datapoints", [])
    if not datapoints:
        return None

    return sum(d["Average"] for d in datapoints) / len(datapoints)


def get_rds_cpu_avg(
    db_identifier: str,
    days: int = 14,
    region: str = "us-east-1"
) -> Optional[float]:
    """
    Returns average CPU utilization for an RDS instance.
    """
    cw = get_client(region)

    response = cw.get_metric_statistics(
        Namespace="AWS/RDS",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_identifier}],
        StartTime=datetime.now() - timedelta(days=days),
        EndTime=datetime.now(),
        Period=86400,
        Statistics=["Average"]
    )

    datapoints = response.get("Datapoints", [])
    if not datapoints:
        return None

    return sum(d["Average"] for d in datapoints) / len(datapoints)
