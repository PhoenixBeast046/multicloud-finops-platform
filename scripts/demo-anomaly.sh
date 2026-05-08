#!/usr/bin/env bash
# demo-anomaly.sh — Simulate a cost spike to demonstrate anomaly detection.
#
# WARNING: This launches real EC2 instances. Use a sandbox/demo AWS account.
#          Estimated cost: ~$5 for a 30-minute demo run.
#
# What it does:
#   1. Launches 5x m5.2xlarge instances tagged as Service=demo-spike
#   2. Waits for Cost Explorer to register the spend (~1 hour for CE, immediate for CW)
#   3. Terminates all demo instances
#   4. The anomaly_detector Lambda will flag demo-spike on its next run
#
# Usage: ./scripts/demo-anomaly.sh [ami-id] [region]

set -euo pipefail

REGION="${2:-us-east-1}"
COUNT=5
INSTANCE_TYPE="m5.2xlarge"
TAG_SERVICE="demo-spike"
TAG_TEAM="demo"

# Use Amazon Linux 2 AMI if not provided
if [[ -z "${1:-}" ]]; then
  AMI_ID="$(aws ec2 describe-images \
    --region "${REGION}" \
    --owners amazon \
    --filters 'Name=name,Values=amzn2-ami-hvm-*-x86_64-gp2' \
              'Name=state,Values=available' \
    --query 'sort_by(Images, &CreationDate)[-1].ImageId' \
    --output text)"
else
  AMI_ID="$1"
fi

echo "Demo anomaly simulation"
echo "  Region:        ${REGION}"
echo "  AMI:           ${AMI_ID}"
echo "  Instance type: ${INSTANCE_TYPE} x${COUNT}"
echo "  Service tag:   ${TAG_SERVICE}"
echo ""
echo "WARNING: This will launch real EC2 instances (~\$5 for 30 minutes)."
read -p "Proceed? (yes/no): " CONFIRM
[[ "${CONFIRM}" == "yes" ]] || { echo "Aborted."; exit 0; }

echo ""
echo "Launching ${COUNT}x ${INSTANCE_TYPE} instances..."

INSTANCE_IDS="$(aws ec2 run-instances \
  --region "${REGION}" \
  --image-id "${AMI_ID}" \
  --instance-type "${INSTANCE_TYPE}" \
  --count "${COUNT}" \
  --tag-specifications "ResourceType=instance,Tags=[
    {Key=Service,Value=${TAG_SERVICE}},
    {Key=Team,Value=${TAG_TEAM}},
    {Key=Environment,Value=dev},
    {Key=CostCenter,Value=CC-DEMO}
  ]" \
  --instance-initiated-shutdown-behavior terminate \
  --query 'Instances[*].InstanceId' \
  --output text)"

echo "Launched: ${INSTANCE_IDS}"
echo ""
echo "Instances are running. Cost Explorer registers spend with ~1 hour delay."
echo "CloudWatch metrics (CPU) are available within minutes."
echo ""
echo "Waiting 30 minutes before terminating..."
echo "Press Ctrl+C to terminate immediately."

sleep 1800 || true

echo ""
echo "Terminating demo instances..."

aws ec2 terminate-instances \
  --region "${REGION}" \
  --instance-ids ${INSTANCE_IDS} \
  --no-cli-pager

echo "Done. Instances terminated."
echo ""
echo "The anomaly_detector Lambda will detect demo-spike on its next daily run."
echo "You can also trigger it manually in the AWS Lambda console."
