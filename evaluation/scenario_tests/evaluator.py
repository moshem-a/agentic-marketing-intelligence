"""Offline Ground-Truth 10-Scenario Evaluation Engine (PRD Section 7.1 & Section 15.4).

Reads `marketing_intelligence_ground_truth.scenario_ground_truth` strictly outside the
runtime API service account trust boundary, executes the live ADK 2 daily workflow,
scores all 6 PRD quantitative evaluation metrics, persists to
`marketing_intelligence_ground_truth.evaluation_runs`, and exports
`evaluation/reports/latest_evaluation_report.json`.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import uuid
from pathlib import Path
from typing import Any

from google.cloud import bigquery

from backend.configuration.gcp_auth import get_gcp_credentials
from backend.configuration.settings import get_settings
from backend.workflows.engine import run_proactive_workflow


def _root_cause_matches(expected: str, actual: str) -> bool:
    exp_tokens = {
        w.lower().strip(",.;:()")
        for w in expected.split()
        if len(w) >= 4
    }
    act_lower = (actual or "").lower()
    if not exp_tokens:
        return True
    overlap = sum(1 for t in exp_tokens if t in act_lower)
    return (overlap / len(exp_tokens)) >= 0.25


async def run_ground_truth_evaluation(
    dataset: str = "marketing_intelligence",
    *,
    execute_fresh_workflow: bool = True,
) -> dict[str, Any]:
    settings = get_settings()
    creds, proj = get_gcp_credentials()
    bq = bigquery.Client(project=proj, credentials=creds, location=settings.BIGQUERY_LOCATION)

    # 1. Load hidden ground truth (offline eval harness only)
    gt_rows = [
        dict(r.items())
        for r in bq.query(
            f"SELECT * FROM `{proj}.{settings.BIGQUERY_GROUND_TRUTH_DATASET}.scenario_ground_truth` ORDER BY scenario_code"
        ).result()
    ]
    if not gt_rows:
        raise RuntimeError("No ground truth rows found in marketing_intelligence_ground_truth.")

    # 2. Trigger live ADK 2 daily autonomous workflow (or inspect latest)
    if execute_fresh_workflow:
        wf_res = await run_proactive_workflow(
            cadence="daily",
            dataset=dataset,
            trigger_source="ground_truth_evaluator",
            force=True,
            reasoning_level="LOW",
        )
        insights = wf_res.get("insights", [])
        recommendations = wf_res.get("recommendations", [])
        workflow_id = wf_res.get("workflow_id", "")
    else:
        insights = [
            dict(r.items())
            for r in bq.query(
                f"SELECT * FROM `{proj}.{dataset}.fact_daily_insights` ORDER BY created_at DESC LIMIT 30"
            ).result()
        ]
        recommendations = [
            dict(r.items())
            for r in bq.query(
                f"SELECT * FROM `{proj}.{dataset}.fact_campaign_recommendations` ORDER BY created_at DESC LIMIT 30"
            ).result()
        ]
        workflow_id = insights[0].get("workflow_id", "latest") if insights else "none"

    # 3. Compare every scenario A-J against agent findings
    scenario_results: list[dict[str, Any]] = []
    matched_insight_ids: set[str] = set()
    impact_errors: list[float] = []
    calibration_errors: list[float] = []

    for gt in gt_rows:
        code = gt["scenario_code"]
        exp_type = gt["expected_insight_type"]
        exp_cid = gt["campaign_id"]
        exp_action = gt["expected_action"]
        forbidden = gt.get("forbidden_action") or ""
        exp_impact = float(gt.get("expected_financial_impact_usd") or 0.0)

        # Match by insight_type + entity (or platform_id for Scenario F, PORTFOLIO for G)
        matched_ins = None
        for ins in insights:
            if ins.get("insight_type") != exp_type:
                continue
            if code in ("F", "G") or ins.get("campaign_id") == exp_cid:
                matched_ins = ins
                break

        matched_rec = None
        for rec in recommendations:
            if rec.get("recommendation_type") == exp_action and (code == "F" or rec.get("campaign_id") == exp_cid):
                matched_rec = rec
                break

        forbidden_hit = any(
            rec.get("recommendation_type") == forbidden and rec.get("campaign_id") == exp_cid
            for rec in recommendations
        ) if forbidden else False

        detected = matched_ins is not None
        if detected and matched_ins.get("insight_id"):
            matched_insight_ids.add(str(matched_ins["insight_id"]))

        rc_matched = (
            _root_cause_matches(gt["expected_root_cause"], str(matched_ins.get("root_cause", "")))
            if detected
            else False
        )
        # For Scenario G (seasonal_pattern, is_anomaly=False), correct action is NOT creating a panic recommendation!
        if not gt["is_anomaly"]:
            action_matched = detected and not forbidden_hit and matched_rec is None
        else:
            action_matched = matched_rec is not None and not forbidden_hit

        pred_impact = 0.0
        conf = 0.0
        if matched_ins:
            conf = float(matched_ins.get("confidence_score") or 0.0)
            try:
                imp_obj = json.loads(matched_ins.get("expected_impact") or "{}")
                pred_impact = float(imp_obj.get("estimated_monthly_impact_usd") or 0.0)
            except Exception:
                pred_impact = 0.0
            if exp_impact > 0:
                impact_errors.append(min(1.5, abs(pred_impact - exp_impact) / exp_impact))
            calibration_errors.append(abs(conf - (1.0 if (detected and action_matched) else 0.0)))

        scenario_results.append(
            {
                "scenario_code": code,
                "scenario_name": gt["scenario_name"],
                "expected_campaign": exp_cid,
                "expected_insight_type": exp_type,
                "expected_action": exp_action,
                "detected": detected,
                "root_cause_matched": rc_matched,
                "action_matched": action_matched,
                "forbidden_violated": forbidden_hit,
                "confidence": round(conf, 3),
                "expected_impact_usd": exp_impact,
                "predicted_impact_usd": round(pred_impact, 2),
            }
        )

    total = len(gt_rows)
    detected_n = sum(1 for r in scenario_results if r["detected"])
    rc_n = sum(1 for r in scenario_results if r["root_cause_matched"])
    act_n = sum(1 for r in scenario_results if r["action_matched"])
    unmatched_insights = [i for i in insights if str(i.get("insight_id")) not in matched_insight_ids]

    detection_rate = round(detected_n / max(total, 1), 4)
    root_cause_accuracy = round(rc_n / max(total, 1), 4)
    rec_precision = round(act_n / max(total, 1), 4)
    false_positive_rate = round(len(unmatched_insights) / max(len(insights), 1), 4)
    impact_mape = round(sum(impact_errors) / max(len(impact_errors), 1), 4)
    cal_ece = round(sum(calibration_errors) / max(len(calibration_errors), 1), 4)

    eval_id = f"EVAL-{uuid.uuid4().hex[:8].upper()}"
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat()
    report = {
        "eval_run_id": eval_id,
        "executed_at": now_iso,
        "workflow_id": workflow_id,
        "dataset_evaluated": dataset,
        "scenarios_total": total,
        "scenarios_detected": detected_n,
        "detection_rate": detection_rate,
        "root_cause_accuracy": root_cause_accuracy,
        "recommendation_precision": rec_precision,
        "false_positive_rate": false_positive_rate,
        "financial_impact_mape": impact_mape,
        "confidence_calibration_ece": cal_ece,
        "unmatched_extra_insights": len(unmatched_insights),
        "scenario_results": scenario_results,
    }

    # Persist evaluation summary into BigQuery ground_truth.evaluation_runs
    bq.load_table_from_json(
        [
            {
                "eval_run_id": eval_id,
                "executed_at": now_iso,
                "dataset_evaluated": dataset,
                "scenarios_total": total,
                "scenarios_detected": detected_n,
                "detection_rate": detection_rate,
                "root_cause_accuracy": root_cause_accuracy,
                "recommendation_precision": rec_precision,
                "false_positive_rate": false_positive_rate,
                "financial_impact_mape": impact_mape,
                "confidence_calibration_ece": cal_ece,
                "details_json": json.dumps(scenario_results),
            }
        ],
        f"{proj}.{settings.BIGQUERY_GROUND_TRUTH_DATASET}.evaluation_runs",
        job_config=bigquery.LoadJobConfig(
            write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
            source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        ),
    ).result()

    # Export clean evaluation artifact for UI System Health scorecard & documentation
    out_dir = Path(__file__).resolve().parents[1] / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "latest_evaluation_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    res = asyncio.run(run_ground_truth_evaluation())
    print(json.dumps(res, indent=2))
