"""
Unit tests for anomaly_detector.py

Tests the core detection logic using fixture data.
No AWS calls are made — uses mocked data.
"""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from anomaly_detector import detect_anomalies, _build_service_series, _check_anomaly


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_cost_fixture():
    """Parse the Cost Explorer fixture into the format returned by get_daily_costs()."""
    with open(FIXTURES_DIR / "cost_explorer_response.json") as f:
        raw = json.load(f)

    results = []
    for time_period in raw["ResultsByTime"]:
        date = time_period["TimePeriod"]["Start"]
        for group in time_period["Groups"]:
            group_key = group["Keys"][0].replace("Service$", "") or "untagged"
            cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
            results.append({"date": date, "group": group_key, "cost": cost})

    return results


class TestBuildServiceSeries(unittest.TestCase):
    def test_groups_by_service(self):
        daily = [
            {"date": "2024-01-01", "group": "order-service", "cost": 10.0},
            {"date": "2024-01-02", "group": "order-service", "cost": 12.0},
            {"date": "2024-01-01", "group": "api-gateway",   "cost": 5.0},
        ]
        series = _build_service_series(daily)
        self.assertIn("order-service", series)
        self.assertIn("api-gateway", series)
        self.assertEqual(series["order-service"], [10.0, 12.0])
        self.assertEqual(series["api-gateway"], [5.0])

    def test_sorts_by_date(self):
        daily = [
            {"date": "2024-01-03", "group": "svc", "cost": 30.0},
            {"date": "2024-01-01", "group": "svc", "cost": 10.0},
            {"date": "2024-01-02", "group": "svc", "cost": 20.0},
        ]
        series = _build_service_series(daily)
        self.assertEqual(series["svc"], [10.0, 20.0, 30.0])


class TestCheckAnomaly(unittest.TestCase):
    def test_detects_spike(self):
        # Normal baseline: ~45/day. Spike: ~135/day.
        baseline = [45.0] * 23
        recent   = [135.0] * 7
        values   = baseline + recent

        result = _check_anomaly("order-service", values)
        self.assertIsNotNone(result)
        self.assertEqual(result["service"], "order-service")
        self.assertGreater(result["spike_pct"], 100)
        self.assertGreater(result["recent_avg"], result["threshold"])

    def test_no_anomaly_stable(self):
        # Stable spend — no spike
        values = [45.0] * 30
        result = _check_anomaly("stable-service", values)
        self.assertIsNone(result)

    def test_ignores_small_amounts(self):
        # Even if 2x, skip if below $10/day threshold
        baseline = [3.0] * 23
        recent   = [9.0] * 7
        values   = baseline + recent
        result = _check_anomaly("cheap-service", values)
        self.assertIsNone(result)

    def test_insufficient_history(self):
        # Only 5 days of data — not enough
        values = [50.0] * 5
        result = _check_anomaly("new-service", values)
        self.assertIsNone(result)

    def test_includes_cloud_field(self):
        baseline = [50.0] * 23
        recent   = [200.0] * 7
        values   = baseline + recent
        result = _check_anomaly("svc", values, cloud="gcp")
        self.assertEqual(result["cloud"], "gcp")


class TestDetectAnomaliesWithFixture(unittest.TestCase):
    @patch("anomaly_detector.get_daily_costs")
    def test_detects_order_service_spike(self, mock_costs):
        """order-service spikes from ~$45/day to ~$134/day in last 7 days of fixture."""
        mock_costs.return_value = load_cost_fixture()

        # Disable GCP to keep test isolated
        with patch("anomaly_detector.send_alert"):
            with patch.dict(os.environ, {"DASHBOARD_BUCKET": ""}, clear=False):
                with patch("anomaly_detector._save_to_s3"):
                    anomalies = detect_anomalies()

        services = [a["service"] for a in anomalies]
        self.assertIn("order-service", services)

        order_anomaly = next(a for a in anomalies if a["service"] == "order-service")
        self.assertGreater(order_anomaly["spike_pct"], 100)
        self.assertEqual(order_anomaly["cloud"], "aws")

    @patch("anomaly_detector.get_daily_costs")
    def test_no_anomaly_for_stable_service(self, mock_costs):
        """api-gateway has stable spend — should not be flagged."""
        mock_costs.return_value = load_cost_fixture()

        with patch("anomaly_detector.send_alert"):
            with patch("anomaly_detector._save_to_s3"):
                anomalies = detect_anomalies()

        services = [a["service"] for a in anomalies]
        self.assertNotIn("api-gateway", services)

    @patch("anomaly_detector.get_daily_costs")
    def test_sorted_by_spike_pct(self, mock_costs):
        """Anomalies should be sorted descending by spike_pct."""
        mock_costs.return_value = load_cost_fixture()

        with patch("anomaly_detector.send_alert"):
            with patch("anomaly_detector._save_to_s3"):
                anomalies = detect_anomalies()

        if len(anomalies) > 1:
            for i in range(len(anomalies) - 1):
                self.assertGreaterEqual(
                    anomalies[i]["spike_pct"],
                    anomalies[i + 1]["spike_pct"]
                )


if __name__ == "__main__":
    unittest.main()
