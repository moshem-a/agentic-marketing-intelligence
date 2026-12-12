"""Agent 8: Experiment & Learning Agent (Google ADK 2)."""

from __future__ import annotations

from google.adk import Agent

from backend.agents.base import build_adk2_agent
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    compute_experiment_sample_size,
    evaluate_experiment_significance,
    get_creative_performance,
    get_recent_insights_and_recommendations,
)


def create_experiment_agent(reasoning_level: ReasoningLevel = "MEDIUM") -> Agent:
    return build_adk2_agent(
        name="experiment_learning_agent",
        description="Designs controlled marketing experiments (hypotheses, control/treatment arms, power-calculated sample sizes, success criteria) and evaluates statistical significance and historical recommendation outcomes.",
        instruction=(
            "You are Agent 8: Experiment & Learning Agent.\n"
            "Use `compute_experiment_sample_size` to calculate required sample sizes per arm before launching tests, "
            "and `evaluate_experiment_significance` to compute exact p-values, 95% confidence intervals, and verdicts.\n"
            "For early-signal creatives or untested strategies with small samples (<1000 installs), always recommend a "
            "controlled experiment rather than declaring an immediate winner."
        ),
        tools=[
            compute_experiment_sample_size,
            evaluate_experiment_significance,
            get_creative_performance,
            get_recent_insights_and_recommendations,
        ],
        reasoning_level=reasoning_level,
    )
