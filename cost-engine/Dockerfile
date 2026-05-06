# Lambda container image for all cost-engine functions.
# Each function is selected at runtime via FUNCTION_NAME env var.
# Build: docker build -t finops-cost-engine .
# Run locally: docker run -e FUNCTION_NAME=anomaly_detector -e AWS_DEFAULT_REGION=us-east-1 finops-cost-engine

FROM public.ecr.aws/lambda/python:3.12

# Install kubectl for spot_manager node drain operations
RUN curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" \
    && chmod +x kubectl \
    && mv kubectl /usr/local/bin/

# Install Python dependencies
COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

# Copy function source
COPY src/ ${LAMBDA_TASK_ROOT}/

# Lambda dispatcher — routes to correct handler based on FUNCTION_NAME env var
COPY docker-entrypoint.py ${LAMBDA_TASK_ROOT}/

CMD ["docker-entrypoint.handler"]
