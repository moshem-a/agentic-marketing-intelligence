"""Deterministic Experiment Design, Power Analysis, and Statistical Significance Engine."""

from __future__ import annotations

import math
from typing import Any

from scipy import stats


def calculate_required_sample_size(
    *,
    baseline_rate: float,
    minimum_detectable_lift: float,
    alpha: float = 0.05,
    power: float = 0.80,
) -> dict[str, Any]:
    """Two-proportion z-test sample size per arm (control and treatment)."""
    p1 = min(max(float(baseline_rate), 0.001), 0.99)
    p2 = min(max(p1 * (1.0 + float(minimum_detectable_lift)), 0.001), 0.999)
    if abs(p2 - p1) < 1e-6:
        raise ValueError("minimum_detectable_lift must produce a non-zero effect size.")

    z_alpha = float(stats.norm.ppf(1.0 - alpha / 2.0))
    z_beta = float(stats.norm.ppf(power))
    p_bar = 0.5 * (p1 + p2)

    num = (
        z_alpha * math.sqrt(2.0 * p_bar * (1.0 - p_bar))
        + z_beta * math.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))
    ) ** 2
    n_per_arm = int(math.ceil(num / ((p2 - p1) ** 2)))
    return {
        "baseline_rate": round(p1, 5),
        "target_rate": round(p2, 5),
        "minimum_detectable_lift": round(minimum_detectable_lift, 4),
        "alpha": alpha,
        "power": power,
        "sample_size_per_arm": max(100, n_per_arm),
        "total_sample_size": max(200, n_per_arm * 2),
    }


def evaluate_proportion_experiment(
    *,
    control_successes: int,
    control_total: int,
    treatment_successes: int,
    treatment_total: int,
    alpha: float = 0.05,
    min_sample_per_arm: int = 1000,
) -> dict[str, Any]:
    """Evaluate two-arm experiment statistical significance using two-proportion z-test."""
    if control_total <= 0 or treatment_total <= 0:
        raise ValueError("Sample sizes must be positive.")
    p_c = control_successes / control_total
    p_t = treatment_successes / treatment_total
    lift_pct = ((p_t - p_c) / p_c * 100.0) if p_c > 0 else 0.0

    p_pool = (control_successes + treatment_successes) / (control_total + treatment_total)
    se = math.sqrt(max(1e-12, p_pool * (1.0 - p_pool) * (1.0 / control_total + 1.0 / treatment_total)))
    z_stat = (p_t - p_c) / se
    p_value = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))

    se_diff = math.sqrt(
        max(1e-12, p_c * (1.0 - p_c) / control_total + p_t * (1.0 - p_t) / treatment_total)
    )
    ci_low = (p_t - p_c) - 1.96 * se_diff
    ci_high = (p_t - p_c) + 1.96 * se_diff

    underpowered = control_total < min_sample_per_arm or treatment_total < min_sample_per_arm
    if underpowered:
        verdict = "inconclusive_underpowered"
    elif p_value < alpha and p_t > p_c:
        verdict = "significant_win"
    elif p_value < alpha and p_t < p_c:
        verdict = "significant_loss"
    else:
        verdict = "null_result"

    return {
        "control_rate": round(p_c, 6),
        "treatment_rate": round(p_t, 6),
        "lift_pct": round(lift_pct, 2),
        "z_statistic": round(z_stat, 4),
        "p_value": round(p_value, 6),
        "ci_95_diff": [round(ci_low, 6), round(ci_high, 6)],
        "statistically_significant": bool(p_value < alpha and not underpowered),
        "underpowered": underpowered,
        "verdict": verdict,
    }
