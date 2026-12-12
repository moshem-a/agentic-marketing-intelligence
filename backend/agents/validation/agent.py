"""Agent 9: Validation & Governance Agent (Google ADK 2 + Deterministic Policy Gate)."""

from __future__ import annotations

from typing import Any

from google.adk import Agent

from backend.agents.base import ValidationDecision, build_adk2_agent
from backend.analytics.governance import evaluate_deterministic_policy
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    check_governance_policy,
    get_campaign_data,
    investigate_campaign_root_cause,
)


def create_validation_agent(reasoning_level: ReasoningLevel = "HIGH") -> Agent:
    return build_adk2_agent(
        name="validation_governance_agent",
        description="Independently audits recommendations for data validity, statistical reliability, attribution maturity, fraud protection, budget constraints, and business rules — empowered to reject unsupported recommendations.",
        instruction=(
            "You are Agent 9: Validation & Governance Agent.\n"
            "You are a strict skeptic and compliance gatekeeper. Always call `check_governance_policy` first.\n"
            "Reject any recommendation that:\n"
            "1. Lacks supporting quantitative evidence or has low confidence.\n"
            "2. Attempts to pause a campaign during an active attribution lag/discrepancy.\n"
            "3. Attempts to pause a high-CPI campaign that is profitable on 90d LTV / ROAS.\n"
            "4. Attempts to scale a campaign flagged for suspicious/fraudulent traffic.\n"
            "5. Declares an unconditional winner on <1000 installs instead of running a controlled experiment.\n"
            "6. Attempts to bypass human approval (`requires_approval=True`)."
        ),
        tools=[check_governance_policy, get_campaign_data, investigate_campaign_root_cause],
        reasoning_level=reasoning_level,
    )


def validate_recommendation_strict(
    recommendation: dict[str, Any],
    *,
    campaign_context: dict[str, Any] | None = None,
    attribution_flagged: bool = False,
    fraud_flagged: bool = False,
) -> ValidationDecision:
    """Deterministic + governance validation gate (INV-1.3: LLM can NEVER override a deterministic failure)."""
    det = evaluate_deterministic_policy(
        recommendation,
        campaign_context=campaign_context,
        attribution_flagged=attribution_flagged,
        fraud_flagged=fraud_flagged,
    )
    passed = bool(det["deterministic_approved"])
    risk = str(recommendation.get("risk") or "medium").lower()
    if risk not in ("low", "medium", "high"):
        risk = "medium"
    return ValidationDecision(
        recommendation_id=str(recommendation.get("recommendation_id", "REC-UNKNOWN")),
        approved=passed,
        deterministic_policy_passed=passed,
        llm_governance_verdict="approve" if passed else "reject",
        reasons=list(det["reasons"]),
        risk_assessment=risk,  # type: ignore[arg-type]
    )
