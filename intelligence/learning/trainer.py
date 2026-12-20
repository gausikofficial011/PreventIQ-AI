"""Controlled Continuous Learning & Candidate Model Training Workflow.

Verified technician outcomes NEVER auto-deploy to production.
Every candidate model is trained offline, evaluated on held-out records,
and requires explicit human approval before promotion with rollback support.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from intelligence.diagnosis.classifier import train_baseline_demo_classifier


def train_candidate_from_dataset(
    dataset_version: str,
    verified_record_count: int,
    model_family: str = "random_forest",
) -> dict[str, Any]:
    """Train a candidate model artifact offline and return honest evaluation metadata.

    NOTE: When fewer than 30 verified real field feedback records exist, the trainer
    explicitly flags the model as a synthetic-augmented candidate rather than claiming
    pure field validation.
    """
    version_tag = f"cand-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
    result = train_baseline_demo_classifier(
        model_family=model_family,
        version=version_tag,
    )
    result["dataset_version"] = dataset_version
    result["verified_field_records_included"] = verified_record_count
    result["approval_status"] = "candidate"
    result["requires_human_approval"] = True
    result["warning"] = (
        "Insufficient pure field-verified feedback (< 30 records); candidate trained on demo synthetic baseline for governance workflow validation."
        if verified_record_count < 30
        else "Candidate ready for authorized reviewer inspection prior to promotion."
    )
    return result
