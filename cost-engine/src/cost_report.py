"""
Weekly Cost Report Generator — Lambda handler.

Aggregates spend by team + service + cloud for the past week.
Uploads an HTML summary report to S3.
Posts a Slack-format webhook summary.
Saves structured JSON for the dashboard.

Triggered weekly via EventBridge schedule.
"""
import json
import logging
import os
from datetime import datetime, timedelta
from collections import defaultdict

import boto3

from utils.aws_cost_explorer import get_daily_costs, get_monthly_costs_by_team, get_spot_vs_ondemand_ratio
from utils.notifier import send_slack_alert

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    """Lambda entry point."""
    logger.info("Generating weekly cost report")

    try:
        report = generate_report()

        _save_json_to_s3(report, "data/summary.json")
        _upload_html_report(report)
        _send_slack_summary(report)

        logger.info(f"Cost report generated. Total weekly: ${report['aws_weekly_total']:.2f}")
        return {"statusCode": 200, "weekly_total": report["aws_weekly_total"]}

    except Exception as e:
        logger.error(f"Cost report failed: {e}", exc_info=True)
        raise


def generate_report() -> dict:
    """
    Build the full weekly cost report dict.
    """
    today     = datetime.now()
    week_ago  = today - timedelta(days=7)
    two_weeks = today - timedelta(days=14)

    # Current week vs previous week
    current_week_costs = get_daily_costs(days=7, group_by_tag="Service")
    prev_week_costs    = get_daily_costs(days=14, group_by_tag="Service")
    # Previous week = days 8-14 ago
    prev_week_only = [c for c in prev_week_costs if c["date"] < week_ago.strftime("%Y-%m-%d")]

    aws_weekly_total  = sum(c["cost"] for c in current_week_costs)
    aws_prev_total    = sum(c["cost"] for c in prev_week_only)
    aws_week_delta    = aws_weekly_total - aws_prev_total
    aws_week_delta_pct = (aws_week_delta / max(aws_prev_total, 0.01)) * 100

    # By-team breakdown
    team_costs = get_monthly_costs_by_team(months=1)
    by_team = defaultdict(float)
    for entry in team_costs:
        by_team[entry["team"]] += entry["cost"]

    # Spot vs On-Demand
    spot_ratio = get_spot_vs_ondemand_ratio()

    # GCP total (optional)
    gcp_weekly_total = 0.0
    try:
        from utils.gcp_billing import get_daily_costs as gcp_daily_costs
        gcp_costs = gcp_daily_costs(days=7, group_by_label="service-name")
        gcp_weekly_total = sum(c["cost"] for c in gcp_costs)
    except Exception:
        pass

    return {
        "generated_at":      today.isoformat(),
        "period_start":      week_ago.strftime("%Y-%m-%d"),
        "period_end":        today.strftime("%Y-%m-%d"),
        "aws_weekly_total":  round(aws_weekly_total, 2),
        "aws_prev_week":     round(aws_prev_total, 2),
        "aws_week_delta":    round(aws_week_delta, 2),
        "aws_week_delta_pct": round(aws_week_delta_pct, 1),
        "gcp_weekly_total":  round(gcp_weekly_total, 2),
        "total_weekly":      round(aws_weekly_total + gcp_weekly_total, 2),
        "by_team":           dict(sorted(by_team.items(), key=lambda x: x[1], reverse=True)),
        "spot_ratio":        spot_ratio,
        "top_services":      _top_services(current_week_costs, n=5)
    }


def _top_services(costs: list[dict], n: int = 5) -> list[dict]:
    """Return top N services by total cost."""
    by_service = defaultdict(float)
    for c in costs:
        by_service[c["group"]] += c["cost"]

    return [
        {"service": svc, "weekly_cost": round(cost, 2)}
        for svc, cost in sorted(by_service.items(), key=lambda x: x[1], reverse=True)[:n]
    ]


def _upload_html_report(report: dict) -> None:
    """Generate a simple HTML cost summary and upload to S3."""
    bucket = os.environ.get("DASHBOARD_BUCKET")
    if not bucket:
        return

    team_rows = "".join(
        f"<tr><td>{team}</td><td>${cost:.2f}</td></tr>"
        for team, cost in report["by_team"].items()
    )

    service_rows = "".join(
        f"<tr><td>{s['service']}</td><td>${s['weekly_cost']:.2f}</td></tr>"
        for s in report["top_services"]
    )

    delta_color = "red" if report["aws_week_delta"] > 0 else "green"
    delta_sign  = "+" if report["aws_week_delta"] > 0 else ""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>FinOps Weekly Report — {report['period_end']}</title>
  <style>
    body {{ font-family: -apple-system, sans-serif; max-width: 800px; margin: 40px auto; color: #333; }}
    h1 {{ border-bottom: 2px solid #232f3e; padding-bottom: 10px; }}
    .metric {{ display: inline-block; background: #f5f5f5; border-radius: 8px;
               padding: 20px; margin: 10px; min-width: 160px; text-align: center; }}
    .metric .value {{ font-size: 2em; font-weight: bold; }}
    .metric .label {{ color: #666; font-size: 0.9em; margin-top: 5px; }}
    table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
    th {{ background: #232f3e; color: white; padding: 10px; text-align: left; }}
    td {{ padding: 8px 10px; border-bottom: 1px solid #eee; }}
    tr:hover {{ background: #f9f9f9; }}
    .delta {{ color: {delta_color}; }}
  </style>
</head>
<body>
  <h1>FinOps Weekly Cost Report</h1>
  <p>Period: {report['period_start']} → {report['period_end']}</p>

  <div>
    <div class="metric">
      <div class="value">${report['aws_weekly_total']:.0f}</div>
      <div class="label">AWS This Week</div>
      <div class="delta">{delta_sign}${abs(report['aws_week_delta']):.0f} ({delta_sign}{report['aws_week_delta_pct']:.1f}%)</div>
    </div>
    <div class="metric">
      <div class="value">${report['gcp_weekly_total']:.0f}</div>
      <div class="label">GCP This Week</div>
    </div>
    <div class="metric">
      <div class="value">{report['spot_ratio'].get('spot_pct', 0):.0f}%</div>
      <div class="label">Spot Usage</div>
    </div>
  </div>

  <h2>Spend by Team (This Month)</h2>
  <table>
    <thead><tr><th>Team</th><th>Cost</th></tr></thead>
    <tbody>{team_rows}</tbody>
  </table>

  <h2>Top Services (This Week)</h2>
  <table>
    <thead><tr><th>Service</th><th>Weekly Cost</th></tr></thead>
    <tbody>{service_rows}</tbody>
  </table>

  <p style="color: #999; font-size: 0.8em;">
    Generated at {report['generated_at']} by multicloud-finops-platform
  </p>
</body>
</html>"""

    s3 = boto3.client("s3")
    filename = f"reports/weekly-{report['period_end']}.html"
    s3.put_object(
        Bucket=bucket,
        Key=filename,
        Body=html.encode("utf-8"),
        ContentType="text/html",
        CacheControl="max-age=86400"
    )
    logger.info(f"HTML report uploaded to s3://{bucket}/{filename}")


def _send_slack_summary(report: dict) -> None:
    """Post a compact Slack summary."""
    delta_sign = "+" if report["aws_week_delta"] > 0 else ""

    details = [
        {"title": "AWS Weekly", "value": f"${report['aws_weekly_total']:.2f} ({delta_sign}{report['aws_week_delta_pct']:.1f}% vs last week)"},
        {"title": "GCP Weekly", "value": f"${report['gcp_weekly_total']:.2f}"},
        {"title": "Spot Usage", "value": f"{report['spot_ratio'].get('spot_pct', 0):.0f}%"}
    ]

    for s in report["top_services"][:3]:
        details.append({"title": s["service"], "value": f"${s['weekly_cost']:.2f}/week"})

    color = "danger" if report["aws_week_delta_pct"] > 20 else "good"
    send_slack_alert(
        title=f"Weekly Cost Report — {report['period_end']} | Total: ${report['total_weekly']:.2f}",
        details=details,
        color=color
    )


def _save_json_to_s3(data: dict, key: str) -> None:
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
