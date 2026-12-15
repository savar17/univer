"""Statistical rigor utilities: Wilson score 95% CI, McNemar exact test, classification metrics."""

from __future__ import annotations

import math
from typing import Any

Z_95 = 1.959963984540054


def wilson_ci(successes: int, total: int, z: float = Z_95) -> dict[str, float]:
    """Compute proportion and 95% Wilson score confidence interval."""
    if total <= 0:
        return {"rate": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half_width = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return {
        "rate": round(p, 4),
        "ci_low": round(max(0.0, center - half_width), 4),
        "ci_high": round(min(1.0, center + half_width), 4),
    }


def mcnemar_exact_p(b: int, c: int) -> float:
    """Two-sided exact binomial McNemar p-value for discordant paired counts (b, c)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return round(min(1.0, 2.0 * tail), 8)


def classification_metrics(y_true: list[bool], y_pred: list[bool]) -> dict[str, Any]:
    """Compute confusion counts, Precision, Recall, F1, FPR, FNR, Accuracy with Wilson 95% CIs."""
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if (not t) and p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if (not t) and (not p))
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and (not p))

    n_total = len(y_true)
    n_pos = tp + fn
    n_neg = tn + fp
    n_pred_pos = tp + fp

    precision = wilson_ci(tp, n_pred_pos) if n_pred_pos > 0 else {"rate": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    recall = wilson_ci(tp, n_pos) if n_pos > 0 else {"rate": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    fpr = wilson_ci(fp, n_neg) if n_neg > 0 else {"rate": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    fnr = wilson_ci(fn, n_pos) if n_pos > 0 else {"rate": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    accuracy = wilson_ci(tp + tn, n_total)

    p_val = precision["rate"]
    r_val = recall["rate"]
    f1 = round((2 * p_val * r_val) / (p_val + r_val), 4) if (p_val + r_val) > 0 else 0.0

    return {
        "n_total": n_total,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_alert_rate": fpr,
        "missed_change_rate": fnr,
        "accuracy": accuracy,
    }
