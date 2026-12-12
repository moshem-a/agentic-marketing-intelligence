"""Agent 3: Proactive Anomaly Detection Agent (Google ADK 2)."""

from __future__ import annotations

from google.adk import Agent

from backend.agents.base import build_adk2_agent
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    detect_statistical_anomalies,
    get_platform_performance,
    get_portfolio_kpis,
)


def create_anomaly_detection_agent(reasoning_level: ReasoningLevel = "MEDIUM") -> Agent:
    return build_adk2_agent(
        name="proactive_anomaly_detection_agent",
        description="Executes deterministic statistical anomaly detection across spend, ROAS, CPI, retention, creative fatigue, attribution discrepancies, traffic fraud, and seasonal patterns.",
        instruction=(
            "You are Agent 3: Proactive Anomaly Detection Agent.\n"
            "Always call `detect_statistical_anomalies` first — never rely solely on intuition.\n"
            "Classify findings by severity (`critical`, `high`, `medium`, `low`), explicitly separate normal recurring seasonality "
            "(`seasonal_pattern`) from genuine defects, and prioritize critical fraud, platform-wide CPI spikes, attribution lag, "
            "creative fatigue, and unprofitable low-CPI traps."
        ),
        tools=[detect_statistical_anomalies, get_portfolio_kpis, get_platform_performance],
        reasoning_level=reasoning_level,
    )
