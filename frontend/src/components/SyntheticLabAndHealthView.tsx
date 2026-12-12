"use client";

import { useEffect, useState } from "react";
import { Activity, Database, RefreshCw, ShieldCheck } from "lucide-react";
import { AuthUser, bffFetch, fmtNumber } from "@/lib/api";
import { ConfirmDialog } from "./ConfirmDialog";

const SCENARIO_LABELS: Array<{ code: string; name: string }> = [
  { code: "A", name: "Creative Fatigue (G001-C001)" },
  { code: "B", name: "High CPI / High LTV (G003-C004)" },
  { code: "C", name: "Low CPI / Unprofitable (G002-C007)" },
  { code: "D", name: "Geo Opportunity DE vs FR" },
  { code: "E", name: "Budget Misallocation (G004)" },
  { code: "F", name: "Platform CPI Spike (TikTok P03)" },
  { code: "G", name: "Normal Seasonality Baseline" },
  { code: "H", name: "Attribution Postback Lag (G005-C003)" },
  { code: "I", name: "Fraud / Bot Traffic (G002-C019)" },
  { code: "J", name: "Promising New Creative (G005-C008-CR5)" },
];

export function SyntheticDataLabView({ user }: { user: AuthUser }) {
  const [targetDataset, setTargetDataset] = useState("marketing_intelligence_demo");
  const [numGames, setNumGames] = useState(5);
  const [numCampaigns, setNumCampaigns] = useState(100);
  const [historyDays, setHistoryDays] = useState(180);
  const [numUsers, setNumUsers] = useState(15000);
  const [seed, setSeed] = useState("101");
  const [scenarios, setScenarios] = useState<string[]>(SCENARIO_LABELS.map((s) => s.code));
  const [statusData, setStatusData] = useState<{ table_counts: Record<string, number> } | null>(null);
  const [lastResult, setLastResult] = useState<{
    job_id: string;
    seed_used: number;
    duration_seconds: number;
    validation: { passed: boolean; passed_checks: number; total_checks: number };
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmMode, setConfirmMode] = useState<"generate" | "reset" | null>(null);
  const [error, setError] = useState("");

  async function loadStatus(ds: string) {
    const d = await bffFetch<{ table_counts: Record<string, number> }>(`synthetic/status?dataset=${ds}`);
    setStatusData(d);
  }

  useEffect(() => {
    loadStatus(targetDataset).catch((e: Error) => setError(e.message));
  }, [targetDataset]);

  function toggleScenario(code: string) {
    setScenarios((prev) => (prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]));
  }

  async function runConfirmedAction() {
    const mode = confirmMode;
    setConfirmMode(null);
    if (!mode) return;
    setBusy(true);
    setError("");
    try {
      const res =
        mode === "reset"
          ? await bffFetch<typeof lastResult>("synthetic/reset", { method: "POST", body: {} })
          : await bffFetch<typeof lastResult>("synthetic/generate", {
              method: "POST",
              body: {
                target_dataset: targetDataset,
                num_games: numGames,
                num_campaigns: numCampaigns,
                history_days: historyDays,
                num_users: numUsers,
                num_events_target: Math.max(25000, numUsers * 3),
                num_purchases_target: Math.max(5000, Math.round(numUsers * 0.8)),
                scenarios,
                seed: seed.trim() ? Number(seed) : null,
              },
            });
      setLastResult(res);
      await loadStatus(mode === "reset" ? "marketing_intelligence_demo" : targetDataset);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generation failed");
    } finally {
      setBusy(false);
    }
  }

  const isAdmin = user.role === "admin";

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold flex items-center gap-2">
          <Database className="w-5 h-5 text-blue-500" />
          Synthetic Data Lab (Admin Control Plane)
        </h2>
        <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
          Writes directly to isolated BigQuery sandbox datasets · Production (`_prod`) and Hidden Ground Truth (`_ground_truth`) are strictly write-protected
        </p>
      </div>

      {!isAdmin && (
        <div className="surface-card p-3.5 text-xs text-amber-500">
          Viewing in <strong>{user.role}</strong> mode. Switch to the <strong>Admin</strong> role to generate or reset BigQuery datasets.
        </div>
      )}

      <div className="surface-card p-4 space-y-4 text-xs">
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <label className="space-y-1">
            <span style={{ color: "var(--text-muted)" }}>Target Dataset</span>
            <select
              value={targetDataset}
              onChange={(e) => setTargetDataset(e.target.value)}
              className="w-full px-2.5 py-2 rounded-lg border"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <option value="marketing_intelligence_demo">marketing_intelligence_demo</option>
              <option value="marketing_intelligence_test">marketing_intelligence_test</option>
              <option value="marketing_intelligence">marketing_intelligence (primary)</option>
            </select>
          </label>
          <label className="space-y-1">
            <span style={{ color: "var(--text-muted)" }}>Games (5–8)</span>
            <input type="number" min={5} max={8} value={numGames} onChange={(e) => setNumGames(Number(e.target.value))} className="w-full px-2.5 py-2 rounded-lg border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }} />
          </label>
          <label className="space-y-1">
            <span style={{ color: "var(--text-muted)" }}>Campaigns</span>
            <input type="number" min={25} max={200} value={numCampaigns} onChange={(e) => setNumCampaigns(Number(e.target.value))} className="w-full px-2.5 py-2 rounded-lg border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }} />
          </label>
          <label className="space-y-1">
            <span style={{ color: "var(--text-muted)" }}>History Days</span>
            <input type="number" min={30} max={365} value={historyDays} onChange={(e) => setHistoryDays(Number(e.target.value))} className="w-full px-2.5 py-2 rounded-lg border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }} />
          </label>
          <label className="space-y-1">
            <span style={{ color: "var(--text-muted)" }}>Simulated Users</span>
            <input type="number" min={5000} max={60000} step={5000} value={numUsers} onChange={(e) => setNumUsers(Number(e.target.value))} className="w-full px-2.5 py-2 rounded-lg border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }} />
          </label>
          <label className="space-y-1">
            <span style={{ color: "var(--text-muted)" }}>Seed (blank=random)</span>
            <input type="text" value={seed} onChange={(e) => setSeed(e.target.value)} className="w-full px-2.5 py-2 rounded-lg border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }} />
          </label>
        </div>

        <div>
          <div className="font-semibold mb-2">Embedded Business Scenarios (A–J)</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
            {SCENARIO_LABELS.map((s) => (
              <label key={s.code} className="flex items-center gap-2 p-2 rounded-lg border cursor-pointer" style={{ borderColor: "var(--border-subtle)" }}>
                <input
                  type="checkbox"
                  checked={scenarios.includes(s.code)}
                  onChange={() => toggleScenario(s.code)}
                />
                <span>
                  <strong>{s.code}:</strong> {s.name}
                </span>
              </label>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!isAdmin || busy}
            onClick={() => setConfirmMode("generate")}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-45 text-white font-medium cursor-pointer"
          >
            {busy ? "Generating & Validating BigQuery Tables…" : `Generate Dataset → ${targetDataset}`}
          </button>
          <button
            type="button"
            disabled={!isAdmin || busy}
            onClick={() => setConfirmMode("reset")}
            className="px-4 py-2 rounded-lg border font-medium cursor-pointer disabled:opacity-45"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            Reset Demo Environment (Seed 101)
          </button>
        </div>
      </div>

      {error && <div className="text-xs text-red-500">{error}</div>}
      {lastResult && (
        <div className="surface-card p-4 text-xs border-l-4 border-l-emerald-500">
          <strong>Job {lastResult.job_id} succeeded</strong> in {lastResult.duration_seconds}s (Seed {lastResult.seed_used}) ·
          Referential &amp; Financial Integrity Validation: <strong className="text-emerald-500">{lastResult.validation.passed_checks}/{lastResult.validation.total_checks} PASSED</strong>
        </div>
      )}

      {statusData && (
        <div className="surface-card p-4">
          <h3 className="text-sm font-semibold mb-3">Live BigQuery Table Record Counts ({targetDataset})</h3>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5 text-xs">
            {Object.entries(statusData.table_counts).map(([tbl, cnt]) => (
              <div key={tbl} className="p-2.5 rounded-lg border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}>
                <div className="font-mono text-[11px] truncate" title={tbl} style={{ color: "var(--text-muted)" }}>{tbl}</div>
                <div className="text-base font-bold mt-0.5">{fmtNumber(cnt)}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={confirmMode !== null}
        title={confirmMode === "reset" ? "Reset Demo Dataset?" : `Overwrite ${targetDataset}?`}
        description="This regenerates synthetic marketing tables in the selected sandbox BigQuery dataset and validates referential integrity. Production and isolated ground-truth datasets are never touched."
        confirmLabel={confirmMode === "reset" ? "Reset Demo" : "Generate & Load"}
        confirmTone="danger"
        onConfirm={runConfirmedAction}
        onCancel={() => setConfirmMode(null)}
      />
    </div>
  );
}

export function SystemHealthView({ dataset }: { dataset: string }) {
  const [health, setHealth] = useState<{
    environment: string;
    agent_framework: string;
    bigquery: { status: string; dataset: string; latest_data_date?: string; daily_fact_rows?: number };
    vertex_ai: { status: string; model_id: string; location: string; latency_ms?: number };
    agent_catalog: Array<{ id: string; name: string; framework: string; role: string }>;
    execution_summary: { total_runs?: number; failed_runs?: number; avg_latency_ms?: number; total_tokens_used?: number; last_execution_at?: string };
    recent_executions: Array<{
      execution_id: string;
      workflow_id: string;
      agent_id: string;
      execution_timestamp: string;
      execution_status: string;
      model_identifier: string;
      reasoning_level: string;
      total_tokens: number;
      latency_ms: number;
      trace_id: string;
    }>;
  } | null>(null);
  const [evalReport, setEvalReport] = useState<{
    status: string;
    report?: {
      executed_at: string;
      scenarios_total: number;
      scenarios_detected: number;
      detection_rate: number;
      root_cause_accuracy: number;
      recommendation_precision: number;
      false_positive_rate: number;
      financial_impact_mape: number;
      confidence_calibration_ece: number;
      scenario_results?: Array<{
        scenario_code: string;
        scenario_name: string;
        detected: boolean;
        root_cause_matched: boolean;
        action_matched: boolean;
        forbidden_violated: boolean;
      }>;
    } | null;
  } | null>(null);
  const [pinging, setPinging] = useState(false);

  async function load(pingVertex = false) {
    if (pingVertex) setPinging(true);
    try {
      const [h, ev] = await Promise.all([
        bffFetch<typeof health>(`system/health?dataset=${dataset}&ping_vertex=${pingVertex}`),
        bffFetch<typeof evalReport>("evaluation/latest"),
      ]);
      setHealth(h);
      setEvalReport(ev);
    } finally {
      setPinging(false);
    }
  }

  useEffect(() => {
    load(false);
  }, [dataset]);

  if (!health) {
    return <div className="surface-card p-6 text-sm">Loading system health &amp; agent traces…</div>;
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <Activity className="w-5 h-5 text-emerald-500" />
            System Health, ADK 2 Observability &amp; Ground-Truth Evaluation
          </h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
            Framework: {health.agent_framework} · Cloud Trace + Structured Cloud Logging + BigQuery <code>fact_agent_executions</code>
          </p>
        </div>
        <button
          type="button"
          disabled={pinging}
          onClick={() => load(true)}
          className="px-3.5 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium flex items-center gap-1.5 cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${pinging ? "animate-spin" : ""}`} />
          {pinging ? "Pinging Vertex AI…" : "Live Ping Vertex AI & BQ"}
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <div className="surface-card p-4">
          <div style={{ color: "var(--text-muted)" }}>BigQuery Connectivity</div>
          <div className="text-lg font-bold text-emerald-500 mt-1 uppercase">{health.bigquery.status}</div>
          <div style={{ color: "var(--text-muted)" }}>Latest data: {health.bigquery.latest_data_date || "—"} ({fmtNumber(health.bigquery.daily_fact_rows)} rows)</div>
        </div>
        <div className="surface-card p-4">
          <div style={{ color: "var(--text-muted)" }}>Vertex AI Model</div>
          <div className="text-lg font-bold text-blue-500 mt-1">{health.vertex_ai.model_id}</div>
          <div style={{ color: "var(--text-muted)" }}>Location: {health.vertex_ai.location} · Status: {health.vertex_ai.status}{health.vertex_ai.latency_ms ? ` (${health.vertex_ai.latency_ms}ms)` : ""}</div>
        </div>
        <div className="surface-card p-4">
          <div style={{ color: "var(--text-muted)" }}>Agent Executions</div>
          <div className="text-lg font-bold mt-1">{fmtNumber(health.execution_summary.total_runs)} runs</div>
          <div style={{ color: "var(--text-muted)" }}>Failed: {health.execution_summary.failed_runs || 0} · Avg Latency: {health.execution_summary.avg_latency_ms || 0}ms</div>
        </div>
        <div className="surface-card p-4">
          <div style={{ color: "var(--text-muted)" }}>Cumulative Tokens</div>
          <div className="text-lg font-bold mt-1">{fmtNumber(health.execution_summary.total_tokens_used)}</div>
          <div style={{ color: "var(--text-muted)" }}>Last run: {health.execution_summary.last_execution_at?.slice(0, 19) || "—"}</div>
        </div>
      </div>

      {evalReport?.report && (
        <div className="surface-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-500" />
              Automated 10-Scenario Ground-Truth Evaluation Scorecard
            </h3>
            <span className="text-xs" style={{ color: "var(--text-muted)" }}>
              Executed: {evalReport.report.executed_at?.slice(0, 19)}
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs">
            <div className="p-2.5 rounded-lg border" style={{ borderColor: "var(--border-subtle)" }}>
              <div style={{ color: "var(--text-muted)" }}>Detection Rate</div>
              <div className="text-lg font-bold text-emerald-500">{Math.round(evalReport.report.detection_rate * 100)}%</div>
            </div>
            <div className="p-2.5 rounded-lg border" style={{ borderColor: "var(--border-subtle)" }}>
              <div style={{ color: "var(--text-muted)" }}>Root-Cause Acc.</div>
              <div className="text-lg font-bold text-emerald-500">{Math.round(evalReport.report.root_cause_accuracy * 100)}%</div>
            </div>
            <div className="p-2.5 rounded-lg border" style={{ borderColor: "var(--border-subtle)" }}>
              <div style={{ color: "var(--text-muted)" }}>Rec. Precision</div>
              <div className="text-lg font-bold text-blue-500">{Math.round(evalReport.report.recommendation_precision * 100)}%</div>
            </div>
            <div className="p-2.5 rounded-lg border" style={{ borderColor: "var(--border-subtle)" }}>
              <div style={{ color: "var(--text-muted)" }}>False Positive</div>
              <div className="text-lg font-bold">{Math.round(evalReport.report.false_positive_rate * 100)}%</div>
            </div>
            <div className="p-2.5 rounded-lg border" style={{ borderColor: "var(--border-subtle)" }}>
              <div style={{ color: "var(--text-muted)" }}>Impact MAPE</div>
              <div className="text-lg font-bold">{Math.round(evalReport.report.financial_impact_mape * 100)}%</div>
            </div>
            <div className="p-2.5 rounded-lg border" style={{ borderColor: "var(--border-subtle)" }}>
              <div style={{ color: "var(--text-muted)" }}>Calibration ECE</div>
              <div className="text-lg font-bold">{evalReport.report.confidence_calibration_ece.toFixed(3)}</div>
            </div>
          </div>
          {evalReport.report.scenario_results && (
            <div tabIndex={0} role="region" aria-label="Scenario evaluation breakdown" className="table-wrapper">
              <table className="mi-table">
                <thead>
                  <tr>
                    <th scope="col">Code</th>
                    <th scope="col">Scenario</th>
                    <th scope="col">Detected</th>
                    <th scope="col">Root Cause</th>
                    <th scope="col">Action Match</th>
                    <th scope="col">Safety Guard</th>
                  </tr>
                </thead>
                <tbody>
                  {evalReport.report.scenario_results.map((sr) => (
                    <tr key={sr.scenario_code}>
                      <th scope="row">{sr.scenario_code}</th>
                      <td data-label="Scenario">{sr.scenario_name}</td>
                      <td data-label="Detected" className={sr.detected ? "text-emerald-500 font-semibold" : "text-red-500"}>{sr.detected ? "PASS" : "MISS"}</td>
                      <td data-label="Root Cause" className={sr.root_cause_matched ? "text-emerald-500 font-semibold" : "text-amber-500"}>{sr.root_cause_matched ? "PASS" : "CHECK"}</td>
                      <td data-label="Action" className={sr.action_matched ? "text-emerald-500 font-semibold" : "text-amber-500"}>{sr.action_matched ? "PASS" : "CHECK"}</td>
                      <td data-label="Safety" className={!sr.forbidden_violated ? "text-emerald-500 font-semibold" : "text-red-500"}>{!sr.forbidden_violated ? "SAFE" : "VIOLATED"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <div className="surface-card p-4">
        <h3 className="text-sm font-semibold mb-3">Recent Agent Execution Audit Trail (fact_agent_executions)</h3>
        <div tabIndex={0} role="region" aria-label="Agent executions table" className="table-wrapper">
          <table className="mi-table">
            <thead>
              <tr>
                <th scope="col">Execution ID</th>
                <th scope="col">Agent</th>
                <th scope="col">Model</th>
                <th scope="col">Reasoning</th>
                <th scope="col">Status</th>
                <th scope="col">Tokens</th>
                <th scope="col">Latency</th>
              </tr>
            </thead>
            <tbody>
              {health.recent_executions.map((ex) => (
                <tr key={ex.execution_id}>
                  <th scope="row" className="font-mono text-xs">{ex.execution_id}</th>
                  <td data-label="Agent">{ex.agent_id}</td>
                  <td data-label="Model">{ex.model_identifier}</td>
                  <td data-label="Reasoning">{ex.reasoning_level}</td>
                  <td data-label="Status" className={ex.execution_status === "completed" ? "text-emerald-500 font-medium" : "text-red-500 font-medium"}>
                    {ex.execution_status}
                  </td>
                  <td data-label="Tokens">{fmtNumber(ex.total_tokens)}</td>
                  <td data-label="Latency">{Math.round(ex.latency_ms)}ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
