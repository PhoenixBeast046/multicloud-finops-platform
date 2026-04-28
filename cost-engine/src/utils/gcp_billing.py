"""
GCP Cloud Billing API wrapper.
Pulls daily/monthly cost data from BigQuery billing export (recommended)
or the Cloud Billing API directly.

Prerequisites:
  - Enable the Cloud Billing API
  - Set up billing export to BigQuery (recommended for rich data)
  - Set GCP_PROJECT_ID, GCP_BILLING_ACCOUNT_ID env vars
"""
import os
from datetime import datetime, timedelta
from typing import Optional


def get_daily_costs(
    days: int = 30,
    group_by_label: str = "service-name",
    end_date: Optional[str] = None
) -> list[dict]:
    """
    Returns daily GCP costs grouped by a label key.
    Queries BigQuery billing export for accurate data.

    Returns:
        [{"date": "2024-01-15", "group": "order-service", "cost": 12.34}, ...]
    """
    try:
        from google.cloud import bigquery
    except ImportError:
        raise ImportError("Install google-cloud-bigquery: pip install google-cloud-bigquery")

    project_id  = os.environ.get("GCP_PROJECT_ID")
    dataset     = os.environ.get("GCP_BILLING_DATASET", "billing_export")
    table       = os.environ.get("GCP_BILLING_TABLE", "gcp_billing_export_v1")

    end   = end_date or datetime.now().strftime("%Y-%m-%d")
    start = (datetime.strptime(end, "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")

    client = bigquery.Client(project=project_id)

    query = f"""
        SELECT
            DATE(usage_start_time) AS date,
            COALESCE(
                (SELECT value FROM UNNEST(labels) WHERE key = '{group_by_label}'),
                'untagged'
            ) AS group_key,
            ROUND(SUM(cost), 4) AS cost
        FROM `{project_id}.{dataset}.{table}`
        WHERE DATE(usage_start_time) BETWEEN '{start}' AND '{end}'
          AND cost > 0
        GROUP BY 1, 2
        ORDER BY 1, 3 DESC
    """

    results = []
    for row in client.query(query):
        results.append({
            "date":  str(row["date"]),
            "group": row["group_key"],
            "cost":  float(row["cost"])
        })

    return results


def get_monthly_costs_by_team(months: int = 3) -> list[dict]:
    """
    Returns monthly GCP cost totals grouped by the 'team' label.
    """
    try:
        from google.cloud import bigquery
    except ImportError:
        raise ImportError("Install google-cloud-bigquery: pip install google-cloud-bigquery")

    project_id = os.environ.get("GCP_PROJECT_ID")
    dataset    = os.environ.get("GCP_BILLING_DATASET", "billing_export")
    table      = os.environ.get("GCP_BILLING_TABLE", "gcp_billing_export_v1")

    start = (datetime.now() - timedelta(days=months * 30)).strftime("%Y-%m-%d")
    end   = datetime.now().strftime("%Y-%m-%d")

    client = bigquery.Client(project=project_id)

    query = f"""
        SELECT
            FORMAT_DATE('%Y-%m', DATE(usage_start_time)) AS month,
            COALESCE(
                (SELECT value FROM UNNEST(labels) WHERE key = 'team'),
                'untagged'
            ) AS team,
            COALESCE(
                (SELECT value FROM UNNEST(labels) WHERE key = 'service-name'),
                'untagged'
            ) AS service,
            ROUND(SUM(cost), 2) AS cost
        FROM `{project_id}.{dataset}.{table}`
        WHERE DATE(usage_start_time) BETWEEN '{start}' AND '{end}'
          AND cost > 0
        GROUP BY 1, 2, 3
        ORDER BY 1, 4 DESC
    """

    results = []
    for row in client.query(query):
        results.append({
            "month":   row["month"],
            "team":    row["team"],
            "service": row["service"],
            "cost":    float(row["cost"])
        })

    return results
