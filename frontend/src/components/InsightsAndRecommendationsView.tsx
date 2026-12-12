"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Play, ShieldAlert, XCircle } from "lucide-react";
import { AuthUser, bffFetch, fmtCurrency } from "@/lib/api";
import { ConfirmDialog } from "./ConfirmDialog";
import { MarkdownRenderer } from "./MarkdownRenderer";

interface InsightRow {
  insight_id: string;
  created_at: string;
  insight_type: string;
  severity: string;
  game_id: string;
  campaign_id: string;
  description: string;
  evidence: string;
  root_cause: string;
  recommended_action: string;
  expected_impact: string;
  confidence_score: number;
  investigation_status: string;
  cadence: string;
}

interface RecommendationRow {
  recommendation_id: string;
  campaign_id: string;
  created_at: string;
  recommendation_type: string;
  severity: string;
  finding: string;
  evidence: string;
  root_cause: string;
  action: string;
  expected_impact: string;
  confidence_score: number;
  risk: string;
  requires_approval: boolean;
  validation_status: string;
  validation_notes: string;
  status: string;
  actual_outcome: string | null;
  decided_by: string | null;
}

function severityBadge(sev: string): string {
  switch (sev) {
    case "critical":
      return "bg-red-600/20 text-red-500 border-red-600/40";
    case "high":
      return "bg-amber-500/20 text-amber-500 border-amber-500/40";
    case "medium":
      return "bg-blue-500/20 text-blue-500 border-blue-500/40";
    default:
      return "bg-emerald-500/15 text-emerald-500 border-emerald-500/30";
  }
}

function parseJsonSafe(raw: string | null | undefined): Record<string, unknown> {
  if (!raw) return {};
  try {
    return JSON.parse(raw) as Record<string, unknown>;
  } catch {
    return {};
  }
}

export function InsightsView({
  dataset,
  user,
  onSelectCampaign,
}: {
  dataset: string;
  user: AuthUser;
  onSelectCampaign: (cid: string) => void;
}) {
  const [insights, setInsights] = useState<InsightRow[]>([]);
  const [severity, setSeverity] = useState("");
  const [runningCadence, setRunningCadence] = useState<string | null>(null);
  const [brief, setBrief] = useState("");
  const [error, setError] = useState("");

  async function load() {
    const qs = new URLSearchParams({ dataset, limit: "60" });
    if (severity) qs.set("severity", severity);
    const d = await bffFetch<{ insights: InsightRow[] }>(`insights?${qs.toString()}`);
    setInsights(d.insights || []);
  }

  useEffect(() => {
    load().catch((e: Error) => setError(e.message));
  }, [dataset, severity]);

  async function triggerWorkflow(cadence: "hourly" | "daily" | "weekly" | "monthly") {
    setError("");
    setRunningCadence(cadence);
    try {
      const res = await bffFetch<{ executive_brief?: string; insights_generated?: number }>(
        `workflows/run/${cadence}`,
        {
          method: "POST",
          body: { dataset, trigger_source: "manual_ui", force: true, reasoning_level: "MEDIUM" },
        }
      );
      setBrief(res.executive_brief || `Completed ${cadence} workflow.`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Workflow trigger failed");
    } finally {
      setRunningCadence(null);
    }
  }

  const canTrigger = user.role === "analyst" || user.role === "admin";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-amber-500" />
            Proactive Insights &amp; Autonomous Workflows (Google ADK 2 DAG)
          </h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
            Automatically detected anomalies, root causes &amp; opportunities persisted in BigQuery <code>fact_daily_insights</code>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {(["hourly", "daily", "weekly", "monthly"] as const).map((cad) => (
            <button
              key={cad}
              type="button"
              disabled={!canTrigger || runningCadence !== null}
              onClick={() => triggerWorkflow(cad)}
              title={!canTrigger ? "Requires analyst or admin role" : `Run ${cad} ADK 2 workflow`}
              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-700 disabled:opacity-45 text-white flex items-center gap-1 cursor-pointer capitalize"
            >
              <Play className="w-3.5 h-3.5" />
              {runningCadence === cad ? `Running ${cad}…` : `Run ${cad}`}
            </button>
          ))}
        </div>
      </div>

      {brief && (
        <div className="surface-card p-4 border-l-4 border-l-blue-500">
          <div className="text-xs font-semibold uppercase text-blue-500 mb-1">
            Gemini 4 Hydrogen Executive Briefing
          </div>
          <MarkdownRenderer content={brief} onSelectCampaign={onSelectCampaign} />
        </div>
      )}

      {error && <div className="text-xs text-red-500">{error}</div>}

      <div className="flex items-center gap-2 text-xs">
        <span>Filter Severity:</span>
        {["", "critical", "high", "medium", "low"].map((s) => (
          <button
            key={s || "all"}
            type="button"
            onClick={() => setSeverity(s)}
            className={`px-2.5 py-1 rounded-lg border cursor-pointer capitalize ${
              severity === s ? "bg-blue-600 text-white border-blue-600" : ""
            }`}
            style={severity === s ? undefined : { borderColor: "var(--border-subtle)" }}
          >
            {s || "All"}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-3">
        {insights.length === 0 && (
          <div className="surface-card p-6 text-sm text-center" style={{ color: "var(--text-muted)" }}>
            No insights recorded yet. Click <strong>Run daily</strong> above to execute the autonomous ADK 2 pipeline.
          </div>
        )}
        {insights.map((ins) => {
          const imp = parseJsonSafe(ins.expected_impact);
          const ev = parseJsonSafe(ins.evidence);
          return (
            <div key={ins.insight_id} className="surface-card p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className={`text-xs px-2 py-0.5 rounded-full border font-semibold uppercase ${severityBadge(ins.severity)}`}>
                    {ins.severity}
                  </span>
                  <span className="text-xs font-mono font-semibold">{ins.insight_type}</span>
                  {ins.campaign_id && ins.campaign_id !== "PORTFOLIO" && (
                    <button
                      type="button"
                      onClick={() => onSelectCampaign(ins.campaign_id)}
                      className="text-xs px-2 py-0.5 rounded bg-blue-600/15 text-blue-500 font-medium hover:underline cursor-pointer"
                    >
                      {ins.campaign_id}
                    </button>
                  )}
                </div>
                <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Confidence {Math.round(ins.confidence_score * 100)}% · {ins.cadence || "daily"} · {ins.created_at?.slice(0, 19)}
                </span>
              </div>
              <p className="text-sm font-medium">{ins.description}</p>
              {ins.root_cause && (
                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                  <strong>Root Cause:</strong> {ins.root_cause}
                </p>
              )}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
                <span>
                  <strong>Suggested Action:</strong> {ins.recommended_action}
                </span>
                {typeof imp.estimated_monthly_impact_usd === "number" && imp.estimated_monthly_impact_usd > 0 && (
                  <span className="font-semibold text-emerald-500">
                    Forecast Impact: {fmtCurrency(imp.estimated_monthly_impact_usd)}/mo
                  </span>
                )}
              </div>
              {Object.keys(ev).length > 0 && (
                <div className="text-xs font-mono p-2 rounded overflow-x-auto" style={{ backgroundColor: "var(--bg-elevated)" }}>
                  Evidence: {JSON.stringify(ev)}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function RecommendationsView({
  dataset,
  user,
  onSelectCampaign,
}: {
  dataset: string;
  user: AuthUser;
  onSelectCampaign: (cid: string) => void;
}) {
  const [recs, setRecs] = useState<RecommendationRow[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [pendingDecision, setPendingDecision] = useState<{
    rec: RecommendationRow;
    decision: "approve" | "reject";
  } | null>(null);
  const [banner, setBanner] = useState("");
  const [error, setError] = useState("");

  async function load() {
    const qs = new URLSearchParams({ dataset, limit: "60" });
    if (statusFilter) qs.set("status", statusFilter);
    const d = await bffFetch<{ recommendations: RecommendationRow[] }>(`recommendations?${qs.toString()}`);
    setRecs(d.recommendations || []);
  }

  useEffect(() => {
    load().catch((e: Error) => setError(e.message));
  }, [dataset, statusFilter]);

  async function confirmDecision() {
    if (!pendingDecision) return;
    const { rec, decision } = pendingDecision;
    setPendingDecision(null);
    setError("");
    setBanner("");
    try {
      const res = await bffFetch<{
        status: string;
        execution_plan?: { plan_id: string; rollback_procedure: string } | null;
      }>(`recommendations/${rec.recommendation_id}/decision?dataset=${dataset}`, {
        method: "POST",
        body: {
          decision,
          notes: `Reviewed by ${user.email}`,
          idempotency_key: `ui-${rec.recommendation_id}-${decision}`,
        },
      });
      setBanner(
        decision === "approve"
          ? `Approved ${rec.recommendation_id} (v1 read-only plan ${res.execution_plan?.plan_id || "recorded"}; zero external ad-platform mutation).`
          : `Rejected ${rec.recommendation_id} and logged decision to BigQuery audit trail.`
      );
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save decision");
    }
  }

  const canDecide = user.role === "analyst" || user.role === "admin";

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold">Recommendations Center (Human-in-the-Loop Governance)</h2>
        <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
          All recommendations pass Agent 9 Deterministic + Governance Validation · v1 enforces explicit human approval and read-only ad-platform plans
        </p>
      </div>

      {banner && <div className="surface-card p-3 text-xs text-emerald-500 border-emerald-500/40">{banner}</div>}
      {error && <div className="text-xs text-red-500">{error}</div>}

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span>Status:</span>
        {["", "pending", "approved", "rejected", "executed"].map((st) => (
          <button
            key={st || "all"}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`px-2.5 py-1 rounded-lg border cursor-pointer capitalize ${
              statusFilter === st ? "bg-blue-600 text-white border-blue-600" : ""
            }`}
            style={statusFilter === st ? undefined : { borderColor: "var(--border-subtle)" }}
          >
            {st || "All"}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-3">
        {recs.map((r) => {
          const expImp = parseJsonSafe(r.expected_impact);
          const actual = parseJsonSafe(r.actual_outcome);
          return (
            <div key={r.recommendation_id} className="surface-card p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold">{r.recommendation_id}</span>
                  <span className={`text-xs px-2 py-0.5 rounded-full border font-semibold uppercase ${severityBadge(r.severity)}`}>
                    {r.severity}
                  </span>
                  <span className="text-xs px-2 py-0.5 rounded border capitalize" style={{ borderColor: "var(--border-subtle)" }}>
                    {r.recommendation_type}
                  </span>
                  <button
                    type="button"
                    onClick={() => onSelectCampaign(r.campaign_id)}
                    className="text-xs px-2 py-0.5 rounded bg-blue-600/15 text-blue-500 font-medium hover:underline cursor-pointer"
                  >
                    {r.campaign_id}
                  </button>
                </div>
                <span className="text-xs font-semibold uppercase px-2.5 py-0.5 rounded-full" style={{ backgroundColor: "var(--bg-elevated)" }}>
                  {r.status}
                </span>
              </div>

              <div className="text-sm font-medium">{r.finding}</div>
              <div className="text-xs" style={{ color: "var(--text-muted)" }}>
                <strong>Root Cause:</strong> {r.root_cause}
              </div>
              <div className="text-xs">
                <strong>Proposed Action:</strong> {r.action}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs pt-1" style={{ color: "var(--text-muted)" }}>
                <div className="flex flex-wrap gap-3">
                  <span>Confidence: <strong>{Math.round(r.confidence_score * 100)}%</strong></span>
                  <span>Risk: <strong className="uppercase">{r.risk}</strong></span>
                  <span>Validator: <strong className="text-emerald-500">{r.validation_status}</strong></span>
                  {typeof expImp.estimated_monthly_impact_usd === "number" && (
                    <span>Forecast Impact: <strong className="text-emerald-500">{fmtCurrency(expImp.estimated_monthly_impact_usd)}/mo</strong></span>
                  )}
                  {typeof actual.measured_profit_delta_usd === "number" && (
                    <span>Measured Outcome: <strong className="text-blue-500">{fmtCurrency(actual.measured_profit_delta_usd)}</strong></span>
                  )}
                </div>

                {r.status === "pending" && canDecide && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setPendingDecision({ rec: r, decision: "approve" })}
                      className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-medium flex items-center gap-1 cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Approve Plan
                    </button>
                    <button
                      type="button"
                      onClick={() => setPendingDecision({ rec: r, decision: "reject" })}
                      className="px-3 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white font-medium flex items-center gap-1 cursor-pointer"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Reject
                    </button>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <ConfirmDialog
        open={pendingDecision !== null}
        title={
          pendingDecision?.decision === "approve"
            ? `Approve ${pendingDecision.rec.recommendation_id}?`
            : `Reject ${pendingDecision?.rec.recommendation_id}?`
        }
        description={
          pendingDecision?.decision === "approve"
            ? `This records explicit human approval for ${pendingDecision.rec.campaign_id} (${pendingDecision.rec.recommendation_type}) and prepares an idempotent v1 read-only execution & rollback plan. No live ad platform changes are pushed automatically.`
            : `This marks ${pendingDecision?.rec.recommendation_id} as rejected in BigQuery audit logs.`
        }
        confirmLabel={pendingDecision?.decision === "approve" ? "Confirm Approval" : "Confirm Rejection"}
        confirmTone={pendingDecision?.decision === "reject" ? "danger" : "primary"}
        onConfirm={confirmDecision}
        onCancel={() => setPendingDecision(null)}
      />
    </div>
  );
}
