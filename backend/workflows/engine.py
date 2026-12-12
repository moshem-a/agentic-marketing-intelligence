"""Proactive Autonomous Workflows built natively on Google ADK 2 `Workflow` Graph Engine.

Supports four idempotent cadences (hourly, daily, weekly, monthly):
  - Uses `google.adk.workflow.Workflow`, `FunctionNode`, `START`, `RetryConfig`, and `Runner`
    to orchestrate deterministic data quality, statistical anomaly scanning, root-cause
    investigations, Gemini 4 Hydrogen executive synthesis, predictive ML modeling,
    deterministic + governance validation (Agent 9), and read-only execution blueprints (Agent 10).
  - Idempotent per `(cadence, window_bucket)` unless `force=True` is explicitly requested.
  - Persists structured insights (`fact_daily_insights`), validated recommendations
    (`fact_campaign_recommendations`), and full agent execution traces (`fact_agent_executions`).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import time
import uuid
from typing import Any, Literal

from google.adk import Runner, Workflow
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import START, FunctionNode, RetryConfig
from google.cloud import bigquery
from google.genai import types

from backend.agents.execution import prepare_readonly_execution_plan
from backend.agents.validation import validate_recommendation_strict
from backend.analytics.anomalies import run_comprehensive_statistical_scan
from backend.analytics.experiments import calculate_required_sample_size
from backend.analytics.metrics import fetch_dimension_breakdown, fetch_portfolio_summary
from backend.analytics.predictive import train_and_evaluate_predictive_suite
from backend.configuration.settings import get_settings
from backend.services.bigquery_service import BigQueryService, get_bigquery_service
from backend.services.observability import get_current_trace_id, traced_span
from backend.services.vertex_client import ReasoningLevel, get_hydrogen_client
from backend.tools.marketing_tools import investigate_campaign_root_cause, validate_data_quality

logger = logging.getLogger(__name__)

Cadence = Literal["hourly", "daily", "weekly", "monthly"]

_ACTION_DESCRIPTIONS: dict[str, str] = {
    "creative_replacement": "Pause fatigued primary creative and launch A/B test with 2 fresh creative variations (e.g., interactive playable + new UGC hook).",
    "scale_budget": "Controlled +20% daily budget scale-up on high-LTV cohort while monitoring D7/D30 payback; DO NOT pause on CPI alone.",
    "pause_campaign": "Pause low-quality unprofitable campaign acquiring high-churn users and redirect budget to positive-margin cohorts.",
    "geo_strategy_optimization": "Decouple country targeting: expand budget on high-LTV Germany audience while reducing/re-testing underperforming France segment.",
    "budget_reallocation": "Reallocate 20-30% daily spend from saturated diminishing-returns campaign to budget-constrained high-marginal-ROAS campaign.",
    "platform_bidding_review": "Audit platform-wide auction/CPI shock across affected TikTok Ads campaigns; tighten tROAS/bid caps before blaming single creatives.",
    "attribution_audit": "Halt premature campaign pauses; audit MMP conversion postbacks and wait for 7-day attribution window maturity before bid changes.",
    "fraud_investigation": "Quarantine suspicious traffic sub-sources, block bot publishers with abnormal click-to-install ratios, and freeze budget scaling.",
    "launch_experiment": "Run a statistically powered controlled A/B experiment on promising new creative before any full-budget rollout.",
    "monitor_seasonal_baseline": "Retain normal seasonal weekend/promo baseline; do not trigger false-positive emergency pauses.",
}


def compute_window_bucket(cadence: Cadence, now_utc: dt.datetime | None = None) -> str:
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    if cadence == "hourly":
        return now.strftime("%Y-%m-%dT%H")
    if cadence == "daily":
        return now.strftime("%Y-%m-%d")
    if cadence == "weekly":
        iso = now.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return now.strftime("%Y-%m")


async def run_proactive_workflow(
    *,
    cadence: Cadence = "daily",
    dataset: str | None = None,
    trigger_source: str = "manual",
    force: bool = True,
    reasoning_level: ReasoningLevel = "MEDIUM",
) -> dict[str, Any]:
    """Execute an autonomous marketing intelligence workflow using Google ADK 2 `Workflow` DAG."""
    settings = get_settings()
    svc = get_bigquery_service(dataset)
    bucket = compute_window_bucket(cadence)
    wf_key = f"{cadence}:{bucket}:{svc.dataset}"
    wf_id = f"WF-{cadence.upper()}-{hashlib.sha256(wf_key.encode()).hexdigest()[:10].upper()}"
    trace_id = get_current_trace_id()
    t0 = time.perf_counter()

    # Idempotency check (skip duplicate scheduled runs in same window unless force=True)
    if not force:
        existing = svc.query_parameterized(
            "SELECT COUNT(*) AS cnt FROM `{{PROJECT_ID}}.{{DATASET}}.fact_daily_insights` WHERE workflow_id = @wf",
            params=[bigquery.ScalarQueryParameter("wf", "STRING", wf_id)],
        )
        if existing and int(existing[0].get("cnt", 0)) > 0:
            return {
                "workflow_id": wf_id,
                "cadence": cadence,
                "window_bucket": bucket,
                "dataset": svc.dataset,
                "status": "skipped_idempotent",
                "message": f"Workflow {wf_id} already executed for window {bucket}.",
            }

    # Shared mutable artifact bag populated across ADK 2 DAG FunctionNodes
    state_bag: dict[str, Any] = {
        "workflow_id": wf_id,
        "cadence": cadence,
        "dataset": svc.dataset,
        "data_quality": {},
        "portfolio": {},
        "scan": {},
        "investigations": [],
        "predictive": {},
        "insights_rows": [],
        "recommendation_rows": [],
        "execution_plans": [],
        "rejected_recommendations": [],
        "executive_brief": "",
        "llm_usage": {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0, "latency_ms": 0.0},
    }

    def step_1_data_and_portfolio() -> str:
        """ADK 2 Node 1 (Agent 1 & Agent 2): Data quality + deterministic portfolio KPIs."""
        t_n = time.perf_counter()
        dq = validate_data_quality()
        days_map = {"hourly": 7, "daily": 30, "weekly": 90, "monthly": 180}
        port = fetch_portfolio_summary(svc, days=days_map[cadence])
        state_bag["data_quality"] = dq
        state_bag["portfolio"] = port
        if cadence in ("weekly", "monthly"):
            state_bag["platform_breakdown"] = fetch_dimension_breakdown("platform", svc, days=days_map[cadence])
            state_bag["country_breakdown"] = fetch_dimension_breakdown("country", svc, days=days_map[cadence])
        svc.log_agent_execution(
            execution_id=f"EX-{uuid.uuid4().hex[:12].upper()}",
            workflow_id=wf_id,
            agent_id="data_intelligence_agent",
            input_references={"cadence": cadence, "dataset": svc.dataset},
            tool_calls=[{"tool": "validate_data_quality"}, {"tool": "fetch_portfolio_summary"}],
            output={"status": dq.get("status"), "spend": port.get("spend"), "roas": port.get("roas")},
            execution_status="completed",
            model_identifier="deterministic-sql-python",
            reasoning_level="LOW",
            prompt_tokens=0,
            output_tokens=0,
            total_tokens=0,
            latency_ms=round((time.perf_counter() - t_n) * 1000.0, 2),
            trace_id=trace_id,
        )
        return f"Data quality={dq.get('status')}, ROAS={port.get('roas')}"

    def step_2_anomaly_scan() -> str:
        """ADK 2 Node 2 (Agent 3): Deterministic statistical anomaly & opportunity scan."""
        t_n = time.perf_counter()
        scan = run_comprehensive_statistical_scan(svc)
        state_bag["scan"] = scan
        svc.log_agent_execution(
            execution_id=f"EX-{uuid.uuid4().hex[:12].upper()}",
            workflow_id=wf_id,
            agent_id="proactive_anomaly_detection_agent",
            input_references={"cadence": cadence},
            tool_calls=[{"tool": "run_comprehensive_statistical_scan"}],
            output={"findings_count": scan.get("findings_count"), "spiked_platforms": scan.get("spiked_platforms")},
            execution_status="completed",
            model_identifier="deterministic-statistics",
            reasoning_level="MEDIUM",
            prompt_tokens=0,
            output_tokens=0,
            total_tokens=0,
            latency_ms=round((time.perf_counter() - t_n) * 1000.0, 2),
            trace_id=trace_id,
        )
        return f"Detected {scan.get('findings_count', 0)} statistical findings."

    def step_3_root_cause_and_predictive() -> str:
        """ADK 2 Node 3 (Agent 4, Agent 7 & Agent 8): Deep root-cause checks + ML forecasts + experiment sizing."""
        t_n = time.perf_counter()
        findings = state_bag["scan"].get("findings", [])
        invs: list[dict[str, Any]] = []
        for f in findings:
            cid = f.get("campaign_id")
            if cid and cid != "PORTFOLIO":
                diag = investigate_campaign_root_cause(cid)
                invs.append({"campaign_id": cid, "insight_type": f["insight_type"], "diagnostic": diag})
            if f.get("insight_type") == "new_creative_experiment_opportunity":
                ev = f.get("evidence", {})
                f["evidence"]["experiment_power_plan"] = calculate_required_sample_size(
                    baseline_rate=max(0.01, float(ev.get("campaign_avg_ctr", 0.03))),
                    minimum_detectable_lift=0.20,
                )
        state_bag["investigations"] = invs
        if cadence in ("daily", "weekly", "monthly"):
            state_bag["predictive"] = train_and_evaluate_predictive_suite(svc, incremental_budget_usd=20_000.0)

        svc.log_agent_execution(
            execution_id=f"EX-{uuid.uuid4().hex[:12].upper()}",
            workflow_id=wf_id,
            agent_id="root_cause_investigation_agent",
            input_references={"campaigns_investigated": [x["campaign_id"] for x in invs]},
            tool_calls=[{"tool": "investigate_campaign_root_cause", "count": len(invs)}, {"tool": "train_and_evaluate_predictive_suite"}],
            output={"investigations_completed": len(invs), "predictive_trained": bool(state_bag["predictive"])},
            execution_status="completed",
            model_identifier="deterministic-ml-sql",
            reasoning_level="HIGH",
            prompt_tokens=0,
            output_tokens=0,
            total_tokens=0,
            latency_ms=round((time.perf_counter() - t_n) * 1000.0, 2),
            trace_id=trace_id,
        )
        return f"Completed {len(invs)} root-cause investigations."

    def step_4_optimize_validate_and_plan() -> str:
        """ADK 2 Node 4 (Agent 5, Agent 9 & Agent 10): Structured recommendations, governance validation & read-only plans."""
        t_n = time.perf_counter()
        findings = state_bag["scan"].get("findings", [])
        now_iso = dt.datetime.now(dt.timezone.utc).isoformat()
        exec_date = (dt.date.today() + dt.timedelta(days=1)).isoformat()

        attr_flagged_cids = {
            f["campaign_id"] for f in findings if f.get("insight_type") == "attribution_discrepancy"
        }
        fraud_flagged_cids = {
            f["campaign_id"] for f in findings if f.get("insight_type") == "traffic_fraud_alert"
        }
        inv_map = {x["campaign_id"]: x["diagnostic"].get("overview") for x in state_bag["investigations"]}

        insights_rows: list[dict[str, Any]] = []
        rec_rows: list[dict[str, Any]] = []
        plans: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []

        for idx, f in enumerate(findings, start=1):
            ins_id = f"INS-{wf_id[-6:]}-{idx:03d}"
            cid = str(f.get("campaign_id") or "PORTFOLIO")
            rec_type = str(f.get("recommended_action") or "monitor_seasonal_baseline")
            action_desc = _ACTION_DESCRIPTIONS.get(rec_type, f"Review {cid} and execute approved optimization.")

            insights_rows.append(
                {
                    "insight_id": ins_id,
                    "created_at": now_iso,
                    "insight_type": str(f["insight_type"]),
                    "severity": str(f["severity"]),
                    "game_id": str(f.get("game_id") or "ALL"),
                    "campaign_id": cid,
                    "description": str(f["description"]),
                    "evidence": json.dumps(f.get("evidence", {}), default=str),
                    "root_cause": str(f.get("root_cause", "")),
                    "recommended_action": action_desc,
                    "expected_impact": json.dumps(
                        {
                            "type": "forecast",
                            "estimated_monthly_impact_usd": float(f.get("expected_impact_usd", 0.0)),
                        }
                    ),
                    "confidence_score": float(f.get("confidence_score", 0.80)),
                    "investigation_status": "investigated",
                    "workflow_id": wf_id,
                    "cadence": cadence,
                }
            )

            # Skip creating a mutating recommendation for normal seasonal patterns (Scenario G!)
            if f["insight_type"] == "seasonal_pattern":
                continue

            rec_id = f"REC-{wf_id[-6:]}-{idx:03d}"
            risk = "high" if f["severity"] == "critical" else ("medium" if f["severity"] == "high" else "low")
            expected_impact_obj = {
                "type": "forecast",
                "estimated_monthly_impact_usd": float(f.get("expected_impact_usd", 0.0)),
                "recommended_execution_date": exec_date,
                "validation_method": "14-day controlled holdout / pre-post cohort reconciliation",
            }
            candidate = {
                "recommendation_id": rec_id,
                "campaign_id": cid,
                "type": rec_type,
                "severity": str(f["severity"]),
                "finding": str(f["description"]),
                "evidence": f.get("evidence", {}),
                "root_cause": str(f.get("root_cause", "")),
                "action": action_desc,
                "expected_impact": expected_impact_obj,
                "confidence": float(f.get("confidence_score", 0.80)),
                "risk": risk,
                "requires_approval": True,
            }

            # Agent 9: Strict Validation & Governance Gate
            verdict = validate_recommendation_strict(
                candidate,
                campaign_context=inv_map.get(cid),
                attribution_flagged=(cid in attr_flagged_cids),
                fraud_flagged=(cid in fraud_flagged_cids),
            )
            if not verdict.approved:
                rejected.append(verdict.model_dump())
                continue

            # Agent 10: Read-Only Execution Blueprint
            plan = prepare_readonly_execution_plan(
                recommendation_id=rec_id,
                campaign_id=cid,
                recommendation_type=rec_type,
                action_description=action_desc,
            )
            plans.append(plan.model_dump())

            rec_rows.append(
                {
                    "recommendation_id": rec_id,
                    "campaign_id": cid,
                    "created_at": now_iso,
                    "recommendation_type": rec_type,
                    "severity": candidate["severity"],
                    "finding": candidate["finding"],
                    "evidence": json.dumps(candidate["evidence"], default=str),
                    "root_cause": candidate["root_cause"],
                    "action": candidate["action"],
                    "expected_impact": json.dumps(expected_impact_obj, default=str),
                    "confidence_score": candidate["confidence"],
                    "risk": candidate["risk"],
                    "requires_approval": True,
                    "validation_status": "approved_by_validator",
                    "validation_notes": "; ".join(verdict.reasons),
                    "status": "pending",
                    "actual_outcome": None,
                    "decided_by": None,
                    "decided_at": None,
                    "idempotency_key": plan.idempotency_key,
                }
            )

        state_bag["insights_rows"] = insights_rows
        state_bag["recommendation_rows"] = rec_rows
        state_bag["execution_plans"] = plans
        state_bag["rejected_recommendations"] = rejected

        svc.log_agent_execution(
            execution_id=f"EX-{uuid.uuid4().hex[:12].upper()}",
            workflow_id=wf_id,
            agent_id="validation_governance_agent",
            input_references={"candidates": len(rec_rows) + len(rejected)},
            tool_calls=[{"tool": "validate_recommendation_strict"}, {"tool": "prepare_readonly_execution_plan"}],
            output={"approved": len(rec_rows), "rejected": len(rejected), "plans": len(plans)},
            execution_status="completed",
            model_identifier="deterministic-governance-gate",
            reasoning_level="HIGH",
            prompt_tokens=0,
            output_tokens=0,
            total_tokens=0,
            latency_ms=round((time.perf_counter() - t_n) * 1000.0, 2),
            trace_id=trace_id,
        )
        return f"Generated {len(insights_rows)} insights and {len(rec_rows)} validated recommendations."

    async def step_5_hydrogen_executive_synthesis_and_persist() -> str:
        """ADK 2 Node 5 (Gemini 4 Hydrogen Orchestrator): Synthesize executive briefing and persist to BigQuery."""
        hydrogen = get_hydrogen_client()
        summary_payload = {
            "cadence": cadence,
            "portfolio_kpis": {
                "spend": state_bag["portfolio"].get("spend"),
                "attributed_revenue": state_bag["portfolio"].get("attributed_revenue"),
                "roas": state_bag["portfolio"].get("roas"),
                "cpi": state_bag["portfolio"].get("cpi"),
                "contribution_profit": state_bag["portfolio"].get("contribution_profit"),
                "time_period": state_bag["portfolio"].get("time_period"),
            },
            "validated_findings": [
                {
                    "campaign_id": r["campaign_id"],
                    "type": r["insight_type"],
                    "severity": r["severity"],
                    "description": r["description"],
                    "root_cause": r["root_cause"],
                    "action": r["recommended_action"],
                }
                for r in state_bag["insights_rows"]
            ],
        }
        try:
            resp = await hydrogen.generate_text(
                system_instruction=(
                    "You are the Chief Marketing Intelligence Orchestrator (Gemini 4 Hydrogen). "
                    "Produce a concise executive briefing strictly from the verified JSON findings below. "
                    "Never invent numbers. Separate Observed Facts, Predictions, and Recommended Actions."
                ),
                user_content=f"Synthesize the {cadence} proactive marketing intelligence report:\n{json.dumps(summary_payload, default=str)}",
                reasoning_level=reasoning_level,
                temperature=0.15,
            )
            state_bag["executive_brief"] = resp.text
            state_bag["llm_usage"] = {
                "prompt_tokens": resp.prompt_tokens,
                "output_tokens": resp.output_tokens,
                "total_tokens": resp.total_tokens,
                "latency_ms": resp.latency_ms,
            }
            svc.log_agent_execution(
                execution_id=f"EX-{uuid.uuid4().hex[:12].upper()}",
                workflow_id=wf_id,
                agent_id="marketing_intelligence_orchestrator",
                input_references={"cadence": cadence, "findings": len(state_bag["insights_rows"])},
                tool_calls=[{"tool": "gemini_4_hydrogen_executive_synthesis"}],
                output={"brief_preview": resp.text[:1500]},
                execution_status="completed",
                model_identifier=resp.model_id,
                reasoning_level=reasoning_level,
                prompt_tokens=resp.prompt_tokens,
                output_tokens=resp.output_tokens,
                total_tokens=resp.total_tokens,
                latency_ms=resp.latency_ms,
                trace_id=trace_id,
            )
        except Exception as exc:
            state_bag["executive_brief"] = (
                f"Deterministic {cadence} report completed with {len(state_bag['insights_rows'])} insights "
                f"(LLM synthesis fallback: {type(exc).__name__})."
            )

        # Persist insights and recommendations into BigQuery
        if state_bag["insights_rows"]:
            svc.insert_rows_json("fact_daily_insights", state_bag["insights_rows"])
        if state_bag["recommendation_rows"]:
            svc.insert_rows_json("fact_campaign_recommendations", state_bag["recommendation_rows"])
        return "Persisted insights, validated recommendations, and executive brief."

    # Build and execute native Google ADK 2 DAG `Workflow`
    n1 = FunctionNode(name="data_quality_and_kpis", func=step_1_data_and_portfolio, retry_config=RetryConfig(max_attempts=2))
    n2 = FunctionNode(name="statistical_anomaly_scan", func=step_2_anomaly_scan, retry_config=RetryConfig(max_attempts=2))
    n3 = FunctionNode(name="root_cause_and_predictive", func=step_3_root_cause_and_predictive, retry_config=RetryConfig(max_attempts=2))
    n4 = FunctionNode(name="optimize_validate_plan", func=step_4_optimize_validate_and_plan, retry_config=RetryConfig(max_attempts=2))
    n5 = FunctionNode(name="hydrogen_synthesis_and_persist", func=step_5_hydrogen_executive_synthesis_and_persist, retry_config=RetryConfig(max_attempts=2))

    adk2_workflow = Workflow(
        name=f"proactive_{cadence}_workflow",
        description=f"Google ADK 2 DAG workflow for {cadence} autonomous marketing intelligence.",
        edges=[
            (START, n1),
            (n1, n2),
            (n2, n3),
            (n3, n4),
            (n4, n5),
        ],
    )

    runner = Runner(
        app_name="marketing_intelligence_workflows_adk2",
        node=adk2_workflow,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )

    with traced_span(
        f"adk2.workflow.{cadence}",
        {"workflow_id": wf_id, "cadence": cadence, "trigger_source": trigger_source},
    ):
        trigger_msg = types.Content(
            role="user",
            parts=[types.Part.from_text(text=f"Execute {cadence} autonomous workflow for {svc.dataset}")],
        )
        async for _ in runner.run_async(
            user_id=trigger_source,
            session_id=wf_id,
            new_message=trigger_msg,
        ):
            pass

    elapsed_s = round(time.perf_counter() - t0, 2)
    return {
        "workflow_id": wf_id,
        "framework": "Google ADK 2 Workflow DAG",
        "cadence": cadence,
        "window_bucket": bucket,
        "dataset": svc.dataset,
        "trigger_source": trigger_source,
        "status": "completed",
        "duration_seconds": elapsed_s,
        "insights_generated": len(state_bag["insights_rows"]),
        "recommendations_generated": len(state_bag["recommendation_rows"]),
        "recommendations_rejected_by_validator": len(state_bag["rejected_recommendations"]),
        "execution_plans_prepared": len(state_bag["execution_plans"]),
        "executive_brief": state_bag["executive_brief"],
        "llm_usage": state_bag["llm_usage"],
        "insights": state_bag["insights_rows"],
        "recommendations": state_bag["recommendation_rows"],
        "trace_id": trace_id,
    }
