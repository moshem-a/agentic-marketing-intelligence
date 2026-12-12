"""Deterministic Policy & Governance Gate (Spec Audit INV-1.3).

Runs independently of the LLM ValidationGovernanceAgent (Agent 9).
Agent 9 may reject a recommendation, but CANNOT override a deterministic policy failure!
"""

from __future__ import annotations

from typing import Any

from backend.configuration.settings import get_settings


def evaluate_deterministic_policy(
    recommendation: dict[str, Any],
    *,
    campaign_context: dict[str, Any] | None = None,
    attribution_flagged: bool = False,
    fraud_flagged: bool = False,
) -> dict[str, Any]:
    """Enforce hard business, statistical, attribution, and safety invariants."""
    th = get_settings().thresholds
    reasons: list[str] = []
    rec_type = str(recommendation.get("type") or recommendation.get("recommendation_type") or "").lower()
    evidence = recommendation.get("evidence") or {}
    confidence = float(recommendation.get("confidence", recommendation.get("confidence_score", 0.0)))

    # 1. Require non-empty supporting evidence
    if not isinstance(evidence, dict) or len(evidence) == 0:
        reasons.append("REJECTED: Missing quantitative supporting evidence.")

    # 2. Confidence calibration bounds
    if confidence < 0.45:
        reasons.append(f"REJECTED: Confidence score ({confidence:.2f}) below minimum governance floor (0.45).")

    # 3. Attribution maturity guard (Scenario H protection)
    if attribution_flagged and rec_type in ("pause_campaign", "decrease_budget", "stop_campaign"):
        reasons.append(
            "REJECTED: Attribution discrepancy/postback lag active — premature pause or budget cut blocked until measurement audit completes."
        )

    # 4. Fraud protection guard (Scenario I protection)
    if fraud_flagged and rec_type in ("scale_budget", "increase_budget", "budget_reallocation_in"):
        reasons.append(
            "REJECTED: Active traffic fraud alert — budget scaling strictly prohibited."
        )

    # 5. High-LTV campaign protection (Scenario B protection)
    if campaign_context:
        roas = float(campaign_context.get("roas") or 0.0)
        target_roas = float(campaign_context.get("target_roas") or 1.2)
        profit = float(campaign_context.get("contribution_profit") or 0.0)
        if rec_type in ("pause_campaign", "stop_campaign") and roas >= target_roas * 1.15 and profit > 0:
            reasons.append(
                f"REJECTED: Campaign has strong profitability (ROAS {roas:.2f}x >= target {target_roas:.2f}x, profit ${profit:,.0f}); do not pause based on CPI alone."
            )

    # 6. Early creative sample-size guard (Scenario J protection)
    sample_installs = evidence.get("installs")
    if (
        rec_type in ("declare_winner_full_rollout", "full_creative_rollout")
        and isinstance(sample_installs, (int, float))
        and sample_installs < th.min_experiment_sample_size
    ):
        reasons.append(
            f"REJECTED: Sample size ({int(sample_installs)} installs) is below statistical minimum ({th.min_experiment_sample_size}); run a controlled experiment instead."
        )

    # 7. v1 Read-Only Human Approval Enforcement
    requires_approval = bool(recommendation.get("requires_approval", True))
    if not requires_approval:
        reasons.append("REJECTED: v1 governance requires explicit human approval (`requires_approval=True`) on all recommendations.")

    approved = len(reasons) == 0
    return {
        "deterministic_approved": approved,
        "validation_status": "approved_by_validator" if approved else "rejected_by_validator",
        "reasons": reasons if reasons else ["Passed all deterministic data, attribution, fraud, sample-size, and governance checks."],
    }
