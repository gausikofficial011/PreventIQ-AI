"""Explainable AI (SHAP TreeExplainer with transparent fallback).

Clearly marks that feature attribution shows statistical contribution inside the
model, NOT proof of physical causality.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def explain_prediction(
    model_bundle: dict[str, Any],
    feat_df: pd.DataFrame,
    row_index: int,
    target_class: str,
) -> dict[str, Any]:
    """Compute local & global feature attributions using SHAP TreeExplainer."""
    clf = model_bundle["model"]
    features = model_bundle["feature_schema"]
    class_names = model_bundle["class_names"]

    X = feat_df[features].to_numpy(dtype=float)
    row_idx = min(max(int(row_index), 0), len(X) - 1)
    x_row = X[row_idx : row_idx + 1]

    class_idx = class_names.index(target_class) if target_class in class_names else 0
    method_used = "shap_tree_explainer"

    try:
        import shap  # type: ignore[import-not-found]

        explainer = shap.TreeExplainer(clf)
        sv = explainer.shap_values(x_row)

        # Normalize SHAP output shapes across shap/sklearn/xgboost versions
        if isinstance(sv, list):
            vals = np.array(sv[class_idx])[0]
        else:
            arr = np.array(sv)
            if arr.ndim == 3:
                vals = arr[0, :, class_idx]
            elif arr.ndim == 2:
                vals = arr[0, :]
            else:
                vals = arr.flatten()[: len(features)]
        vals = np.nan_to_num(vals, nan=0.0, posinf=0.0, neginf=0.0)
        base_val = explainer.expected_value
        if isinstance(base_val, (list, np.ndarray)):
            bv_arr = np.array(base_val).flatten()
            expected = float(bv_arr[class_idx]) if class_idx < len(bv_arr) else float(bv_arr[0])
        else:
            expected = float(base_val)
    except Exception:
        # Transparent fallback: standardized feature deviation × global importance
        method_used = "feature_importance_x_zscore_fallback"
        expected = round(1.0 / max(len(class_names), 1), 4)
        importances = getattr(clf, "feature_importances_", np.ones(len(features)) / len(features))
        means = np.mean(X, axis=0)
        stds = np.where(np.std(X, axis=0) > 1e-6, np.std(X, axis=0), 1.0)
        z = (x_row[0] - means) / stds
        vals = np.clip(z * importances, -1.0, 1.0)

    contributions = []
    for i, feat in enumerate(features):
        contributions.append({
            "feature": feat,
            "feature_value": round(float(x_row[0, i]), 3),
            "shap_value": round(float(vals[i]), 4),
            "abs_impact": round(abs(float(vals[i])), 4),
            "direction": "increases_likelihood" if float(vals[i]) >= 0 else "decreases_likelihood",
        })
    contributions.sort(key=lambda c: c["abs_impact"], reverse=True)

    # Global model feature importance
    global_imp = []
    raw_imp = getattr(clf, "feature_importances_", None)
    if raw_imp is not None:
        for i, feat in enumerate(features):
            global_imp.append({"feature": feat, "importance": round(float(raw_imp[i]), 4)})
        global_imp.sort(key=lambda g: g["importance"], reverse=True)

    top3 = [c["feature"] for c in contributions[:3]]
    summary = (
        f"For row #{row_idx}, the most influential features associated with '{target_class}' "
        f"under {model_bundle['model_name']} were: {', '.join(top3)}. "
        "Positive values push the model score upward; negative values push it downward."
    )

    return {
        "method": method_used,
        "target_class": target_class,
        "explained_row_index": row_idx,
        "expected_base_value": round(expected, 4),
        "contributions": contributions,
        "global_importance": global_imp[:10],
        "summary": summary,
        "causal_disclaimer": (
            "IMPORTANT: Feature importance and SHAP attributions measure statistical associations "
            "inside the trained model. They do NOT establish physical root-cause causality."
        ),
        "model_limitations": [
            "Correlated sensors (e.g., airflow and fan_power) share attribution weight.",
            "Demo baseline model explanations are illustrative until trained on verified field data.",
        ],
    }
