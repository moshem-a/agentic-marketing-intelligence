"""Central Marketing Intelligence Orchestrator (Google ADK 2).

Coordinates all 10 specialized ADK 2 agents for:
  1. Natural-Language Conversational AI Analyst Chat (multi-turn context + fresh BigQuery data).
  2. Autonomous Multi-Agent Investigation & Recommendation Pipelines.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import re
from collections.abc import AsyncGenerator
from typing import Any

from google.adk import Agent

from backend.agents.anomaly_detection import create_anomaly_detection_agent
from backend.agents.base import AgentRunResult, build_adk2_agent, run_adk2_agent, stream_adk2_agent
from backend.agents.data_intelligence import create_data_intelligence_agent
from backend.agents.execution import create_execution_agent
from backend.agents.experiment import create_experiment_agent
from backend.agents.optimization import create_optimization_agent
from backend.agents.performance import create_performance_analyst_agent
from backend.agents.predictive import create_predictive_agent
from backend.agents.research import create_research_agent
from backend.agents.root_cause import create_root_cause_agent
from backend.agents.validation import create_validation_agent
from backend.services.bigquery_service import get_bigquery_service
from backend.services.vertex_client import ReasoningLevel
from backend.tools.marketing_tools import (
    check_governance_policy,
    compute_experiment_sample_size,
    detect_statistical_anomalies,
    evaluate_experiment_significance,
    execute_bigquery_query,
    get_campaign_data,
    get_country_performance,
    get_creative_performance,
    get_game_performance,
    get_platform_performance,
    get_portfolio_kpis,
    get_predictive_forecasts_and_budget_plan,
    get_recent_insights_and_recommendations,
    investigate_campaign_root_cause,
    validate_data_quality,
)

_CAMPAIGN_ID_RE = re.compile(r"\bG\d{3}-C\d{3}\b")

# Catalog of all 10 specialized ADK 2 agents for registry, testing, and observability UI
AGENT_CATALOG: list[dict[str, str]] = [
    {"id": "marketing_intelligence_orchestrator", "name": "Central Orchestrator", "framework": "Google ADK 2", "role": "Coordinates all 10 specialized agents and user analyst conversations"},
    {"id": "data_intelligence_agent", "name": "Agent 1: Data Intelligence", "framework": "Google ADK 2", "role": "BigQuery read-only SQL (AST firewall), schema & data quality"},
    {"id": "campaign_performance_analyst", "name": "Agent 2: Performance Analyst", "framework": "Google ADK 2", "role": "Deterministic KPIs across games, platforms, countries, creatives, cohorts"},
    {"id": "proactive_anomaly_detection_agent", "name": "Agent 3: Anomaly Detection", "framework": "Google ADK 2", "role": "Statistical anomaly, fatigue, fraud, attribution & seasonal detectors"},
    {"id": "root_cause_investigation_agent", "name": "Agent 4: Root Cause Investigator", "framework": "Google ADK 2", "role": "8-point structured causal diagnostic tree"},
    {"id": "campaign_optimization_agent", "name": "Agent 5: Campaign Optimizer", "framework": "Google ADK 2", "role": "Evidence-backed structured optimization recommendations"},
    {"id": "research_agent", "name": "Agent 6: External Research", "framework": "Google ADK 2", "role": "Grounded external industry research with source attribution"},
    {"id": "predictive_intelligence_agent", "name": "Agent 7: Predictive Intelligence", "framework": "Google ADK 2", "role": "ML LTV, ROAS/CPI forecasts & diminishing-returns budget allocator"},
    {"id": "experiment_learning_agent", "name": "Agent 8: Experiment & Learning", "framework": "Google ADK 2", "role": "Power/sample-size design, significance evaluation & outcome tracking"},
    {"id": "validation_governance_agent", "name": "Agent 9: Validation & Governance", "framework": "Google ADK 2", "role": "Deterministic + LLM critic able to reject unsupported recommendations"},
    {"id": "action_execution_agent", "name": "Agent 10: Action & Execution", "framework": "Google ADK 2", "role": "Read-only v1 idempotent change plans with HITL approval & rollback"},
]


def create_all_specialized_agents(reasoning_level: ReasoningLevel = "MEDIUM") -> dict[str, Agent]:
    """Instantiate all 10 specialized Google ADK 2 agents."""
    return {
        "data_intelligence": create_data_intelligence_agent(reasoning_level),
        "performance": create_performance_analyst_agent(reasoning_level),
        "anomaly_detection": create_anomaly_detection_agent(reasoning_level),
        "root_cause": create_root_cause_agent("HIGH" if reasoning_level != "LOW" else "LOW"),
        "optimization": create_optimization_agent("HIGH" if reasoning_level != "LOW" else "LOW"),
        "research": create_research_agent(reasoning_level),
        "predictive": create_predictive_agent(reasoning_level),
        "experiment": create_experiment_agent(reasoning_level),
        "validation": create_validation_agent("HIGH" if reasoning_level != "LOW" else "LOW"),
        "execution": create_execution_agent("LOW"),
    }


def create_orchestrator_agent(
    reasoning_level: ReasoningLevel = "MEDIUM",
    *,
    attach_sub_agents: bool = False,
) -> Agent:
    """Create the central Google ADK 2 Marketing Intelligence Orchestrator.

    In conversational chat mode, equips the orchestrator directly with all verified read-only
    BigQuery/Analytics tools (fast single-hop tool calling + zero hallucination) and optionally
    wires the specialized ADK 2 sub-agents for hierarchical delegation.
    """
    sub_agents = list(create_all_specialized_agents(reasoning_level).values()) if attach_sub_agents else []
    return build_adk2_agent(
        name="marketing_intelligence_orchestrator",
        description="Central AI Marketing Intelligence Analyst & Orchestrator coordinating BigQuery analytics, anomaly detection, root-cause investigation, predictive ML, experimentation, and governance.",
        instruction=(
            "You are the Principal AI Marketing Intelligence Analyst (built on Google ADK 2 + Gemini 4 Hydrogen).\n"
            "For EVERY analytical question, ALWAYS invoke the appropriate deterministic tool(s) first to retrieve fresh live BigQuery data — NEVER guess numbers.\n"
            "Tool selection guide:\n"
            "- Portfolio totals / what changed -> `get_portfolio_kpis`, `detect_statistical_anomalies`, `get_recent_insights_and_recommendations`\n"
            "- Compare platforms (e.g., Meta vs Google Ads) -> `get_platform_performance`\n"
            "- Countries / highest LTV / geo opportunities -> `get_country_performance`, `get_predictive_forecasts_and_budget_plan`\n"
            "- Specific campaigns / high CPI high LTV / which to pause -> `get_campaign_data`, `detect_statistical_anomalies`, `investigate_campaign_root_cause`\n"
            "- Creative fatigue / new creatives -> `get_creative_performance`, `detect_statistical_anomalies`\n"
            "- Where to allocate incremental budget (e.g., $20,000) -> `get_predictive_forecasts_and_budget_plan`\n"
            "- Experiments / sample size / significance -> `compute_experiment_sample_size`, `evaluate_experiment_significance`\n"
            "- Custom read-only data slices -> `execute_bigquery_query`\n\n"
            "EFFICIENCY & FORMATTING RULES:\n"
            "- Use 1–3 targeted tool calls (avoid redundant repeated calls to the same tool or re-checking already validator-approved recommendations).\n"
            "- Keep answers crisp, complete, and well-structured with clean Markdown headings, bullet lists, and concise GFM tables (never leave a table or sentence unfinished).\n\n"
            "REQUIRED ANSWER STRUCTURE (PRD Section 11):\n"
            "Every answer involving metrics MUST clearly state:\n"
            "1. **Executive Answer** (clear distinction between Observed Facts, Hypotheses, Predictions, and Recommendations)\n"
            "2. **Supporting Figures & Campaign IDs** (exact tool numbers, never double-counting platform attributed revenue with cohort IAP)\n"
            "3. **Time Period, Data Freshness & Source Tables**\n"
            "4. **Confidence & Limitations** (e.g., attribution maturity, sample size caveats, human-approval requirement)."
        ),
        tools=[
            get_portfolio_kpis,
            get_campaign_data,
            get_game_performance,
            get_platform_performance,
            get_country_performance,
            get_creative_performance,
            validate_data_quality,
            detect_statistical_anomalies,
            investigate_campaign_root_cause,
            get_predictive_forecasts_and_budget_plan,
            compute_experiment_sample_size,
            evaluate_experiment_significance,
            check_governance_policy,
            get_recent_insights_and_recommendations,
            execute_bigquery_query,
        ],
        sub_agents=sub_agents,
        reasoning_level=reasoning_level,
        temperature=0.15,
        timeout_seconds=75.0,
    )


async def run_analyst_chat(
    *,
    message: str,
    user_id: str,
    session_id: str,
    reasoning_level: ReasoningLevel = "MEDIUM",
) -> dict[str, Any]:
    """Handle a conversational turn with the ADK 2 AI Marketing Analyst, returning rich drill-down metadata."""
    bq = get_bigquery_service()
    freshness = await asyncio.to_thread(bq.health_check)
    orchestrator = create_orchestrator_agent(reasoning_level=reasoning_level)
    result: AgentRunResult = await run_adk2_agent(
        orchestrator,
        prompt=message,
        user_id=user_id,
        session_id=session_id,
        workflow_id=f"CHAT-{session_id[:12]}",
        reasoning_level=reasoning_level,
        max_events=24,
        timeout_seconds=75.0,
        persist_audit=True,
    )

    mentioned_campaigns = sorted(set(_CAMPAIGN_ID_RE.findall(result.text)))
    tools_used = [t["tool"] for t in result.tool_calls]
    source_tables = [f"{bq.dataset}.fact_campaign_daily", f"{bq.dataset}.vw_campaign_performance"]
    if any(t in tools_used for t in ("investigate_campaign_root_cause", "detect_statistical_anomalies")):
        source_tables.extend([f"{bq.dataset}.fact_user_acquisition", f"{bq.dataset}.fact_user_purchases", f"{bq.dataset}.fact_user_retention"])

    return {
        "session_id": session_id,
        "execution_id": result.execution_id,
        "trace_id": result.trace_id,
        "answer": result.text or "Unable to produce an analytical response at this time.",
        "model_identifier": result.model_identifier,
        "reasoning_level": result.reasoning_level,
        "data_freshness": {
            "dataset": bq.dataset,
            "latest_data_date": freshness.get("latest_data_date"),
            "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        },
        "campaign_ids": mentioned_campaigns,
        "source_tables": sorted(set(source_tables)),
        "tool_calls": result.tool_calls,
        "usage": {
            "prompt_tokens": result.prompt_tokens,
            "output_tokens": result.output_tokens,
            "total_tokens": result.total_tokens,
            "latency_ms": result.latency_ms,
        },
        "limitations": [
            "Metrics reflect UTC BigQuery warehouse snapshots; recent 7-day attribution windows may still be maturing.",
            "All recommended actions are read-only in v1 and require explicit human approval before execution.",
        ],
        "status": result.status,
    }


async def stream_analyst_chat(
    *,
    message: str,
    user_id: str,
    session_id: str,
    reasoning_level: ReasoningLevel = "MEDIUM",
) -> AsyncGenerator[dict[str, Any], None]:
    """Stream real-time processing steps, tool call telemetry, and incremental Gemini 4 Hydrogen text deltas."""
    bq = get_bigquery_service()
    yield {
        "type": "status",
        "step_id": "freshness",
        "phase": "freshness",
        "label": f"Connecting to BigQuery dataset `{bq.dataset}`…",
        "elapsed_ms": 0,
    }
    freshness = await asyncio.to_thread(bq.health_check)
    latest_date = freshness.get("latest_data_date") or "live"
    yield {
        "type": "status",
        "step_id": "freshness",
        "phase": "freshness",
        "done": True,
        "label": f"BigQuery connected · Freshness verified ({latest_date})",
        "elapsed_ms": 120,
    }

    orchestrator = create_orchestrator_agent(reasoning_level=reasoning_level)
    final_result: AgentRunResult | None = None

    async for ev in stream_adk2_agent(
        orchestrator,
        prompt=message,
        user_id=user_id,
        session_id=session_id,
        workflow_id=f"CHAT-{session_id[:12]}",
        reasoning_level=reasoning_level,
        max_tool_calls=10,
        timeout_seconds=95.0,
        persist_audit=True,
    ):
        if ev.get("type") == "agent_complete":
            final_result = ev["result"]
        else:
            yield ev

    if final_result is None:
        yield {"type": "error", "detail": "Unable to produce an analytical response at this time."}
        return

    mentioned_campaigns = sorted(set(_CAMPAIGN_ID_RE.findall(final_result.text)))
    tools_used = [t["tool"] for t in final_result.tool_calls]
    source_tables = [f"{bq.dataset}.fact_campaign_daily", f"{bq.dataset}.vw_campaign_performance"]
    if any(t in tools_used for t in ("investigate_campaign_root_cause", "detect_statistical_anomalies")):
        source_tables.extend([
            f"{bq.dataset}.fact_user_acquisition",
            f"{bq.dataset}.fact_user_purchases",
            f"{bq.dataset}.fact_user_retention",
        ])

    yield {
        "type": "done",
        "session_id": session_id,
        "execution_id": final_result.execution_id,
        "trace_id": final_result.trace_id,
        "answer": final_result.text or "Unable to produce an analytical response at this time.",
        "model_identifier": final_result.model_identifier,
        "reasoning_level": final_result.reasoning_level,
        "data_freshness": {
            "dataset": bq.dataset,
            "latest_data_date": freshness.get("latest_data_date"),
            "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        },
        "campaign_ids": mentioned_campaigns,
        "source_tables": sorted(set(source_tables)),
        "tool_calls": final_result.tool_calls,
        "usage": {
            "prompt_tokens": final_result.prompt_tokens,
            "output_tokens": final_result.output_tokens,
            "total_tokens": final_result.total_tokens,
            "latency_ms": final_result.latency_ms,
        },
        "limitations": [
            "Metrics reflect UTC BigQuery warehouse snapshots; recent 7-day attribution windows may still be maturing.",
            "All recommended actions are read-only in v1 and require explicit human approval before execution.",
        ],
        "status": final_result.status,
    }
