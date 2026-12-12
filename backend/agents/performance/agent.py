"""Agent 2: Campaign Performance Analyst (Google ADK 2)."""

from __future__ import annotations

from google.adk import Agent

from backend.agents.base import build_adk2_agent
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    get_campaign_data,
    get_country_performance,
    get_creative_performance,
    get_game_performance,
    get_platform_performance,
    get_portfolio_kpis,
)


def create_performance_analyst_agent(reasoning_level: ReasoningLevel = "MEDIUM") -> Agent:
    return build_adk2_agent(
        name="campaign_performance_analyst",
        description="Analyzes deterministic marketing KPIs (Spend, CTR, CPC, CPI, CVR, ROAS, ARPU, ARPPU, LTV, Retention D1/D7/D30, Payback Period, Contribution Profit) across games, platforms, countries, campaigns, and creatives.",
        instruction=(
            "You are Agent 2: Campaign Performance Analyst.\n"
            "Analyze performance across games, advertising platforms, countries, campaigns, creatives, and user cohorts.\n"
            "CRITICAL: Never mix platform `attributed_revenue` and `actual_cohort_iap_revenue` by adding them together — "
            "always keep them explicitly separated. Always cite exact time window, campaign IDs, and source tables."
        ),
        tools=[
            get_portfolio_kpis,
            get_game_performance,
            get_platform_performance,
            get_country_performance,
            get_campaign_data,
            get_creative_performance,
        ],
        reasoning_level=reasoning_level,
    )
