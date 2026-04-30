"""
Cost Anomaly Detector — Lambda handler.

Pulls 30 days of daily AWS + GCP spend per service.
Compares the last 7-day average to a 30-day rolling baseline.
Flags services that exceed 2 standard deviations above baseline.
Saves results to S3 for the dashboard and sends alerts.

Triggered daily via EventBridge schedule.
"""
import json
import logging
import os
import statistics
from datetime import datetime

import boto3

from utils.aws_cost_explorer import get_daily_costs
from utils.notifier import send_alert

logger = logging.getLogger()
logger.setLevel(logging.INFO)

BASELINE_DAYS    = 30
RECENT_DAYS      = 7
STD_DEV_FACTOR   = 2.0
MIN_DAILY_COST   = 10.0  # Ignore noise below $10/day


def handler(event, context):
    """Lambda entry point."""
    logger.info("Starting anomaly detection run")

    try:
        anomalies = detect_anomalies()

        # Save to S3 for dashboard
        _save_to_s3(anomalies, "data/anomalies.json")

        if anomalies:
            count = len(anomalies)
            send_alert(
                title=f"Cost Anomaly Alert: {count} service{'s' if count > 1 else ''} with unusual spend",
                details=anomalies
            )
            logger.info(f"Detected {count} anomalies, alerts sent")
        else:
            logger.info("No anomalies detected")

        return {
            "statusCode": 200,
            "anomalies": len(anomalies),
            "run_date": datetime.now().strftime("%Y-%m-%d")
        }

    except Exception as e:
        logger.error(f"Anomaly detection failed: {e}", exc_info=True)
        raise


def detect_anomalies() -> list[dict]:
    """
    Core detection logic — separated for testability.

    Returns a list of anomaly dicts:
        {
            "service":       "order-service",
            "baseline_avg":  45.23,
            "recent_avg":    134.56,
            "spike_pct":     197.5,
            "threshold":     92.11,
            "cloud":         "aws"
        }
    """
    daily_costs = get_daily_costs(days=BASELINE_DAYS, group_by_tag="Service")
    service_series = _build_service_series(daily_costs)

    anomalies = []
    for service, daily_values in service_series.items():
        anomaly = _check_anomaly(service, daily_values, cloud="aws")
        if anomaly:
            anomalies.append(anomaly)

    # GCP costs (optional — requires billing export to BigQuery)
    try:
        from utils.gcp_billing import get_daily_costs as get_gcp_costs
        gcp_daily = get_gcp_costs(days=BASELINE_DAYS, group_by_label="service-name")
        gcp_series = _build_service_series(gcp_daily)
        for service, daily_values in gcp_series.items():
            anomaly = _check_anomaly(service, daily_values, cloud="gcp")
            if anomaly:
                anomalies.append(anomaly)
    except Exception as e:
        logger.warning(f"GCP cost pull failed (skipping): {e}")

    # Sort by spike percentage descending
    anomalies.sort(key=lambda x: x["spike_pct"], reverse=True)
    return anomalies


def _build_service_series(daily_costs: list[dict]) -> dict[str, list[float]]:
    """Group daily costs into per-service time series."""
    series: dict[str, list[float]] = {}
    for entry in sorted(daily_costs, key=lambda x: x["date"]):
        service = entry["group"]
        series.setdefault(service, []).append(entry["cost"])
    return series


def _check_anomaly(
    service: str,
    daily_values: list[float],
    cloud: str = "aws"
) -> dict | None:
    """
    Check if a service's recent spend exceeds the 2-sigma threshold.
    Returns an anomaly dict or None.
    """
    if len(daily_values) < BASELINE_DAYS - RECENT_DAYS:
        return None  # Not enough history

    baseline = daily_values[:-RECENT_DAYS]   # Days 1 through (N - 7)
    recent   = daily_values[-RECENT_DAYS:]   # Last 7 days

    if not baseline:
        return None

    mean = statistics.mean(baseline)
    std  = statistics.stdev(baseline) if len(baseline) > 1 else 0

    threshold  = mean + (STD_DEV_FACTOR * std)
    recent_avg = statistics.mean(recent)

    # Must exceed threshold AND minimum noise floor
    if recent_avg > threshold and recent_avg > MIN_DAILY_COST:
        return {
            "service":      service,
            "cloud":        cloud,
            "baseline_avg": round(mean, 2),
            "recent_avg":   round(recent_avg, 2),
            "spike_pct":    round((recent_avg - mean) / max(mean, 0.01) * 100, 1),
            "threshold":    round(threshold, 2)
        }

    return None


def _save_to_s3(data: list[dict], key: str) -> None:
    """Save JSON data to the dashboard S3 bucket."""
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
    logger.info(f"Saved {len(data)} records to s3://{bucket}/{key}")
