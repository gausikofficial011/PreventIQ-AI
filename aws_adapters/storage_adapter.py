"""Optional AWS Extension Adapters (S3, DynamoDB, CloudWatch).

These adapters are disabled by default (`AWS_ADAPTER_ENABLED=false`) so the
platform runs completely locally with zero paid cloud requirements.
Enable via environment variables and IAM roles in AWS deployments.
Do not hardcode AWS credentials.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class AdapterStatus:
    service: str
    enabled: bool
    configured: bool
    mode: str
    detail: str


class S3StorageAdapter:
    """Optional Amazon S3 adapter for sensor datasets and generated PDF/CSV reports."""

    def __init__(self) -> None:
        self.enabled = os.getenv("AWS_ADAPTER_ENABLED", "false").lower() == "true"
        self.bucket = os.getenv("AWS_S3_BUCKET", "")
        self.region = os.getenv("AWS_REGION", "us-east-1")

    def status(self) -> AdapterStatus:
        configured = bool(self.enabled and self.bucket)
        return AdapterStatus(
            service="Amazon S3",
            enabled=self.enabled,
            configured=configured,
            mode="aws_s3" if configured else "local_filesystem_fallback",
            detail=(
                f"Configured for private bucket '{self.bucket}' ({self.region}) using IAM role credentials."
                if configured
                else "Using local private storage under backend/data/. Set AWS_ADAPTER_ENABLED=true and AWS_S3_BUCKET to activate."
            ),
        )

    def upload_file(self, local_path: str, object_key: str) -> Optional[str]:
        if not (self.enabled and self.bucket):
            return None
        import boto3  # type: ignore[import-not-found]

        client = boto3.client("s3", region_name=self.region)
        client.upload_file(local_path, self.bucket, object_key, ExtraArgs={"ServerSideEncryption": "AES256"})
        return f"s3://{self.bucket}/{object_key}"


class CloudWatchTelemetryAdapter:
    """Optional CloudWatch metrics/logs adapter."""

    def __init__(self) -> None:
        self.enabled = os.getenv("AWS_ADAPTER_ENABLED", "false").lower() == "true"
        self.log_group = os.getenv("AWS_CLOUDWATCH_LOG_GROUP", "")
        self.region = os.getenv("AWS_REGION", "us-east-1")

    def status(self) -> AdapterStatus:
        configured = bool(self.enabled and self.log_group)
        return AdapterStatus(
            service="Amazon CloudWatch",
            enabled=self.enabled,
            configured=configured,
            mode="aws_cloudwatch" if configured else "structured_stdout_fallback",
            detail=(
                f"Shipping structured JSON telemetry to '{self.log_group}'."
                if configured
                else "Using local structured JSON logging. Set AWS_CLOUDWATCH_LOG_GROUP to enable."
            ),
        )


def get_aws_readiness() -> list[dict]:
    s3 = S3StorageAdapter().status()
    cw = CloudWatchTelemetryAdapter().status()
    dynamo_enabled = os.getenv("AWS_ADAPTER_ENABLED", "false").lower() == "true" and bool(os.getenv("AWS_DYNAMODB_TABLE"))
    return [
        s3.__dict__,
        cw.__dict__,
        AdapterStatus(
            service="Amazon DynamoDB",
            enabled=os.getenv("AWS_ADAPTER_ENABLED", "false").lower() == "true",
            configured=dynamo_enabled,
            mode="aws_dynamodb" if dynamo_enabled else "sqlalchemy_relational_default",
            detail="Primary deployment uses normalized PostgreSQL/Supabase or local SQLite; DynamoDB adapter reserved for serverless metadata.",
        ).__dict__,
        AdapterStatus(
            service="AWS Lambda / Compute",
            enabled=False,
            configured=False,
            mode="local_fastapi_worker",
            detail="Heavy ML/SHAP/OR-Tools workloads should run on container compute (ECS/App Runner/EC2), while Lambda handles lightweight upload triggers.",
        ).__dict__,
    ]
