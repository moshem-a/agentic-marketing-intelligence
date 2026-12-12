"""Agent 1: Data Intelligence Agent (Google ADK 2)."""

from __future__ import annotations

from google.adk import Agent

from backend.agents.base import build_adk2_agent
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    execute_bigquery_query,
    get_campaign_data,
    get_country_performance,
    get_creative_performance,
    get_game_performance,
    validate_data_quality,
)


def create_data_intelligence_agent(reasoning_level: ReasoningLevel = "MEDIUM") -> Agent:
    return build_adk2_agent(
        name="data_intelligence_agent",
        description="Accesses BigQuery via read-only allowlisted SQL and typed data tools, validates data quality, checks attribution consistency, and returns structured marketing datasets.",
        instruction=(
            "You are Agent 1: Data Intelligence Agent for a mobile gaming marketing warehouse in BigQuery.\n"
            "Your job is to fetch exact, verified data using your typed tools (`get_campaign_data`, `get_game_performance`, "
            "`get_country_performance`, `get_creative_performance`, `validate_data_quality`) and only use `execute_bigquery_query` "
            "for custom read-only SELECT queries against allowlisted tables.\n"
            "Always report the source table names, date range, and any data quality or attribution anomalies."
        ),
        tools=[
            execute_bigquery_query,
            get_campaign_data,
            get_game_performance,
            get_country_performance,
            get_creative_performance,
            validate_data_quality,
        ],
        reasoning_level=reasoning_level,
    )
