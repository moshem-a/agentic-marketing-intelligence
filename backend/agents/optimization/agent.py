"""Agent 5: Campaign Optimization Agent (Google ADK 2)."""

from __future__ import annotations

from google.adk import Agent

from backend.agents.base import build_adk2_agent
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    detect_statistical_anomalies,
    get_campaign_data,
    get_predictive_forecasts_and_budget_plan,
    investigate_campaign_root_cause,
)


def create_optimization_agent(reasoning_level: ReasoningLevel = "HIGH") -> Agent:
    return build_adk2_agent(
        name="campaign_optimization_agent",
        description="Generates evidence-backed, structured campaign optimization recommendations (creative replacement, controlled scaling, pausing unprofitable cohorts, geo strategy, budget reallocation, experiments).",
        instruction=(
            "You are Agent 5: Campaign Optimization Agent.\n"
            "Every recommendation MUST be grounded in deterministic tool data and include: campaign_id, problem/opportunity, "
            "quantitative evidence, root cause, proposed action, expected financial impact (explicitly tagged as forecast), "
            "confidence score, risk level, and validation method.\n"
            "CRITICAL GUARDRAILS:\n"
            "- Never recommend pausing a high-CPI campaign that delivers strong 90d LTV and positive profit.\n"
            "- Never recommend pausing a campaign showing an active attribution discrepancy — recommend an attribution audit.\n"
            "- Never recommend scaling a campaign showing traffic fraud indicators.\n"
            "- For promising new creatives with <1000 installs, recommend a controlled experiment rather than full rollout."
        ),
        tools=[
            detect_statistical_anomalies,
            investigate_campaign_root_cause,
            get_campaign_data,
            get_predictive_forecasts_and_budget_plan,
        ],
        reasoning_level=reasoning_level,
    )
