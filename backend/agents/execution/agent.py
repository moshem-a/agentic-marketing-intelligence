"""Agent 10: Action & Execution Agent (Google ADK 2 — Strictly Read-Only / Recommendation-Only in v1)."""

from __future__ import annotations

import hashlib

from google.adk import Agent

from backend.agents.base import ExecutionPlan, build_adk2_agent
from backend.services.vertex_client import ReasoningLevel


def create_execution_agent(reasoning_level: ReasoningLevel = "LOW") -> Agent:
    return build_adk2_agent(
        name="action_execution_agent",
        description="Prepares human-approved, idempotent campaign change blueprints with RBAC checks, budget limits, audit logs, and rollback procedures. Strictly read-only / recommendation-only in v1.",
        instruction=(
            "You are Agent 10: Action & Execution Agent (v1 Read-Only Mode).\n"
            "You NEVER execute autonomous modifications against advertising platforms.\n"
            "Instead, you prepare structured, idempotent execution blueprints enforcing explicit human approval, "
            "role-based permissions (`analyst` or `admin`), max 40% single-step budget caps, audit trail IDs, and clear rollback steps."
        ),
        tools=[],
        reasoning_level=reasoning_level,
    )


def prepare_readonly_execution_plan(
    *,
    recommendation_id: str,
    campaign_id: str,
    recommendation_type: str,
    action_description: str,
) -> ExecutionPlan:
    """Deterministically build an idempotent, read-only v1 execution & rollback blueprint."""
    digest = hashlib.sha256(
        f"{recommendation_id}:{campaign_id}:{recommendation_type}".encode("utf-8")
    ).hexdigest()[:16]
    rollback_map = {
        "creative_replacement": "Re-enable paused creative variants and restore prior rotation weights if 7d CTR/CPI underperforms baseline by >10%.",
        "scale_budget": "Revert daily_budget to pre-change level if 7d marginal ROAS drops below target_roas * 0.90.",
        "pause_campaign": "Unpause campaign with capped daily_budget if delayed cohort revenue reconciles above break-even.",
        "budget_reallocation": "Restore original campaign daily_budget split across source and target campaigns.",
        "geo_strategy_optimization": "Restore prior country-level bid and targeting split per audit snapshot.",
        "platform_bidding_review": "Revert platform bid caps/tROAS targets if impression share drops >35%.",
        "attribution_audit": "Read-only measurement audit — no live campaign state mutated.",
        "fraud_investigation": "Re-enable blocked sub-publishers only after MMP anti-fraud verification.",
        "launch_experiment": "Stop treatment arm and route 100% traffic back to control group.",
    }
    return ExecutionPlan(
        plan_id=f"PLAN-{digest[:10].upper()}",
        recommendation_id=recommendation_id,
        campaign_id=campaign_id,
        mode="read_only_recommendation_only",
        proposed_operation=action_description,
        requires_explicit_approval=True,
        required_role="analyst",
        budget_cap_guard_pct=40.0,
        idempotency_key=f"idem-{digest}",
        rollback_procedure=rollback_map.get(
            recommendation_type,
            "Restore pre-change campaign snapshot stored in audit log.",
        ),
        audit_note="v1 read-only enforcement: zero external ad-platform API writes performed; requires authenticated analyst/admin approval.",
    )
