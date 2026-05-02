"""
Spot Interruption Manager — Lambda handler.

Triggered by EventBridge when AWS sends a 2-minute Spot interruption notice.
Gracefully drains the associated Kubernetes node before the instance is terminated.

Flow:
  1. EventBridge fires on EC2 Spot Interruption Warning
  2. Lambda resolves instance → K8s node name via EC2 tag
  3. kubectl cordon: prevents new pod scheduling
  4. kubectl drain: evicts existing pods (90s timeout — leaves 30s buffer)
  5. ASG automatically launches On-Demand replacement
  6. Tags instance with SpotInterrupted=true for tracking
"""
import json
import logging
import os
import subprocess
import tempfile

import boto3
import base64

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    """
    Lambda entry point. Expects EventBridge Spot interruption event:
    {
        "source": "aws.ec2",
        "detail-type": "EC2 Spot Instance Interruption Warning",
        "detail": {
            "instance-id": "i-1234567890abcdef0",
            "instance-action": "terminate"
        }
    }
    """
    logger.info(f"Spot interruption event received: {json.dumps(event)}")

    instance_id = event["detail"]["instance-id"]
    logger.info(f"Processing Spot interruption for instance: {instance_id}")

    ec2 = boto3.client("ec2")

    try:
        # Resolve instance details
        instance_info = ec2.describe_instances(InstanceIds=[instance_id])
        instance = instance_info["Reservations"][0]["Instances"][0]
        tags = {t["Key"]: t["Value"] for t in instance.get("Tags", [])}

        # Get K8s node name from EC2 tag set by user data script
        node_name = tags.get("kubernetes.io/hostname") or tags.get("k8s-node-name")

        result = {
            "instance_id": instance_id,
            "service":     tags.get("Service", "unknown"),
            "node_name":   node_name,
            "drained":     False
        }

        if node_name:
            cluster_name = os.environ.get("EKS_CLUSTER_NAME")
            region       = os.environ.get("AWS_REGION", "us-east-1")

            if cluster_name:
                _configure_kubectl(cluster_name, region)
                _drain_node(node_name)
                result["drained"] = True
                logger.info(f"Successfully drained K8s node: {node_name}")
            else:
                logger.warning("EKS_CLUSTER_NAME not set, skipping kubectl drain")
        else:
            logger.warning(f"No kubernetes.io/hostname tag on instance {instance_id}, skipping drain")

        # Tag the instance for tracking
        ec2.create_tags(
            Resources=[instance_id],
            Tags=[
                {"Key": "SpotInterrupted", "Value": "true"},
                {"Key": "SpotInterruptedAt", "Value": context.aws_request_id}
            ]
        )

        logger.info(f"Spot interruption handled: {result}")
        return result

    except Exception as e:
        logger.error(f"Failed to handle Spot interruption for {instance_id}: {e}", exc_info=True)
        # Don't raise — the instance is being terminated regardless
        return {"instance_id": instance_id, "error": str(e), "drained": False}


def _configure_kubectl(cluster_name: str, region: str) -> None:
    """
    Configure kubectl for the EKS cluster using the Lambda execution role.
    Writes a kubeconfig to a temp file.
    """
    eks = boto3.client("eks", region_name=region)
    cluster = eks.describe_cluster(name=cluster_name)["cluster"]

    # Build kubeconfig
    ca_data  = cluster["certificateAuthority"]["data"]
    endpoint = cluster["endpoint"]

    # Get auth token
    token_response = boto3.client("eks", region_name=region).generate_presigned_url(
        ClientMethod="describe_cluster",
        Params={"name": cluster_name},
        ExpiresIn=60
    )

    kubeconfig = {
        "apiVersion": "v1",
        "kind": "Config",
        "clusters": [{
            "name": cluster_name,
            "cluster": {
                "server": endpoint,
                "certificate-authority-data": ca_data
            }
        }],
        "users": [{
            "name": "lambda",
            "user": {
                "exec": {
                    "apiVersion": "client.authentication.k8s.io/v1beta1",
                    "command": "aws",
                    "args": [
                        "eks", "get-token",
                        "--cluster-name", cluster_name,
                        "--region", region
                    ]
                }
            }
        }],
        "contexts": [{
            "name": cluster_name,
            "context": {"cluster": cluster_name, "user": "lambda"}
        }],
        "current-context": cluster_name
    }

    config_path = "/tmp/kubeconfig"
    with open(config_path, "w") as f:
        import yaml
        yaml.dump(kubeconfig, f)

    os.environ["KUBECONFIG"] = config_path


def _drain_node(node_name: str) -> None:
    """
    Cordon the node (prevent new scheduling), then drain existing pods.
    Uses 90s timeout — leaves 30s buffer within the 2-min interruption window.
    """
    # Cordon first: prevents scheduler from placing new pods
    _run_kubectl(["cordon", node_name])
    logger.info(f"Node {node_name} cordoned")

    # Drain: evict existing pods gracefully
    _run_kubectl([
        "drain", node_name,
        "--ignore-daemonsets",
        "--delete-emptydir-data",
        "--force",
        "--timeout=90s"
    ])
    logger.info(f"Node {node_name} drained")


def _run_kubectl(args: list[str]) -> None:
    """Run a kubectl command. Raises subprocess.CalledProcessError on failure."""
    cmd = ["kubectl"] + args
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=100)

    if result.returncode != 0:
        logger.error(f"kubectl {' '.join(args)} failed:\n{result.stderr}")
        raise subprocess.CalledProcessError(result.returncode, cmd, result.stderr)

    logger.debug(f"kubectl output: {result.stdout}")
