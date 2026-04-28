"""
AWS Cost Explorer API wrapper.
Provides helpers for pulling daily/monthly cost data grouped by tags.
"""
import boto3
from datetime import datetime, timedelta
from typing import Optional


def get_client():
    """Return a Cost Explorer client. CE is global — always us-east-1."""
    return boto3.client("ce", region_name="us-east-1")


def get_daily_costs(
    days: int = 30,
    group_by_tag: str = "Service",
    end_date: Optional[str] = None
) -> list[dict]:
    """
    Returns daily cost entries for the past `days` days, grouped by a tag key.

    Returns a list of:
        {
            "date": "2024-01-15",
            "group": "order-service",
            "cost": 12.34
        }
    """
    ce = get_client()

    end   = end_date or datetime.now().strftime("%Y-%m-%d")
    start = (datetime.strptime(end, "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")

    response = ce.get_cost_and_usage(
        TimePeriod={"Start": start, "End": end},
        Granularity="DAILY",
        GroupBy=[{"Type": "TAG", "Key": group_by_tag}],
        Metrics=["UnblendedCost"]
    )

    results = []
    for time_period in response["ResultsByTime"]:
        date = time_period["TimePeriod"]["Start"]
        for group in time_period["Groups"]:
            group_key = group["Keys"][0].replace(f"{group_by_tag}$", "") or "untagged"
            cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
            results.append({"date": date, "group": group_key, "cost": cost})

    return results


def get_monthly_costs_by_team(months: int = 3) -> list[dict]:
    """
    Returns monthly cost totals grouped by the Team tag.
    """
    ce = get_client()

    end   = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=months * 30)).strftime("%Y-%m-%d")

    response = ce.get_cost_and_usage(
        TimePeriod={"Start": start, "End": end},
        Granularity="MONTHLY",
        GroupBy=[
            {"Type": "TAG", "Key": "Team"},
            {"Type": "TAG", "Key": "Service"}
        ],
        Metrics=["UnblendedCost"]
    )

    results = []
    for time_period in response["ResultsByTime"]:
        month = time_period["TimePeriod"]["Start"][:7]
        for group in time_period["Groups"]:
            team    = group["Keys"][0].replace("Team$", "") or "untagged"
            service = group["Keys"][1].replace("Service$", "") or "untagged"
            cost    = float(group["Metrics"]["UnblendedCost"]["Amount"])
            results.append({"month": month, "team": team, "service": service, "cost": cost})

    return results


def get_spot_vs_ondemand_ratio() -> dict:
    """
    Returns the cost split between Spot and On-Demand EC2 usage this month.
    """
    ce = get_client()

    start = datetime.now().replace(day=1).strftime("%Y-%m-%d")
    end   = datetime.now().strftime("%Y-%m-%d")

    response = ce.get_cost_and_usage(
        TimePeriod={"Start": start, "End": end},
        Granularity="MONTHLY",
        Filter={
            "Dimensions": {
                "Key": "SERVICE",
                "Values": ["Amazon Elastic Compute Cloud - Compute"]
            }
        },
        GroupBy=[{"Type": "DIMENSION", "Key": "PURCHASE_TYPE"}],
        Metrics=["UnblendedCost"]
    )

    result = {"spot": 0.0, "on_demand": 0.0, "reserved": 0.0}

    for time_period in response["ResultsByTime"]:
        for group in time_period["Groups"]:
            purchase_type = group["Keys"][0].lower()
            cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
            if "spot" in purchase_type:
                result["spot"] += cost
            elif "on demand" in purchase_type or "on-demand" in purchase_type:
                result["on_demand"] += cost
            else:
                result["reserved"] += cost

    total = sum(result.values())
    if total > 0:
        result["spot_pct"] = round(result["spot"] / total * 100, 1)
        result["on_demand_pct"] = round(result["on_demand"] / total * 100, 1)
    else:
        result["spot_pct"] = 0
        result["on_demand_pct"] = 0

    return result
