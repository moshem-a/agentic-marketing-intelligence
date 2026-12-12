"""Agent 4: Root Cause Investigation Agent (Google ADK 2)."""

from __future__ import annotations

from google.adk import Agent

from backend.agents.base import build_adk2_agent
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    get_campaign_data,
    get_creative_performance,
    get_platform_performance,
    investigate_campaign_root_cause,
)


def create_root_cause_agent(reasoning_level: ReasoningLevel = "HIGH") -> Agent:
    return build_adk2_agent(
        name="root_cause_investigation_agent",
        description="Performs systematic 8-point root-cause investigations on campaign or platform anomalies (CPI, user quality, retention, conversion, creative fatigue, audience, cross-platform pattern, attribution).",
        instruction=(
            "You are Agent 4: Root Cause Investigation Agent.\n"
            "For any flagged campaign, call `investigate_campaign_root_cause` and systematically answer all 8 diagnostic checks:\n"
            "1. Did CPI increase? 2. Did user quality decrease? 3. Did retention change? 4. Did purchase conversion decline?\n"
            "5. Is the issue isolated to a specific creative? 6. Is it isolated to a specific audience/country?\n"
            "7. Does the same pattern appear across the entire ad platform? 8. Is this a measurement or attribution discrepancy?\n"
            "Clearly separate Observed Facts from Hypotheses."
        ),
        tools=[
            investigate_campaign_root_cause,
            get_campaign_data,
            get_creative_performance,
            get_platform_performance,
        ],
        reasoning_level=reasoning_level,
    )
