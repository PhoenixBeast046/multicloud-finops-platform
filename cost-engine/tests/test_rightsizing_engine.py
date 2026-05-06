"""
Unit tests for rightsizing_engine.py

All AWS API calls are mocked — no real infrastructure required.
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, call

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from rightsizing_engine import (
    analyze_ec2_rightsizing,
    _check_anomaly,
    _estimate_savings,
    _get_rds_recommendation,
    MONTHLY_PRICES,
    RIGHTSIZING_MAP,
    CPU_THRESHOLD_PCT
)


class TestEstimateSavings(unittest.TestCase):
    def test_known_types(self):
        savings = _estimate_savings("m5.xlarge", "m5.large")
        self.assertEqual(savings, MONTHLY_PRICES["m5.xlarge"] - MONTHLY_PRICES["m5.large"])
        self.assertGreater(savings, 0)

    def test_unknown_type_returns_zero(self):
        savings = _estimate_savings("x99.superlarge", "t3.medium")
        self.assertEqual(savings, 0)

    def test_no_negative_savings(self):
        # If recommended is more expensive for some reason, return 0
        savings = _estimate_savings("t3.medium", "m5.xlarge")
        self.assertGreaterEqual(savings, 0)


class TestGetRdsRecommendation(unittest.TestCase):
    def test_downgrades_m5_large(self):
        rec = _get_rds_recommendation("db.m5.large")
        self.assertEqual(rec, "db.t3.large")

    def test_no_recommendation_for_smallest(self):
        rec = _get_rds_recommendation("db.t3.medium")
        self.assertIsNone(rec)

    def test_unknown_type_returns_none(self):
        rec = _get_rds_recommendation("db.x99.huge")
        self.assertIsNone(rec)


class TestAnalyzeEc2Rightsizing(unittest.TestCase):
    def _make_instance(self, instance_id, instance_type, tags=None):
        return {
            "InstanceId":   instance_id,
            "InstanceType": instance_type,
            "State":        {"Name": "running"},
            "Tags": [
                {"Key": k, "Value": v}
                for k, v in (tags or {
                    "Service":     "order-service",
                    "Team":        "platform",
                    "Environment": "dev",
                    "CostCenter":  "CC-001"
                }).items()
            ]
        }

    @patch("rightsizing_engine.get_ec2_cpu_avg")
    @patch("rightsizing_engine.boto3")
    def test_flags_underutilized_instance(self, mock_boto3, mock_cpu):
        """An instance with 5% avg CPU should be flagged for downsizing."""
        mock_cpu.return_value = 5.0  # Below 10% threshold

        ec2_client = MagicMock()
        mock_boto3.client.return_value = ec2_client

        # Mock paginator
        paginator = MagicMock()
        ec2_client.get_paginator.return_value = paginator
        paginator.paginate.return_value = [
            {
                "Reservations": [{
                    "Instances": [self._make_instance("i-abc123", "m5.xlarge")]
                }]
            }
        ]

        recommendations = analyze_ec2_rightsizing()

        self.assertEqual(len(recommendations), 1)
        rec = recommendations[0]
        self.assertEqual(rec["instance_id"], "i-abc123")
        self.assertEqual(rec["current_type"], "m5.xlarge")
        self.assertEqual(rec["recommended_type"], RIGHTSIZING_MAP["m5.xlarge"])
        self.assertAlmostEqual(rec["avg_cpu_pct"], 5.0)
        self.assertGreater(rec["estimated_savings_monthly"], 0)

    @patch("rightsizing_engine.get_ec2_cpu_avg")
    @patch("rightsizing_engine.boto3")
    def test_skips_well_utilized_instance(self, mock_boto3, mock_cpu):
        """An instance with 45% CPU should NOT be flagged."""
        mock_cpu.return_value = 45.0

        ec2_client = MagicMock()
        mock_boto3.client.return_value = ec2_client

        paginator = MagicMock()
        ec2_client.get_paginator.return_value = paginator
        paginator.paginate.return_value = [
            {
                "Reservations": [{
                    "Instances": [self._make_instance("i-def456", "m5.xlarge")]
                }]
            }
        ]

        recommendations = analyze_ec2_rightsizing()
        self.assertEqual(len(recommendations), 0)

    @patch("rightsizing_engine.get_ec2_cpu_avg")
    @patch("rightsizing_engine.boto3")
    def test_skips_unmappable_instance_type(self, mock_boto3, mock_cpu):
        """An instance type not in RIGHTSIZING_MAP should be skipped."""
        mock_cpu.return_value = 2.0  # Very low CPU

        ec2_client = MagicMock()
        mock_boto3.client.return_value = ec2_client

        paginator = MagicMock()
        ec2_client.get_paginator.return_value = paginator
        paginator.paginate.return_value = [
            {
                "Reservations": [{
                    "Instances": [self._make_instance("i-ghi789", "p3.16xlarge")]
                }]
            }
        ]

        recommendations = analyze_ec2_rightsizing()
        self.assertEqual(len(recommendations), 0)

    @patch("rightsizing_engine.get_ec2_cpu_avg")
    @patch("rightsizing_engine.boto3")
    def test_skips_instance_with_no_cpu_data(self, mock_boto3, mock_cpu):
        """Instance with no CloudWatch data should be skipped."""
        mock_cpu.return_value = None

        ec2_client = MagicMock()
        mock_boto3.client.return_value = ec2_client

        paginator = MagicMock()
        ec2_client.get_paginator.return_value = paginator
        paginator.paginate.return_value = [
            {
                "Reservations": [{
                    "Instances": [self._make_instance("i-jkl012", "m5.large")]
                }]
            }
        ]

        recommendations = analyze_ec2_rightsizing()
        self.assertEqual(len(recommendations), 0)

    @patch("rightsizing_engine.get_ec2_cpu_avg")
    @patch("rightsizing_engine.boto3")
    def test_sorted_by_savings_descending(self, mock_boto3, mock_cpu):
        """Results should be sorted highest savings first."""
        mock_cpu.return_value = 3.0

        ec2_client = MagicMock()
        mock_boto3.client.return_value = ec2_client

        paginator = MagicMock()
        ec2_client.get_paginator.return_value = paginator
        paginator.paginate.return_value = [
            {
                "Reservations": [
                    {"Instances": [self._make_instance("i-large", "m5.2xlarge")]},
                    {"Instances": [self._make_instance("i-medium", "m5.large")]}
                ]
            }
        ]

        recommendations = analyze_ec2_rightsizing()
        if len(recommendations) >= 2:
            self.assertGreaterEqual(
                recommendations[0]["estimated_savings_monthly"],
                recommendations[1]["estimated_savings_monthly"]
            )


class TestRightsizingMap(unittest.TestCase):
    def test_all_mappings_have_price_data(self):
        """Every type in RIGHTSIZING_MAP should have a known price."""
        for current, recommended in RIGHTSIZING_MAP.items():
            self.assertIn(current, MONTHLY_PRICES, f"No price for {current}")
            self.assertIn(recommended, MONTHLY_PRICES, f"No price for {recommended}")

    def test_recommended_is_cheaper_than_current(self):
        """Every recommendation should result in cost savings."""
        for current, recommended in RIGHTSIZING_MAP.items():
            if current in MONTHLY_PRICES and recommended in MONTHLY_PRICES:
                self.assertLess(
                    MONTHLY_PRICES[recommended],
                    MONTHLY_PRICES[current],
                    f"Recommended {recommended} is not cheaper than {current}"
                )


if __name__ == "__main__":
    unittest.main()
