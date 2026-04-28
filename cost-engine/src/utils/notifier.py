"""
Alert and notification sender.
Supports Slack webhooks and AWS SNS.
"""
import json
import os
import urllib.request
import urllib.error
from typing import Optional


def send_slack_alert(title: str, details: list[dict], color: str = "danger") -> bool:
    """
    Post an alert to Slack via webhook.
    Set SLACK_WEBHOOK_URL in environment or SSM parameter /finops/slack-webhook.
    """
    webhook_url = _get_slack_webhook_url()
    if not webhook_url:
        print("No Slack webhook URL configured. Skipping Slack notification.")
        return False

    # Format anomalies as Slack attachment fields
    fields = []
    for item in details[:10]:  # Cap at 10 items
        if "service" in item and "spike_pct" in item:
            fields.append({
                "title": item["service"],
                "value": f"Baseline: ${item['baseline_avg']}/day → Recent: ${item['recent_avg']}/day (+{item['spike_pct']}%)",
                "short": False
            })
        else:
            fields.append({
                "title": str(item.get("title", "")),
                "value": str(item.get("value", "")),
                "short": True
            })

    payload = {
        "username": "FinOps Bot",
        "icon_emoji": ":moneybag:",
        "attachments": [{
            "color": color,
            "title": title,
            "fields": fields,
            "footer": "multicloud-finops-platform",
            "ts": int(__import__("time").time())
        }]
    }

    data = json.dumps(payload).encode("utf-8")
    req  = urllib.request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except urllib.error.URLError as e:
        print(f"Failed to send Slack alert: {e}")
        return False


def send_sns_alert(title: str, message: str, topic_arn: Optional[str] = None) -> bool:
    """
    Publish an alert to an SNS topic.
    """
    import boto3

    arn = topic_arn or os.environ.get("SNS_ALERT_TOPIC_ARN")
    if not arn:
        print("No SNS topic ARN configured. Skipping SNS notification.")
        return False

    sns = boto3.client("sns", region_name="us-east-1")
    try:
        sns.publish(
            TopicArn=arn,
            Subject=title,
            Message=message
        )
        return True
    except Exception as e:
        print(f"Failed to send SNS alert: {e}")
        return False


def send_alert(title: str, details: list[dict]) -> None:
    """
    Send alert via all configured channels.
    """
    send_slack_alert(title, details)

    message = f"{title}\n\n" + "\n".join(
        f"- {d.get('service', d.get('title', ''))}: {d}"
        for d in details
    )
    send_sns_alert(title, message)


def _get_slack_webhook_url() -> Optional[str]:
    """Get Slack webhook URL from env or SSM."""
    url = os.environ.get("SLACK_WEBHOOK_URL")
    if url:
        return url

    # Fall back to SSM Parameter Store
    try:
        import boto3
        ssm = boto3.client("ssm", region_name="us-east-1")
        response = ssm.get_parameter(
            Name="/finops/slack-webhook",
            WithDecryption=True
        )
        return response["Parameter"]["Value"]
    except Exception:
        return None
