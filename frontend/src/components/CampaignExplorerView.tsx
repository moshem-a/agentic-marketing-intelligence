"use client";

import { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { bffFetch, fmtCurrency, fmtNumber, fmtPct } from "@/lib/api";

interface Props {
  dataset: string;
  initialCampaignId?: string | null;
}

interface CampaignRow {
  campaign_id: string;
  campaign_name: string;
  game_id: string;
  game_name: string;
  platform_id: string;
  platform_name: string;
  country_code: string;
  status: string;
  spend: number;
  installs: number;
  cpi: number;
  ctr: number;
  roas: number;
  contribution_profit: number;
  d1_retention: number;
  d7_retention: number;
  d30_retention: number;
  actual_cohort_iap_revenue: number;
}

interface CampaignDetail {
  campaign_id: string;
  overview: CampaignRow;
  daily_series: Array<{ date: string; spend: number; roas: number; cpi: number; ctr: number }>;
  creatives: Array<{
    creative_id: string;
    creative_name: string;
    creative_type: string;
    age_days: number;
    installs: number;
    ctr: number;
    recent_14d_ctr: number;
    cpi: number;
    recent_14d_cpi: number;
    roas: number;
  }>;
  cohort_iap_reconciliation: Array<{ cohort_win: string; users: number; d5_iap_rev: number; d5_arpu: number }>;
}

export function CampaignExplorerView({ dataset, initialCampaignId }: Props) {
  const [campaigns, setCampaigns] = useState<CampaignRow[]>([]);
  const [search, setSearch] = useState("");
  const [gameId, setGameId] = useState("");
  const [platformId, setPlatformId] = useState("");
  const [profitability, setProfitability] = useState("");
  const [minRoas, setMinRoas] = useState("");
  const [maxCpi, setMaxCpi] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(initialCampaignId || null);
  const [detail, setDetail] = useState<CampaignDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (initialCampaignId) setSelectedId(initialCampaignId);
  }, [initialCampaignId]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const qs = new URLSearchParams({ dataset, limit: "100" });
    if (search.trim()) qs.set("search", search.trim());
    if (gameId) qs.set("game_id", gameId);
    if (platformId) qs.set("platform_id", platformId);
    if (profitability) qs.set("profitability", profitability);
    if (minRoas) qs.set("min_roas", minRoas);
    if (maxCpi) qs.set("max_cpi", maxCpi);

    bffFetch<{ campaigns: CampaignRow[] }>(`campaigns?${qs.toString()}`)
      .then((d) => {
        if (active) setCampaigns(d.campaigns || []);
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
  }, [dataset, search, gameId, platformId, profitability, minRoas, maxCpi]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    let active = true;
    bffFetch<CampaignDetail>(`campaigns/${selectedId}?dataset=${dataset}`)
      .then((d) => {
        if (active) setDetail(d);
      })
      .catch(() => {
        if (active) setDetail(null);
      });
    return () => {
      active = false;
    };
  }, [selectedId, dataset]);

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold">Campaign Explorer</h2>
        <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
          Filter across games, platforms, countries, ROAS, CPI &amp; profitability — click any campaign for deep creative &amp; cohort drill-down
        </p>
      </div>

      <div className="surface-card p-3.5 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search ID or name…"
          className="px-2.5 py-2 rounded-lg border"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
        />
        <select
          value={gameId}
          onChange={(e) => setGameId(e.target.value)}
          className="px-2.5 py-2 rounded-lg border"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
        >
          <option value="">All Games</option>
          <option value="G001">G001 Kingdom Clash</option>
          <option value="G002">G002 Puzzle Harbor</option>
          <option value="G003">G003 Dragon Arena</option>
          <option value="G004">G004 Merge Paradise</option>
          <option value="G005">G005 Space Raiders</option>
        </select>
        <select
          value={platformId}
          onChange={(e) => setPlatformId(e.target.value)}
          className="px-2.5 py-2 rounded-lg border"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
        >
          <option value="">All Platforms</option>
          <option value="P01">Meta Ads</option>
          <option value="P02">Google Ads</option>
          <option value="P03">TikTok Ads</option>
          <option value="P04">Unity Ads</option>
          <option value="P05">AppLovin</option>
          <option value="P06">Mintegral</option>
          <option value="P07">IronSource</option>
          <option value="P08">Organic</option>
        </select>
        <select
          value={profitability}
          onChange={(e) => setProfitability(e.target.value)}
          className="px-2.5 py-2 rounded-lg border"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
        >
          <option value="">All Profitability</option>
          <option value="profitable">Profitable (&gt; $0)</option>
          <option value="unprofitable">Unprofitable (&le; $0)</option>
        </select>
        <input
          type="number"
          step="0.1"
          min="0"
          value={minRoas}
          onChange={(e) => setMinRoas(e.target.value)}
          placeholder="Min ROAS (e.g. 1.2)"
          className="px-2.5 py-2 rounded-lg border"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
        />
        <input
          type="number"
          step="0.5"
          min="0"
          value={maxCpi}
          onChange={(e) => setMaxCpi(e.target.value)}
          placeholder="Max CPI ($)"
          className="px-2.5 py-2 rounded-lg border"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
        />
      </div>

      {error && <div className="text-xs text-red-500">{error}</div>}

      <div className="surface-card p-4">
        <div className="text-xs mb-2" style={{ color: "var(--text-muted)" }}>
          {loading ? "Querying BigQuery…" : `Showing ${campaigns.length} campaigns`}
        </div>
        <div tabIndex={0} role="region" aria-label="Campaign explorer table" className="table-wrapper">
          <table className="mi-table">
            <thead>
              <tr>
                <th scope="col">Campaign ID</th>
                <th scope="col">Game</th>
                <th scope="col">Platform</th>
                <th scope="col">Country</th>
                <th scope="col">Spend</th>
                <th scope="col">Installs</th>
                <th scope="col">CPI</th>
                <th scope="col">ROAS</th>
                <th scope="col">D7 / D30 Ret</th>
                <th scope="col">Profit</th>
              </tr>
            </thead>
            <tbody>
              {campaigns.map((c) => (
                <tr key={c.campaign_id} className={selectedId === c.campaign_id ? "bg-blue-600/10" : ""}>
                  <th scope="row">
                    <button
                      type="button"
                      onClick={() => setSelectedId(c.campaign_id)}
                      className="text-blue-500 hover:underline cursor-pointer"
                    >
                      {c.campaign_id}
                    </button>
                  </th>
                  <td data-label="Game">{c.game_name}</td>
                  <td data-label="Platform">{c.platform_name}</td>
                  <td data-label="Country">{c.country_code}</td>
                  <td data-label="Spend">{fmtCurrency(c.spend)}</td>
                  <td data-label="Installs">{fmtNumber(c.installs)}</td>
                  <td data-label="CPI">{fmtCurrency(c.cpi)}</td>
                  <td data-label="ROAS">{Number(c.roas).toFixed(2)}x</td>
                  <td data-label="D7/D30">{fmtPct(c.d7_retention)} / {fmtPct(c.d30_retention)}</td>
                  <td data-label="Profit" className={c.contribution_profit >= 0 ? "text-emerald-500 font-medium" : "text-red-500 font-medium"}>
                    {fmtCurrency(c.contribution_profit)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {detail && (
        <div className="surface-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold">
                Drill-Down: {detail.campaign_id} — {detail.overview.campaign_name}
              </h3>
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                CPI {fmtCurrency(detail.overview.cpi)} · ROAS {Number(detail.overview.roas).toFixed(2)}x ·
                D1/D7/D30: {fmtPct(detail.overview.d1_retention)} / {fmtPct(detail.overview.d7_retention)} / {fmtPct(detail.overview.d30_retention)} ·
                Actual Cohort IAP: {fmtCurrency(detail.overview.actual_cohort_iap_revenue)}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedId(null)}
              className="text-xs px-3 py-1.5 rounded-lg border cursor-pointer"
              style={{ borderColor: "var(--border-subtle)" }}
            >
              Close Drill-Down
            </button>
          </div>

          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={detail.daily_series}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} minTickGap={20} />
                <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line yAxisId="left" type="monotone" dataKey="roas" name="ROAS (x)" stroke="#10b981" dot={false} strokeWidth={2} />
                <Line yAxisId="right" type="monotone" dataKey="cpi" name="CPI ($)" stroke="#f59e0b" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div>
              <h4 className="text-xs font-semibold uppercase mb-2" style={{ color: "var(--text-muted)" }}>
                Creative Breakdown (Overall vs Recent 14d)
              </h4>
              <div tabIndex={0} role="region" aria-label="Campaign creatives" className="table-wrapper">
                <table className="mi-table">
                  <thead>
                    <tr>
                      <th scope="col">Creative</th>
                      <th scope="col">Age</th>
                      <th scope="col">Installs</th>
                      <th scope="col">CTR (14d)</th>
                      <th scope="col">CPI (14d)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.creatives.map((cr) => (
                      <tr key={cr.creative_id}>
                        <th scope="row">{cr.creative_id}</th>
                        <td data-label="Age">{cr.age_days}d</td>
                        <td data-label="Installs">{fmtNumber(cr.installs)}</td>
                        <td data-label="CTR">{fmtPct(cr.ctr, 2)} ({fmtPct(cr.recent_14d_ctr, 2)})</td>
                        <td data-label="CPI">{fmtCurrency(cr.cpi)} ({fmtCurrency(cr.recent_14d_cpi)})</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <h4 className="text-xs font-semibold uppercase mb-2" style={{ color: "var(--text-muted)" }}>
                Actual Cohort IAP Reconciliation (Attribution Check)
              </h4>
              <div tabIndex={0} role="region" aria-label="Cohort IAP reconciliation" className="table-wrapper">
                <table className="mi-table">
                  <thead>
                    <tr>
                      <th scope="col">Cohort Window</th>
                      <th scope="col">Acquired Users</th>
                      <th scope="col">D0-D5 Actual IAP</th>
                      <th scope="col">D5 ARPU</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.cohort_iap_reconciliation.map((row) => (
                      <tr key={row.cohort_win}>
                        <th scope="row">{row.cohort_win}</th>
                        <td data-label="Users">{fmtNumber(row.users)}</td>
                        <td data-label="Actual IAP">{fmtCurrency(row.d5_iap_rev)}</td>
                        <td data-label="D5 ARPU">{fmtCurrency(row.d5_arpu)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
