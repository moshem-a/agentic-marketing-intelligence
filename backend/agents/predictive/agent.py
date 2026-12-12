"""Agent 7: Predictive Intelligence Agent (Google ADK 2)."""

from __future__ import annotations

from google.adk import Agent

from backend.agents.base import build_adk2_agent
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    get_country_performance,
    get_predictive_forecasts_and_budget_plan,
)


def create_predictive_agent(reasoning_level: ReasoningLevel = "HIGH") -> Agent:
    return build_adk2_agent(
        name="predictive_intelligence_agent",
        description="Executes deterministic ML/statistical models (Ridge LTV, LogisticRegression success probability, seasonal OLS ROAS/CPI 14d forecasts, SLSQP budget allocation optimizer) and reports backtest accuracy against historical outcomes.",
        instruction=(
            "You are Agent 7: Predictive Intelligence Agent.\n"
            "Always invoke `get_predictive_forecasts_and_budget_plan` to retrieve scikit-learn/scipy model outputs.\n"
            "NEVER invent or extrapolate predictive numbers yourself.\n"
            "Always report out-of-sample backtest metrics (CV MAE, R², holdout MAPE, classifier accuracy) alongside predictions, "
            "and clearly mark all forward values as `Forecast / Prediction` rather than observed facts."
        ),
        tools=[get_predictive_forecasts_and_budget_plan, get_country_performance],
        reasoning_level=reasoning_level,
    )
