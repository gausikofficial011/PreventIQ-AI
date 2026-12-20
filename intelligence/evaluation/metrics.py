"""Leakage-free Evaluation Metrics for Fault Classifiers & Anomaly Detectors."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import label_binarize


def expected_calibration_error(y_true_idx: np.ndarray, y_proba: np.ndarray, n_bins: int = 10) -> float:
    """Compute multiclass top-label Expected Calibration Error (ECE)."""
    confidences = np.max(y_proba, axis=1)
    preds = np.argmax(y_proba, axis=1)
    correct = (preds == y_true_idx).astype(float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true_idx)
    for b in range(n_bins):
        lo, hi = bins[b], bins[b + 1]
        mask = (confidences > lo) & (confidences <= hi)
        if mask.sum() > 0:
            ece += (mask.sum() / n) * abs(float(correct[mask].mean() - confidences[mask].mean()))
    return round(float(ece), 4)


def evaluate_multiclass_classifier(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_proba: np.ndarray,
    class_names: list[str],
    normal_class_idx: int = 0,
) -> dict[str, Any]:
    """Compute comprehensive model evaluation scorecard."""
    labels = list(range(len(class_names)))
    precision = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    recall = float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))

    # False alarm rate: fraction of normal rows predicted as faulty
    normal_mask = y_true == normal_class_idx
    if normal_mask.sum() > 0:
        false_alarm_rate = float((y_pred[normal_mask] != normal_class_idx).mean())
    else:
        false_alarm_rate = 0.0

    # Detection delay proxy (samples from first fault sample to first true positive fault prediction)
    fault_indices = np.where(y_true != normal_class_idx)[0]
    tp_indices = np.where((y_true != normal_class_idx) & (y_pred != normal_class_idx))[0]
    delay_samples = int(tp_indices[0] - fault_indices[0]) if (len(fault_indices) > 0 and len(tp_indices) > 0) else 0
    delay_minutes = round(max(0, delay_samples) * 15.0, 1)

    y_bin = label_binarize(y_true, classes=labels)
    roc_auc: float | None = None
    pr_auc: float | None = None
    try:
        if y_proba.shape[1] == len(class_names) and np.all(y_bin.sum(axis=0) > 0):
            roc_auc = round(float(roc_auc_score(y_bin, y_proba, average="macro", multi_class="ovr")), 4)
            pr_auc = round(float(average_precision_score(y_bin, y_proba, average="macro")), 4)
    except Exception:
        roc_auc = None
        pr_auc = None

    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    ece = expected_calibration_error(y_true, y_proba)

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "roc_auc": roc_auc,
        "pr_auc": pr_auc,
        "false_alarm_rate": round(false_alarm_rate, 4),
        "detection_delay_minutes": delay_minutes,
        "calibration_error": ece,
        "test_dataset_size": int(len(y_true)),
        "confusion_matrix": cm,
        "class_names": class_names,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
