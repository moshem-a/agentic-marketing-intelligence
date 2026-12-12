"use client";

import { useEffect, useState } from "react";
import { ExternalLink, FlaskConical, Globe } from "lucide-react";
import { AuthUser, bffFetch, isSafeHttpsUrl } from "@/lib/api";
import { MarkdownRenderer } from "./MarkdownRenderer";

interface ResearchBrief {
  brief_id: string;
  created_at: string;
  topic: string;
  category: string;
  summary: string;
  opportunities: string;
  sources: string;
  retrieval_date: string;
  internal_evidence_links: string;
  confidence_score: number;
}

interface ExperimentRow {
  experiment_id: string;
  campaign_id: string;
  hypothesis: string;
  control_group: string;
  treatment_group: string;
  start_date: string;
  end_date: string | null;
  success_metric: string;
  sample_size_required: number | null;
  actual_result: string | null;
  p_value: number | null;
  lift_pct: number | null;
  experiment_status: string;
}

function parseArray<T>(raw: string | undefined | null): T[] {
  if (!raw) return [];
  try {
    const v = JSON.parse(raw);
    return Array.isArray(v) ? (v as T[]) : [];
  } catch {
    return [];
  }
}

export function ResearchCenterView({
  dataset,
  user,
  onSelectCampaign,
}: {
  dataset: string;
  user: AuthUser;
  onSelectCampaign: (cid: string) => void;
}) {
  const [briefs, setBriefs] = useState<ResearchBrief[]>([]);
  const [topic, setTopic] = useState("");
  const [category, setCategory] = useState("creative_trends");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  async function load() {
    const d = await bffFetch<{ briefs: ResearchBrief[] }>(`research?dataset=${dataset}`);
    setBriefs(d.briefs || []);
  }

  useEffect(() => {
    load().catch((e: Error) => setError(e.message));
  }, [dataset]);

  async function runResearch(e: React.FormEvent) {
    e.preventDefault();
    if (!topic.trim() || running) return;
    setRunning(true);
    setError("");
    try {
      await bffFetch("research/run", {
        method: "POST",
        body: { topic: topic.trim(), category, reasoning_level: "MEDIUM" },
      });
      setTopic("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Research run failed");
    } finally {
      setRunning(false);
    }
  }

  const canRun = user.role === "analyst" || user.role === "admin";

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold flex items-center gap-2">
          <Globe className="w-5 h-5 text-blue-500" />
          Research Center (Agent 6 · Grounded External Intelligence)
        </h2>
        <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
          External industry sources and retrieval dates are strictly tagged &amp; separated from internal BigQuery evidence
        </p>
      </div>

      {canRun && (
        <form onSubmit={runResearch} className="surface-card p-4 flex flex-wrap gap-2.5 items-center">
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Research topic (e.g., TikTok Ads 2026 mobile gaming CPI auction shifts)…"
            maxLength={200}
            className="flex-1 min-w-[240px] px-3 py-2 rounded-lg border text-sm"
            style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
          />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="px-3 py-2 rounded-lg border text-xs"
            style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
          >
            <option value="creative_trends">Creative Trends</option>
            <option value="geographic_opportunities">Geographic Opportunities</option>
            <option value="platform_changes">Platform Changes</option>
            <option value="industry_trends">Industry Trends</option>
            <option value="audience_behavior">Audience Behavior</option>
          </select>
          <button
            type="submit"
            disabled={running || !topic.trim()}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-xs font-medium cursor-pointer"
          >
            {running ? "Researching via Gemini 4 Hydrogen…" : "Run Grounded Research"}
          </button>
        </form>
      )}

      {error && <div className="text-xs text-red-500">{error}</div>}

      <div className="space-y-3">
        {briefs.map((b) => {
          const sources = parseArray<{ title: string; url: string; retrieval_date: string }>(b.sources);
          const opps = parseArray<string>(b.opportunities);
          const links = parseArray<string>(b.internal_evidence_links);
          return (
            <div key={b.brief_id} className="surface-card p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs px-2 py-0.5 rounded-full bg-purple-600/20 text-purple-400 font-semibold">
                    EXTERNAL RESEARCH
                  </span>
                  <span className="text-sm font-bold">{b.topic}</span>
                </div>
                <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Retrieved: {b.retrieval_date} · Confidence {Math.round(b.confidence_score * 100)}%
                </span>
              </div>
              <MarkdownRenderer content={b.summary} onSelectCampaign={onSelectCampaign} />
              {opps.length > 0 && (
                <div className="text-xs">
                  <strong>Opportunities:</strong>
                  <ul className="list-disc pl-5 mt-1 space-y-0.5">
                    {opps.map((o, i) => (
                      <li key={i}>{o}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t text-xs" style={{ borderColor: "var(--border-subtle)" }}>
                <div className="flex flex-wrap gap-2">
                  <span style={{ color: "var(--text-muted)" }}>Sources:</span>
                  {sources.map((s, i) =>
                    isSafeHttpsUrl(s.url) ? (
                      <a
                        key={i}
                        href={s.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-blue-500 hover:underline inline-flex items-center gap-1"
                      >
                        {s.title} <ExternalLink className="w-3 h-3" />
                      </a>
                    ) : (
                      <span key={i}>{s.title}</span>
                    )
                  )}
                </div>
                {links.length > 0 && (
                  <div className="flex items-center gap-1.5">
                    <span style={{ color: "var(--text-muted)" }}>Internal links:</span>
                    {links.map((cid) => (
                      <button
                        key={cid}
                        type="button"
                        onClick={() => onSelectCampaign(cid)}
                        className="px-2 py-0.5 rounded bg-blue-600/15 text-blue-500 font-medium cursor-pointer"
                      >
                        {cid}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function ExperimentsCenterView({
  dataset,
  user,
  onSelectCampaign,
}: {
  dataset: string;
  user: AuthUser;
  onSelectCampaign: (cid: string) => void;
}) {
  const [experiments, setExperiments] = useState<ExperimentRow[]>([]);
  const [campaignId, setCampaignId] = useState("G005-C008");
  const [hypothesis, setHypothesis] = useState(
    "New playable creative G005-C008-CR5 increases D7 conversion rate by >=20% over control creatives."
  );
  const [controlGroup, setControlGroup] = useState("Existing Creatives CR1/CR2 (50% split)");
  const [treatmentGroup, setTreatmentGroup] = useState("New Creative G005-C008-CR5 (50% split)");
  const [baselineRate, setBaselineRate] = useState("0.04");
  const [liftTarget, setLiftTarget] = useState("0.20");
  const [banner, setBanner] = useState("");
  const [error, setError] = useState("");

  async function load() {
    const d = await bffFetch<{ experiments: ExperimentRow[] }>(`experiments?dataset=${dataset}`);
    setExperiments(d.experiments || []);
  }

  useEffect(() => {
    load().catch((e: Error) => setError(e.message));
  }, [dataset]);

  async function createExp(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBanner("");
    try {
      const res = await bffFetch<{ experiment: ExperimentRow; power_analysis: { sample_size_per_arm: number } }>(
        `experiments?dataset=${dataset}`,
        {
          method: "POST",
          body: {
            campaign_id: campaignId,
            hypothesis,
            control_group: controlGroup,
            treatment_group: treatmentGroup,
            success_metric: "d7_payer_cvr",
            baseline_rate: Number(baselineRate),
            minimum_detectable_lift: Number(liftTarget),
          },
        }
      );
      setBanner(
        `Created ${res.experiment.experiment_id} — Statistical power requires ${res.power_analysis.sample_size_per_arm.toLocaleString()} users/arm (α=0.05, power=80%).`
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create experiment");
    }
  }

  const canCreate = user.role === "analyst" || user.role === "admin";

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold flex items-center gap-2">
          <FlaskConical className="w-5 h-5 text-emerald-500" />
          Experiments &amp; Continuous Learning Center (Agent 8)
        </h2>
        <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
          Two-proportion power analysis, control vs. treatment tracking, p-value significance &amp; historical outcome learning
        </p>
      </div>

      {canCreate && (
        <form onSubmit={createExp} className="surface-card p-4 space-y-3 text-xs">
          <div className="font-semibold text-sm">Design New Controlled Experiment</div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-2.5">
            <input
              value={campaignId}
              onChange={(e) => setCampaignId(e.target.value)}
              placeholder="Campaign ID (e.g. G005-C008)"
              className="px-2.5 py-2 rounded-lg border"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            />
            <input
              value={controlGroup}
              onChange={(e) => setControlGroup(e.target.value)}
              placeholder="Control Group"
              className="px-2.5 py-2 rounded-lg border"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            />
            <input
              value={treatmentGroup}
              onChange={(e) => setTreatmentGroup(e.target.value)}
              placeholder="Treatment Group"
              className="px-2.5 py-2 rounded-lg border"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            />
            <div className="flex gap-2">
              <input
                type="number"
                step="0.01"
                value={baselineRate}
                onChange={(e) => setBaselineRate(e.target.value)}
                title="Baseline Conversion Rate"
                className="w-1/2 px-2 py-2 rounded-lg border"
                style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
              />
              <input
                type="number"
                step="0.05"
                value={liftTarget}
                onChange={(e) => setLiftTarget(e.target.value)}
                title="Min Detectable Lift"
                className="w-1/2 px-2 py-2 rounded-lg border"
                style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <input
              value={hypothesis}
              onChange={(e) => setHypothesis(e.target.value)}
              placeholder="Experiment hypothesis…"
              className="flex-1 min-w-[260px] px-2.5 py-2 rounded-lg border"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-medium cursor-pointer"
            >
              Compute Sample Size &amp; Launch
            </button>
          </div>
        </form>
      )}

      {banner && <div className="surface-card p-3 text-xs text-emerald-500">{banner}</div>}
      {error && <div className="text-xs text-red-500">{error}</div>}

      <div className="surface-card p-4">
        <div tabIndex={0} role="region" aria-label="Experiments table" className="table-wrapper">
          <table className="mi-table">
            <thead>
              <tr>
                <th scope="col">Experiment</th>
                <th scope="col">Campaign</th>
                <th scope="col">Hypothesis</th>
                <th scope="col">Arms</th>
                <th scope="col">Sample/Arm</th>
                <th scope="col">Lift / p-value</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {experiments.map((ex) => (
                <tr key={ex.experiment_id}>
                  <th scope="row">{ex.experiment_id}</th>
                  <td data-label="Campaign">
                    <button
                      type="button"
                      onClick={() => onSelectCampaign(ex.campaign_id)}
                      className="text-blue-500 hover:underline cursor-pointer"
                    >
                      {ex.campaign_id}
                    </button>
                  </td>
                  <td data-label="Hypothesis" className="max-w-xs whitespace-normal">{ex.hypothesis}</td>
                  <td data-label="Arms" className="max-w-xs whitespace-normal text-xs">
                    C: {ex.control_group} · T: {ex.treatment_group}
                  </td>
                  <td data-label="Sample/Arm">{ex.sample_size_required?.toLocaleString() || "—"}</td>
                  <td data-label="Lift / p">
                    {ex.lift_pct !== null ? `${ex.lift_pct >= 0 ? "+" : ""}${ex.lift_pct}%` : "—"} / {ex.p_value !== null ? `p=${ex.p_value}` : "pending"}
                  </td>
                  <td data-label="Status" className="capitalize font-medium">{ex.experiment_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
