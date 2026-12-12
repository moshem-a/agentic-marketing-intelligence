"use client";

import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { bffFetch, fmtCurrency, fmtNumber, fmtPct } from "@/lib/api";

interface Props {
  dataset: string;
  onSelectCampaign: (campaignId: string) => void;
}

interface SummaryData {
  spend: number;
  installs: number;
  attributed_revenue: number;
  actual_cohort_iap_revenue: number;
  roas: number;
  cpi: number;
  modeled_ltv_90d: number;
  contribution_profit: number;
  contribution_margin: number;
  d1_retention: number;
  d7_retention: number;
  d30_retention: number;
  payback_period_days: number;
  active_campaigns: number;
  time_period?: { start_date: string; end_date: string; days: number };
}

interface TrendRow {
  date: string;
  spend: number;
  attributed_revenue: number;
  roas: number;
  cpi: number;
  installs: number;
}

interface DimRow {
  id: string;
  name: string;
  segment: string;
  campaigns: number;
  spend: number;
  attributed_revenue: number;
  installs: number;
  cpi: number;
  roas: number;
  contribution_profit: number;
}

interface PredictiveData {
  models?: {
    ltv_predictor?: { cv_mae_usd: number; cv_r2: number; algorithm: string };
    campaign_success_classifier?: { accuracy: number };
    time_series_forecaster?: {
      backtest_roas_mape: number;
      backtest_cpi_mape: number;
      forecast: Array<{ date: string; forecast_roas: number; forecast_cpi: number }>;
    };
  };
  budget_allocation_plan?: {
    incremental_budget_usd: number;
    total_expected_incremental_revenue_usd: number;
    total_expected_incremental_profit_usd: number;
    allocations: Array<{
      campaign_id: string;
      game_name: string;
      platform_name: string;
      country_code: string;
      current_roas: number;
      allocated_budget_usd: number;
      expected_incremental_profit_usd: number;
    }>;
  };
}

export function DashboardView({ dataset, onSelectCampaign }: Props) {
  const [days, setDays] = useState(90);
  const [summary, setSummary] = useState<SummaryData | null>(null);
  const [trends, setTrends] = useState<TrendRow[]>([]);
  const [breakdowns, setBreakdowns] = useState<{ games: DimRow[]; platforms: DimRow[]; countries: DimRow[] }>({
    games: [],
    platforms: [],
    countries: [],
  });
  const [predictive, setPredictive] = useState<PredictiveData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    Promise.all([
      bffFetch<SummaryData>(`dashboard/summary?days=${days}&dataset=${dataset}`),
      bffFetch<{ trends: TrendRow[] }>(`dashboard/trends?days=${days}&dataset=${dataset}`),
      bffFetch<{ games: DimRow[]; platforms: DimRow[]; countries: DimRow[] }>(
        `dashboard/breakdowns?days=${days}&dataset=${dataset}`
      ),
      bffFetch<PredictiveData>(`predictive/summary?incremental_budget_usd=20000&dataset=${dataset}`),
    ])
      .then(([s, t, b, p]) => {
        if (!active) return;
        setSummary(s);
        setTrends(t.trends || []);
        setBreakdowns({ games: b.games || [], platforms: b.platforms || [], countries: b.countries || [] });
        setPredictive(p);
      })
      .catch((e: Error) => {
        if (active) setError(e.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [days, dataset]);

  if (loading) {
    return <div className="p-6 surface-card text-sm">Loading live BigQuery analytics from {dataset}…</div>;
  }
  if (error) {
    return <div className="p-6 surface-card text-sm text-red-500">Failed to load dashboard: {error}</div>;
  }
  if (!summary) return null;

  const kpis = [
    { label: "Total Ad Spend", value: fmtCurrency(summary.spend), sub: `${summary.active_campaigns} campaigns` },
    { label: "Total Installs", value: fmtNumber(summary.installs), sub: `Avg CPI ${fmtCurrency(summary.cpi)}` },
    { label: "Platform Attributed Rev", value: fmtCurrency(summary.attributed_revenue), sub: `Cohort IAP: ${fmtCurrency(summary.actual_cohort_iap_revenue)}` },
    { label: "Blended ROAS", value: `${summary.roas.toFixed(2)}x`, sub: `Payback ${summary.payback_period_days}d` },
    { label: "Modeled 90d LTV", value: fmtCurrency(summary.modeled_ltv_90d), sub: `D1 ${fmtPct(summary.d1_retention)} / D7 ${fmtPct(summary.d7_retention)} / D30 ${fmtPct(summary.d30_retention)}` },
    {
      label: "Contribution Profit",
      value: fmtCurrency(summary.contribution_profit),
      sub: `Margin ${fmtPct(summary.contribution_margin)} (net of 30% store fee)`,
      tone: summary.contribution_profit >= 0 ? "text-emerald-500" : "text-red-500",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">Executive Marketing Dashboard</h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
            BigQuery Source: <code>{dataset}</code> · Window: {summary.time_period?.start_date} to {summary.time_period?.end_date} (UTC, USD)
          </p>
        </div>
        <div className="flex items-center gap-2">
          {[30, 60, 90, 180].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDays(d)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer border ${
                days === d ? "bg-blue-600 text-white border-blue-600" : ""
              }`}
              style={days === d ? undefined : { borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}
            >
              {d}d
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {kpis.map((k) => (
          <div key={k.label} className="surface-card p-4">
            <div className="text-xs font-medium uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>
              {k.label}
            </div>
            <div className={`text-2xl font-bold mt-1 ${k.tone || ""}`}>{k.value}</div>
            <div className="text-xs mt-1" style={{ color: "var(--text-muted)" }}>
              {k.sub}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="surface-card p-4">
          <h3 className="text-sm font-semibold mb-3">Daily Spend vs. Attributed Revenue Trend</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={24} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="attributed_revenue" name="Attributed Rev ($)" stroke="#10b981" fill="#10b981" fillOpacity={0.2} />
                <Area type="monotone" dataKey="spend" name="Spend ($)" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card p-4">
          <h3 className="text-sm font-semibold mb-3">Platform Comparison (Spend vs. Revenue)</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={breakdowns.platforms}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} interval={0} angle={-18} textAnchor="end" height={56} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="spend" name="Spend ($)" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                <Bar dataKey="attributed_revenue" name="Attributed Rev ($)" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="surface-card p-4">
          <h3 className="text-sm font-semibold mb-3">Game Portfolio Performance</h3>
          <div tabIndex={0} role="region" aria-label="Game performance table" className="table-wrapper">
            <table className="mi-table">
              <thead>
                <tr>
                  <th scope="col">Game</th>
                  <th scope="col">Category</th>
                  <th scope="col">Spend</th>
                  <th scope="col">CPI</th>
                  <th scope="col">ROAS</th>
                  <th scope="col">Profit</th>
                </tr>
              </thead>
              <tbody>
                {breakdowns.games.map((g) => (
                  <tr key={g.id}>
                    <th scope="row">{g.name}</th>
                    <td data-label="Category">{g.segment}</td>
                    <td data-label="Spend">{fmtCurrency(g.spend)}</td>
                    <td data-label="CPI">{fmtCurrency(g.cpi)}</td>
                    <td data-label="ROAS">{g.roas.toFixed(2)}x</td>
                    <td data-label="Profit" className={g.contribution_profit >= 0 ? "text-emerald-500 font-medium" : "text-red-500 font-medium"}>
                      {fmtCurrency(g.contribution_profit)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="surface-card p-4">
          <h3 className="text-sm font-semibold mb-3">Country Performance Breakdown</h3>
          <div tabIndex={0} role="region" aria-label="Country performance table" className="table-wrapper">
            <table className="mi-table">
              <thead>
                <tr>
                  <th scope="col">Country</th>
                  <th scope="col">Tier</th>
                  <th scope="col">Spend</th>
                  <th scope="col">CPI</th>
                  <th scope="col">ROAS</th>
                  <th scope="col">Profit</th>
                </tr>
              </thead>
              <tbody>
                {breakdowns.countries.map((c) => (
                  <tr key={c.id}>
                    <th scope="row">{c.name} ({c.id})</th>
                    <td data-label="Tier">{c.segment}</td>
                    <td data-label="Spend">{fmtCurrency(c.spend)}</td>
                    <td data-label="CPI">{fmtCurrency(c.cpi)}</td>
                    <td data-label="ROAS">{c.roas.toFixed(2)}x</td>
                    <td data-label="Profit" className={c.contribution_profit >= 0 ? "text-emerald-500 font-medium" : "text-red-500 font-medium"}>
                      {fmtCurrency(c.contribution_profit)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {predictive?.budget_allocation_plan && (
        <div className="surface-card p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div>
              <h3 className="text-sm font-semibold">Predictive Intelligence: Optimal $20,000 Incremental Budget Allocation (ML Model)</h3>
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                Ridge LTV CV R² = {predictive.models?.ltv_predictor?.cv_r2} (MAE ${predictive.models?.ltv_predictor?.cv_mae_usd}) ·
                14d Holdout ROAS MAPE = {fmtPct(predictive.models?.time_series_forecaster?.backtest_roas_mape)} ·
                Projected Incremental Profit: <strong className="text-emerald-500">{fmtCurrency(predictive.budget_allocation_plan.total_expected_incremental_profit_usd)}</strong>
              </p>
            </div>
          </div>
          <div tabIndex={0} role="region" aria-label="Optimal budget allocation table" className="table-wrapper">
            <table className="mi-table">
              <thead>
                <tr>
                  <th scope="col">Campaign</th>
                  <th scope="col">Game / Platform</th>
                  <th scope="col">Country</th>
                  <th scope="col">Current ROAS</th>
                  <th scope="col">Allocated ($)</th>
                  <th scope="col">Forecast Incremental Profit</th>
                </tr>
              </thead>
              <tbody>
                {predictive.budget_allocation_plan.allocations.slice(0, 8).map((a) => (
                  <tr key={a.campaign_id}>
                    <th scope="row">
                      <button
                        type="button"
                        onClick={() => onSelectCampaign(a.campaign_id)}
                        className="text-blue-500 hover:underline cursor-pointer"
                      >
                        {a.campaign_id}
                      </button>
                    </th>
                    <td data-label="Game / Platform">{a.game_name} · {a.platform_name}</td>
                    <td data-label="Country">{a.country_code}</td>
                    <td data-label="Current ROAS">{a.current_roas.toFixed(2)}x</td>
                    <td data-label="Allocated" className="font-semibold">{fmtCurrency(a.allocated_budget_usd)}</td>
                    <td data-label="Forecast Profit" className="text-emerald-500 font-medium">{fmtCurrency(a.expected_incremental_profit_usd)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
