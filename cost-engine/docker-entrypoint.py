"""
Lambda dispatcher — routes invocations to the correct function handler
based on the FUNCTION_NAME environment variable.

This allows a single container image to serve multiple Lambda functions.

Supported values:
  - anomaly_detector
  - rightsizing_engine
  - spot_manager
  - tag_compliance
  - cost_report
"""
import importlib
import logging
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

FUNCTION_MAP = {
    "anomaly_detector":   "anomaly_detector.handler",
    "rightsizing_engine": "rightsizing_engine.handler",
    "spot_manager":       "spot_manager.handler",
    "tag_compliance":     "tag_compliance.handler",
    "cost_report":        "cost_report.handler",
}


def handler(event, context):
    function_name = os.environ.get("FUNCTION_NAME")
    if not function_name:
        raise ValueError("FUNCTION_NAME environment variable is required")

    handler_path = FUNCTION_MAP.get(function_name)
    if not handler_path:
        raise ValueError(
            f"Unknown FUNCTION_NAME: {function_name}. "
            f"Valid values: {list(FUNCTION_MAP.keys())}"
        )

    module_name, func_name = handler_path.rsplit(".", 1)
    logger.info(f"Dispatching to {handler_path}")

    module = importlib.import_module(module_name)
    func   = getattr(module, func_name)
    return func(event, context)
