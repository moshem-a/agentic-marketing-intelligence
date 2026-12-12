"use client";

import React from "react";
import { PresentationSlide } from "./slidesData";

interface DiagramProps {
  slideId: PresentationSlide["id"];
}

function SharedSvgDefs() {
  return (
    <defs>
      <marker id="arr-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#3b82f6" />
      </marker>
      <marker id="arr-purple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#8b5cf6" />
      </marker>
      <marker id="arr-emerald" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#10b981" />
      </marker>
      <marker id="arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b" />
      </marker>
      <marker id="arr-muted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
      </marker>
    </defs>
  );
}

function CoverDiagram() {
  const stats = [
    { value: "10 + 1", label: "Google ADK 2 Agents", sub: "Central Orchestrator + Specialists", color: "text-blue-500", ring: "border-blue-500/30 bg-blue-500/5" },
    { value: "10 / 10", label: "Hidden Scenarios Detected", sub: "100% Root-Cause · 0% False Positives", color: "text-emerald-500", ring: "border-emerald-500/30 bg-emerald-500/5" },
    { value: "50,000+", label: "Simulated Users · 180d", sub: "17 BigQuery Tables · 100 Campaigns", color: "text-purple-500", ring: "border-purple-500/30 bg-purple-500/5" },
    { value: "38 / 38", label: "Security & Regression Tests", sub: "Zero Static Keys · HITL Read-Only v1", color: "text-amber-500", ring: "border-amber-500/30 bg-amber-500/5" },
  ];

  const stages = [
    { x: 20, color: "#10b981", badge: "01", title: "BigQuery Warehouse", line1: "17 Tables · 2 Views · 4 Datasets", line2: "Single Source of Truth" },
    { x: 265, color: "#f59e0b", badge: "02", title: "Deterministic Engine", line1: "SQL + Python KPIs & ML", line2: "9 Statistical Detectors" },
    { x: 510, color: "#8b5cf6", badge: "03", title: "ADK 2 + Gemini 4", line1: "Orchestrator & Workflow DAG", line2: "LOW / MED / HIGH / XHIGH" },
    { x: 755, color: "#3b82f6", badge: "04", title: "Governed Executive UI", line1: "Next.js 16 BFF · Live SSE", line2: "Human-Approved Actions" },
  ];

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {stats.map((s) => (
          <div key={s.label} className={`rounded-xl border p-3.5 ${s.ring}`}>
            <div className={`text-2xl font-extrabold tracking-tight ${s.color}`}>{s.value}</div>
            <div className="text-xs font-semibold mt-1">{s.label}</div>
            <div className="text-[11px] mt-0.5" style={{ color: "var(--text-muted)" }}>{s.sub}</div>
          </div>
        ))}
      </div>

      <div className="rounded-xl border p-3" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}>
        <svg viewBox="0 0 980 150" className="w-full h-auto" role="img" aria-label="Four-stage platform architecture pipeline">
          <SharedSvgDefs />
          {stages.map((st, idx) => (
            <g key={st.badge}>
              <rect x={st.x} y={18} width={205} height={114} rx={12} fill="var(--bg-surface)" stroke={st.color} strokeWidth="1.8" />
              <rect x={st.x + 12} y={30} width={30} height={20} rx={6} fill={st.color} fillOpacity="0.16" />
              <text x={st.x + 27} y={44} textAnchor="middle" fontSize="11" fontWeight="700" fill={st.color}>{st.badge}</text>
              <text x={st.x + 102} y={70} textAnchor="middle" fontSize="13.5" fontWeight="700" fill="var(--text-primary)">{st.title}</text>
              <text x={st.x + 102} y={92} textAnchor="middle" fontSize="11" fill="var(--text-muted)">{st.line1}</text>
              <text x={st.x + 102} y={112} textAnchor="middle" fontSize="11" fontWeight="600" fill={st.color}>{st.line2}</text>
              {idx < stages.length - 1 && (
                <line x1={st.x + 207} y1={75} x2={st.x + 242} y2={75} stroke={st.color} strokeWidth="2.2" markerEnd={`url(#arr-${idx === 0 ? "emerald" : idx === 1 ? "amber" : "purple"})`} />
              )}
            </g>
          ))}
        </svg>
      </div>
    </div>
  );
}

function GcpArchitectureDiagram() {
  return (
    <div className="rounded-xl border p-3" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}>
      <svg viewBox="0 0 1060 450" className="w-full h-auto" role="img" aria-label="End-to-end Google Cloud architecture diagram">
        <SharedSvgDefs />
        <rect x="200" y="10" width="848" height="430" rx="16" fill="var(--bg-surface)" fillOpacity="0.45" stroke="var(--border-subtle)" strokeWidth="1.5" strokeDasharray="6 4" />
        <text x="218" y="32" fontSize="11.5" fontWeight="700" fill="var(--text-muted)">
          Google Cloud Project (&lt;GCP_PROJECT_ID&gt;) · Cloud Run (us-central1) · BigQuery (US) · Vertex AI (global)
        </text>

        <rect x="14" y="54" width="166" height="170" rx="12" fill="var(--bg-surface)" stroke="#3b82f6" strokeWidth="2" />
        <text x="97" y="80" textAnchor="middle" fontSize="13" fontWeight="700" fill="#3b82f6">Users &amp; Analysts</text>
        <text x="97" y="100" textAnchor="middle" fontSize="10.5" fill="var(--text-muted)">Admin · Analyst · Viewer</text>
        <rect x="28" y="114" width="138" height="28" rx="6" fill="#3b82f6" fillOpacity="0.1" />
        <text x="97" y="132" textAnchor="middle" fontSize="10.5" fontWeight="600" fill="var(--text-primary)">HTTPS + Nonce CSP</text>
        <rect x="28" y="148" width="138" height="28" rx="6" fill="#3b82f6" fillOpacity="0.1" />
        <text x="97" y="166" textAnchor="middle" fontSize="10.5" fontWeight="600" fill="var(--text-primary)">__Host- HttpOnly + CSRF</text>
        <text x="97" y="206" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Zero tokens in localStorage</text>
        <line x1="180" y1="138" x2="216" y2="138" stroke="#3b82f6" strokeWidth="2.2" markerEnd="url(#arr-blue)" />

        <rect x="220" y="54" width="215" height="170" rx="12" fill="var(--bg-surface)" stroke="#3b82f6" strokeWidth="2" />
        <rect x="232" y="64" width="191" height="22" rx="6" fill="#3b82f6" fillOpacity="0.14" />
        <text x="327" y="79" textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#3b82f6">Cloud Run: marketing-intel-web</text>
        <text x="327" y="106" textAnchor="middle" fontSize="13" fontWeight="700" fill="var(--text-primary)">Next.js 16 + React 19 BFF</text>
        <text x="327" y="126" textAnchor="middle" fontSize="10.5" fill="var(--text-muted)">9 UI Views · SSE Stream · /api/bff</text>
        <text x="327" y="145" textAnchor="middle" fontSize="10.5" fill="var(--text-muted)">Streaming 1 MB Cap · HSTS</text>
        <rect x="234" y="162" width="187" height="48" rx="8" fill="var(--bg-elevated)" stroke="var(--border-subtle)" />
        <text x="327" y="181" textAnchor="middle" fontSize="10" fontWeight="700" fill="#3b82f6">SA: marketing-intel-web-sa</text>
        <text x="327" y="198" textAnchor="middle" fontSize="9.5" fill="var(--text-muted)">Only roles/run.invoker (No BQ/AI)</text>

        <rect x="220" y="252" width="215" height="172" rx="12" fill="var(--bg-surface)" stroke="#f59e0b" strokeWidth="2" />
        <rect x="232" y="262" width="191" height="22" rx="6" fill="#f59e0b" fillOpacity="0.14" />
        <text x="327" y="277" textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#f59e0b">Cloud Scheduler + Pub/Sub</text>
        <text x="327" y="303" textAnchor="middle" fontSize="12.5" fontWeight="700" fill="var(--text-primary)">4 Proactive Cadence Jobs</text>
        <text x="327" y="323" textAnchor="middle" fontSize="10.5" fill="var(--text-muted)">Hourly · Daily · Weekly · Monthly</text>
        <text x="327" y="342" textAnchor="middle" fontSize="10.5" fill="var(--text-muted)">Topic: marketing-intel-workflows</text>
        <rect x="234" y="358" width="187" height="50" rx="8" fill="var(--bg-elevated)" stroke="var(--border-subtle)" />
        <text x="327" y="377" textAnchor="middle" fontSize="10" fontWeight="700" fill="#f59e0b">SA: marketing-intel-scheduler-sa</text>
        <text x="327" y="395" textAnchor="middle" fontSize="9.5" fill="var(--text-muted)">OIDC JWT → Authorization Bearer</text>

        <line x1="435" y1="138" x2="490" y2="165" stroke="#3b82f6" strokeWidth="2.2" markerEnd="url(#arr-blue)" />
        <text x="462" y="128" textAnchor="middle" fontSize="9" fontWeight="700" fill="#3b82f6">X-Serverless-Auth</text>
        <line x1="435" y1="335" x2="490" y2="305" stroke="#f59e0b" strokeWidth="2.2" markerEnd="url(#arr-amber)" />
        <text x="462" y="345" textAnchor="middle" fontSize="9" fontWeight="700" fill="#f59e0b">OIDC JWT</text>

        <rect x="494" y="54" width="248" height="370" rx="14" fill="var(--bg-surface)" stroke="#8b5cf6" strokeWidth="2.2" />
        <rect x="506" y="64" width="224" height="24" rx="6" fill="#8b5cf6" fillOpacity="0.16" />
        <text x="618" y="80" textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#8b5cf6">Private Cloud Run: marketing-intel-api</text>
        <text x="618" y="102" textAnchor="middle" fontSize="10" fontWeight="600" fill="#ef4444">--no-allow-unauthenticated</text>

        <rect x="508" y="114" width="220" height="58" rx="8" fill="var(--bg-elevated)" stroke="var(--border-subtle)" />
        <text x="618" y="134" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="var(--text-primary)">FastAPI + Security Middleware</text>
        <text x="618" y="154" textAnchor="middle" fontSize="10" fill="var(--text-muted)">RBAC · CSRF · Rate Limit · SSE</text>

        <rect x="508" y="182" width="220" height="82" rx="8" fill="#8b5cf6" fillOpacity="0.09" stroke="#8b5cf6" strokeWidth="1.4" />
        <text x="618" y="203" textAnchor="middle" fontSize="12" fontWeight="700" fill="#8b5cf6">Google ADK 2 Orchestrator</text>
        <text x="618" y="222" textAnchor="middle" fontSize="10.5" fill="var(--text-primary)">10 Specialized Agents + Workflow DAG</text>
        <text x="618" y="242" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Policy Governance Gate · Read-Only v1</text>

        <rect x="508" y="274" width="220" height="72" rx="8" fill="#10b981" fillOpacity="0.08" stroke="#10b981" strokeWidth="1.4" />
        <text x="618" y="295" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="#10b981">Deterministic Analytics &amp; ML</text>
        <text x="618" y="314" textAnchor="middle" fontSize="10" fill="var(--text-muted)">KPIs · 9 Anomaly Detectors · LTV/Budget</text>
        <text x="618" y="332" textAnchor="middle" fontSize="10" fontWeight="600" fill="var(--text-primary)">sqlglot Lexical-Scope SQL Firewall</text>

        <rect x="508" y="356" width="220" height="54" rx="8" fill="var(--bg-elevated)" stroke="var(--border-subtle)" />
        <text x="618" y="376" textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#8b5cf6">SA: marketing-intel-sa (ADC Only)</text>
        <text x="618" y="395" textAnchor="middle" fontSize="9.5" fill="var(--text-muted)">Zero JSON Keys · Least-Privilege IAM</text>

        <line x1="742" y1="115" x2="788" y2="105" stroke="#8b5cf6" strokeWidth="2.2" markerEnd="url(#arr-purple)" />
        <line x1="742" y1="240" x2="788" y2="230" stroke="#10b981" strokeWidth="2.2" markerEnd="url(#arr-emerald)" />
        <line x1="742" y1="385" x2="788" y2="385" stroke="#64748b" strokeWidth="2" markerEnd="url(#arr-muted)" />

        <rect x="792" y="54" width="242" height="106" rx="12" fill="var(--bg-surface)" stroke="#8b5cf6" strokeWidth="2" />
        <text x="913" y="79" textAnchor="middle" fontSize="12.5" fontWeight="700" fill="#8b5cf6">Vertex AI · Gemini 4 Hydrogen</text>
        <text x="913" y="99" textAnchor="middle" fontSize="10.5" fill="var(--text-primary)">gemini-4-hydrogen (location: global)</text>
        <text x="913" y="119" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Thinking: LOW · MEDIUM · HIGH · XHIGH</text>
        <text x="913" y="139" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Structured JSON · Google Search</text>

        <rect x="792" y="172" width="242" height="168" rx="12" fill="var(--bg-surface)" stroke="#10b981" strokeWidth="2" />
        <text x="913" y="196" textAnchor="middle" fontSize="12.5" fontWeight="700" fill="#10b981">BigQuery Warehouse (US)</text>
        <text x="913" y="216" textAnchor="middle" fontSize="10" fill="var(--text-primary)">marketing_intelligence · _demo · _test</text>
        <text x="913" y="234" textAnchor="middle" fontSize="10" fill="var(--text-muted)">17 Tables · 2 Views · 50k Users · 180d</text>
        <rect x="804" y="248" width="218" height="78" rx="8" fill="#ef4444" fillOpacity="0.1" stroke="#ef4444" strokeWidth="1.6" strokeDasharray="4 3" />
        <text x="913" y="268" textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#ef4444">AIR-GAPPED: Ground Truth</text>
        <text x="913" y="286" textAnchor="middle" fontSize="9.5" fill="var(--text-primary)">marketing_intelligence_ground_truth</text>
        <text x="913" y="304" textAnchor="middle" fontSize="9.5" fontWeight="600" fill="#ef4444">IAM Blocked for api-sa · Eval Only</text>

        <rect x="792" y="352" width="242" height="72" rx="12" fill="var(--bg-surface)" stroke="#64748b" strokeWidth="1.6" />
        <text x="913" y="376" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">Observability &amp; Audit</text>
        <text x="913" y="396" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Cloud Logging (JSON) · Cloud Trace (OTel)</text>
        <text x="913" y="413" textAnchor="middle" fontSize="9.5" fill="var(--text-muted)">fact_agent_executions · Zero PII in Logs</text>
      </svg>
    </div>
  );
}

function MultiAgentDiagram() {
  const lanes = [
    {
      title: "1. Data & Metrics",
      color: "#10b981",
      bg: "bg-emerald-500/8 border-emerald-500/30",
      agents: [
        { id: "A1", name: "Data Intelligence Agent", desc: "Read-only BigQuery SQL via sqlglot AST firewall & schema quality validation" },
        { id: "A2", name: "Campaign Performance Analyst", desc: "Verified SQL/Python KPIs: CPI, CTR, ROAS, Retention D1/D7/D30, LTV, Margin" },
      ],
    },
    {
      title: "2. Discovery & Research",
      color: "#3b82f6",
      bg: "bg-blue-500/8 border-blue-500/30",
      agents: [
        { id: "A3", name: "Proactive Anomaly Detection", desc: "9 statistical detectors: fatigue, CPI shock, fraud, lag, geo, saturation, seasonality" },
        { id: "A4", name: "Root Cause Investigator", desc: "8-point causal diagnostic tree isolating creative, audience, platform & lag" },
        { id: "A6", name: "External Research Agent", desc: "Google-Search grounded industry trends with strict source & retrieval date tags" },
      ],
    },
    {
      title: "3. Optimization & Learning",
      color: "#8b5cf6",
      bg: "bg-purple-500/8 border-purple-500/30",
      agents: [
        { id: "A7", name: "Predictive Intelligence", desc: "Python ML models for 90d LTV, ROAS/CPI forecasting & budget allocation" },
        { id: "A5", name: "Campaign Optimization Agent", desc: "Structured JSON recommendations with evidence, impact, risk & confidence" },
        { id: "A8", name: "Experiment & Learning Agent", desc: "Sample-size power design, z-test p-values & predicted vs actual tracking" },
      ],
    },
    {
      title: "4. Governance & Action",
      color: "#f59e0b",
      bg: "bg-amber-500/8 border-amber-500/30",
      agents: [
        { id: "A9", name: "Validation & Governance", desc: "Deterministic Python Policy Gate + LLM critic — rejects unsafe proposals" },
        { id: "A10", name: "Action & Execution Agent", desc: "Read-only v1: idempotent change plans, budget caps, HITL gate & rollback" },
      ],
    },
  ];

  return (
    <div className="space-y-3.5">
      <div className="rounded-xl border-2 p-3.5 flex flex-wrap items-center justify-between gap-3" style={{ borderColor: "#3b82f6", backgroundColor: "var(--bg-elevated)" }}>
        <div className="flex items-center gap-3">
          <div className="px-2.5 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-extrabold tracking-wide">ADK 2 HUB</div>
          <div>
            <div className="font-bold text-sm">Central Marketing Intelligence Orchestrator</div>
            <div className="text-xs" style={{ color: "var(--text-muted)" }}>
              google.adk.Agent (ADK 2.16.1) · Vertex AI gemini-4-hydrogen · Schema-Validated Tool Calling · Full Traceability
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5 text-[11px] font-semibold">
          <span className="px-2.5 py-1 rounded-full bg-purple-500/15 text-purple-500">LOW · MED · HIGH · XHIGH</span>
          <span className="px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-500">Zero Hallucinated Metrics</span>
        </div>
      </div>

      <div className="hidden md:flex justify-around px-8 -my-1.5">
        {lanes.map((lane) => (
          <div key={lane.title} className="w-0.5 h-4" style={{ backgroundColor: lane.color }} />
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
        {lanes.map((lane) => (
          <div key={lane.title} className={`rounded-xl border p-3 space-y-2.5 ${lane.bg}`}>
            <div className="text-xs font-extrabold tracking-wide uppercase" style={{ color: lane.color }}>{lane.title}</div>
            <div className="space-y-2">
              {lane.agents.map((ag) => (
                <div key={ag.id} className="rounded-lg border p-2.5" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
                  <div className="flex items-center gap-1.5">
                    <span className="text-[10px] font-bold px-1.5 py-0.5 rounded" style={{ backgroundColor: `${lane.color}22`, color: lane.color }}>{ag.id}</span>
                    <span className="text-xs font-bold leading-tight">{ag.name}</span>
                  </div>
                  <p className="text-[11px] mt-1 leading-snug" style={{ color: "var(--text-muted)" }}>{ag.desc}</p>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function WorkflowDagDiagram() {
  const cadences = [
    { name: "Hourly", cron: "0 * * * *", color: "#ef4444", focus: "Data freshness, acute CPI/spend spikes & traffic fraud alerts" },
    { name: "Daily", cron: "0 7 * * *", color: "#3b82f6", focus: "Full active campaign audit, root-cause trees, validated recommendations & brief" },
    { name: "Weekly", cron: "0 8 * * 1", color: "#8b5cf6", focus: "Platform & country shifts, creative fatigue sweeps & portfolio reallocation" },
    { name: "Monthly", cron: "0 9 1 * *", color: "#10b981", focus: "90-day LTV/ROAS payback review, ML calibration & executive report" },
  ];

  return (
    <div className="space-y-4">
      <div className="rounded-xl border p-3" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}>
        <svg viewBox="0 0 1040 235" className="w-full h-auto" role="img" aria-label="Google ADK 2 Workflow DAG diagram">
          <SharedSvgDefs />
          <rect x="10" y="92" width="66" height="40" rx="20" fill="#3b82f6" />
          <text x="43" y="116" textAnchor="middle" fontSize="11" fontWeight="800" fill="#ffffff">START</text>
          <line x1="76" y1="112" x2="104" y2="112" stroke="#3b82f6" strokeWidth="2.2" markerEnd="url(#arr-blue)" />

          <rect x="108" y="64" width="146" height="96" rx="12" fill="var(--bg-surface)" stroke="#10b981" strokeWidth="2" />
          <text x="181" y="84" textAnchor="middle" fontSize="10" fontWeight="700" fill="#10b981">NODE 1 · FunctionNode</text>
          <text x="181" y="105" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">Data &amp; KPIs</text>
          <text x="181" y="125" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Freshness + Integrity</text>
          <text x="181" y="143" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Portfolio Snapshot</text>
          <line x1="254" y1="112" x2="282" y2="112" stroke="#10b981" strokeWidth="2.2" markerEnd="url(#arr-emerald)" />

          <rect x="286" y="64" width="150" height="96" rx="12" fill="var(--bg-surface)" stroke="#f59e0b" strokeWidth="2" />
          <text x="361" y="84" textAnchor="middle" fontSize="10" fontWeight="700" fill="#f59e0b">NODE 2 · FunctionNode</text>
          <text x="361" y="105" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">Anomaly Scan</text>
          <text x="361" y="125" textAnchor="middle" fontSize="10" fill="var(--text-muted)">9 Statistical Detectors</text>
          <text x="361" y="143" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Seasonality + Lag Filter</text>

          <path d="M 436 112 C 454 112, 454 58, 474 58" fill="none" stroke="#f59e0b" strokeWidth="2" markerEnd="url(#arr-amber)" />
          <path d="M 436 112 C 454 112, 454 166, 474 166" fill="none" stroke="#f59e0b" strokeWidth="2" markerEnd="url(#arr-amber)" />

          <rect x="478" y="16" width="158" height="84" rx="12" fill="var(--bg-surface)" stroke="#3b82f6" strokeWidth="2" />
          <text x="557" y="36" textAnchor="middle" fontSize="10" fontWeight="700" fill="#3b82f6">NODE 3A · Diagnostics</text>
          <text x="557" y="56" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="var(--text-primary)">Root-Cause Tree</text>
          <text x="557" y="76" textAnchor="middle" fontSize="10" fill="var(--text-muted)">8-Point Attribution Check</text>

          <rect x="478" y="124" width="158" height="84" rx="12" fill="var(--bg-surface)" stroke="#8b5cf6" strokeWidth="2" />
          <text x="557" y="144" textAnchor="middle" fontSize="10" fontWeight="700" fill="#8b5cf6">NODE 3B · Predictive ML</text>
          <text x="557" y="164" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="var(--text-primary)">LTV &amp; Budget Plan</text>
          <text x="557" y="184" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Marginal ROAS Optimizer</text>

          <path d="M 636 58 C 656 58, 656 112, 672 112" fill="none" stroke="#3b82f6" strokeWidth="2" markerEnd="url(#arr-blue)" />
          <path d="M 636 166 C 656 166, 656 112, 672 112" fill="none" stroke="#8b5cf6" strokeWidth="2" markerEnd="url(#arr-purple)" />

          <rect x="676" y="54" width="158" height="116" rx="12" fill="var(--bg-surface)" stroke="#ef4444" strokeWidth="2" />
          <text x="755" y="74" textAnchor="middle" fontSize="10" fontWeight="700" fill="#ef4444">NODE 4 · Policy Gate</text>
          <text x="755" y="95" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="var(--text-primary)">Optimize + Validate</text>
          <text x="755" y="115" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Approve / Reject Gate</text>
          <text x="755" y="135" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Read-Only Action Plans</text>
          <text x="755" y="155" textAnchor="middle" fontSize="9.5" fontWeight="700" fill="#ef4444">RetryConfig(max=2)</text>
          <line x1="834" y1="112" x2="862" y2="112" stroke="#8b5cf6" strokeWidth="2.2" markerEnd="url(#arr-purple)" />

          <rect x="866" y="54" width="164" height="116" rx="12" fill="#8b5cf6" fillOpacity="0.1" stroke="#8b5cf6" strokeWidth="2.2" />
          <text x="948" y="74" textAnchor="middle" fontSize="10" fontWeight="700" fill="#8b5cf6">NODE 5 · Gemini 4</text>
          <text x="948" y="95" textAnchor="middle" fontSize="11.5" fontWeight="700" fill="var(--text-primary)">Brief &amp; Persist</text>
          <text x="948" y="115" textAnchor="middle" fontSize="10" fill="var(--text-muted)">fact_daily_insights</text>
          <text x="948" y="133" textAnchor="middle" fontSize="10" fill="var(--text-muted)">fact_campaign_recs</text>
          <text x="948" y="151" textAnchor="middle" fontSize="10" fill="var(--text-muted)">fact_agent_executions</text>

          <text x="520" y="226" textAnchor="middle" fontSize="10.5" fontWeight="600" fill="var(--text-muted)">
            Executed natively via google.adk.Workflow + Runner · Idempotent workflow_id · OpenTelemetry Cloud Trace Spans
          </text>
        </svg>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {cadences.map((c) => (
          <div key={c.cron} className="rounded-xl border p-3" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-extrabold" style={{ color: c.color }}>{c.name}</span>
              <code className="text-[10px] px-1.5 py-0.5 rounded" style={{ backgroundColor: "var(--bg-elevated)", color: "var(--text-muted)" }}>{c.cron}</code>
            </div>
            <p className="text-[11px] mt-1.5 leading-snug" style={{ color: "var(--text-muted)" }}>{c.focus}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function DataWarehouseDiagram() {
  const dims = [
    "dimension_games (5)",
    "dimension_platforms (8)",
    "dimension_countries (15)",
    "dimension_campaigns (100)",
    "dimension_ad_groups (300)",
    "dimension_audiences (30)",
    "dimension_creatives (500)",
  ];
  const facts = [
    "fact_campaign_daily (180d)",
    "fact_user_acquisition (50k)",
    "fact_user_events (>150k)",
    "fact_user_purchases (>30k)",
    "fact_user_retention (D1–D90)",
    "fact_campaign_recommendations",
    "fact_experiments",
    "fact_daily_insights",
    "fact_agent_executions (OTel)",
    "fact_research_briefs",
  ];
  const streams = [
    { num: "1", name: "Platform Attributed Rev", note: "Used for Ad-Network ROAS", color: "#3b82f6" },
    { num: "2", name: "Actual Cohort IAP Rev", note: "Verified purchase receipts", color: "#10b981" },
    { num: "3", name: "Modeled 90d LTV", note: "Python ML forecast horizon", color: "#8b5cf6" },
    { num: "4", name: "Contribution Profit", note: "Net Rev − Spend − Store Fees", color: "#f59e0b" },
  ];

  return (
    <div className="space-y-3.5">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-3">
        <div className="lg:col-span-3 rounded-xl border p-3 space-y-2" style={{ borderColor: "#3b82f655", backgroundColor: "var(--bg-elevated)" }}>
          <div className="text-xs font-extrabold text-blue-500 uppercase">7 Dimension Tables</div>
          <div className="space-y-1">
            {dims.map((d) => (
              <div key={d} className="text-[11px] font-mono px-2 py-1 rounded border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
                {d}
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-5 rounded-xl border p-3 space-y-2" style={{ borderColor: "#10b98155", backgroundColor: "var(--bg-elevated)" }}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-extrabold text-emerald-500 uppercase">10 Fact Tables + 2 Analytical Views</span>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-500 font-bold">marketing_intelligence / _demo / _test</span>
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            {facts.map((f) => (
              <div key={f} className="text-[10.5px] font-mono px-2 py-1 rounded border truncate" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }} title={f}>
                {f}
              </div>
            ))}
          </div>
          <div className="pt-1 flex flex-wrap gap-1.5">
            <span className="text-[10.5px] font-mono px-2 py-1 rounded bg-emerald-500/15 text-emerald-500 font-semibold">VIEW: vw_campaign_performance</span>
            <span className="text-[10.5px] font-mono px-2 py-1 rounded bg-emerald-500/15 text-emerald-500 font-semibold">VIEW: vw_daily_portfolio_kpis</span>
          </div>
        </div>

        <div className="lg:col-span-4 rounded-xl border-2 border-dashed border-red-500/60 bg-red-500/5 p-3 space-y-2">
          <span className="text-xs font-extrabold text-red-500 uppercase">3-Layer Ground-Truth Isolation</span>
          <div className="text-[11px] font-mono font-semibold text-red-500 px-2 py-1 rounded bg-red-500/10">marketing_intelligence_ground_truth</div>
          <div className="space-y-1.5 text-[11px]">
            <div className="rounded-lg border p-2" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
              <span className="font-bold text-red-500">1. GCP IAM: </span>marketing-intel-sa has ZERO dataset read permission
            </div>
            <div className="rounded-lg border p-2" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
              <span className="font-bold text-red-500">2. sqlglot AST: </span>Lexical-scope SQL firewall rejects any ground_truth table
            </div>
            <div className="rounded-lg border p-2" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
              <span className="font-bold text-red-500">3. Pydantic Allowlist: </span>API endpoints accept only operational datasets
            </div>
          </div>
        </div>
      </div>

      <div className="rounded-xl border p-3" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}>
        <div className="text-[11px] font-bold mb-2" style={{ color: "var(--text-muted)" }}>
          Strict Non-Additive Financial Boundary (Never Double-Counted Across Attribution Models):
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-2">
          {streams.map((st) => (
            <div key={st.num} className="rounded-lg border p-2" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
              <div className="text-xs font-bold" style={{ color: st.color }}>{st.num}. {st.name}</div>
              <div className="text-[10.5px] mt-0.5" style={{ color: "var(--text-muted)" }}>{st.note}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function ChatLifecycleDiagram() {
  return (
    <div className="space-y-4">
      <div className="rounded-xl border p-3" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}>
        <svg viewBox="0 0 1040 215" className="w-full h-auto" role="img" aria-label="Conversational AI Analyst SSE streaming request flow">
          <SharedSvgDefs />
          <rect x="12" y="28" width="176" height="148" rx="12" fill="var(--bg-surface)" stroke="#3b82f6" strokeWidth="2" />
          <text x="100" y="50" textAnchor="middle" fontSize="10" fontWeight="700" fill="#3b82f6">STEP 1 · UI</text>
          <text x="100" y="72" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">Natural Question</text>
          <rect x="24" y="84" width="152" height="44" rx="8" fill="#3b82f6" fillOpacity="0.12" />
          <text x="100" y="102" textAnchor="middle" fontSize="9.8" fontWeight="600" fill="var(--text-primary)">&quot;Which campaigns should</text>
          <text x="100" y="117" textAnchor="middle" fontSize="9.8" fontWeight="600" fill="var(--text-primary)">we stop and why?&quot;</text>
          <text x="100" y="152" textAnchor="middle" fontSize="9.5" fill="var(--text-muted)">SSE Stream · Stop Control</text>
          <line x1="188" y1="102" x2="216" y2="102" stroke="#3b82f6" strokeWidth="2.2" markerEnd="url(#arr-blue)" />

          <rect x="220" y="28" width="176" height="148" rx="12" fill="var(--bg-surface)" stroke="#f59e0b" strokeWidth="2" />
          <text x="308" y="50" textAnchor="middle" fontSize="10" fontWeight="700" fill="#f59e0b">STEP 2 · PASS-THROUGH</text>
          <text x="308" y="72" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">Next.js BFF → FastAPI</text>
          <text x="308" y="96" textAnchor="middle" fontSize="10" fill="var(--text-muted)">X-Serverless-Authorization</text>
          <text x="308" y="116" textAnchor="middle" fontSize="10" fill="var(--text-muted)">HttpOnly Session + CSRF</text>
          <text x="308" y="136" textAnchor="middle" fontSize="10" fill="var(--text-muted)">X-Accel-Buffering: no</text>
          <text x="308" y="158" textAnchor="middle" fontSize="9.5" fontWeight="600" fill="#f59e0b">First Event in &lt;200ms</text>
          <line x1="396" y1="102" x2="424" y2="102" stroke="#f59e0b" strokeWidth="2.2" markerEnd="url(#arr-amber)" />

          <rect x="428" y="28" width="192" height="148" rx="12" fill="var(--bg-surface)" stroke="#10b981" strokeWidth="2" />
          <text x="524" y="50" textAnchor="middle" fontSize="10" fontWeight="700" fill="#10b981">STEP 3 · LIVE TOOLS</text>
          <text x="524" y="72" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">ADK 2 StreamingMode.SSE</text>
          <text x="524" y="96" textAnchor="middle" fontSize="9.8" fontFamily="monospace" fill="var(--text-primary)">1. get_campaign_data</text>
          <text x="524" y="116" textAnchor="middle" fontSize="9.8" fontFamily="monospace" fill="var(--text-primary)">2. detect_anomalies</text>
          <text x="524" y="136" textAnchor="middle" fontSize="9.8" fontFamily="monospace" fill="var(--text-primary)">3. get_recent_insights</text>
          <text x="524" y="158" textAnchor="middle" fontSize="9.5" fontWeight="600" fill="#10b981">Live tool_start / tool_end</text>
          <line x1="620" y1="102" x2="648" y2="102" stroke="#10b981" strokeWidth="2.2" markerEnd="url(#arr-emerald)" />

          <rect x="652" y="28" width="176" height="148" rx="12" fill="#8b5cf6" fillOpacity="0.09" stroke="#8b5cf6" strokeWidth="2" />
          <text x="740" y="50" textAnchor="middle" fontSize="10" fontWeight="700" fill="#8b5cf6">STEP 4 · STREAMING</text>
          <text x="740" y="72" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">Gemini 4 Hydrogen</text>
          <text x="740" y="96" textAnchor="middle" fontSize="10" fill="var(--text-muted)">1. Executive Answer</text>
          <text x="740" y="114" textAnchor="middle" fontSize="10" fill="var(--text-muted)">2. Supporting Figures</text>
          <text x="740" y="132" textAnchor="middle" fontSize="10" fill="var(--text-muted)">3. Freshness &amp; Tables</text>
          <text x="740" y="150" textAnchor="middle" fontSize="10" fill="var(--text-muted)">4. Confidence &amp; Limits</text>
          <line x1="828" y1="102" x2="856" y2="102" stroke="#8b5cf6" strokeWidth="2.2" markerEnd="url(#arr-purple)" />

          <rect x="860" y="28" width="168" height="148" rx="12" fill="var(--bg-surface)" stroke="#3b82f6" strokeWidth="2" />
          <text x="944" y="50" textAnchor="middle" fontSize="10" fontWeight="700" fill="#3b82f6">STEP 5 · SAFE UI</text>
          <text x="944" y="72" textAnchor="middle" fontSize="12" fontWeight="700" fill="var(--text-primary)">MarkdownRenderer</text>
          <text x="944" y="96" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Pure React (Zero XSS)</text>
          <text x="944" y="116" textAnchor="middle" fontSize="10" fill="var(--text-muted)">Progressive GFM Tables</text>
          <rect x="878" y="130" width="132" height="28" rx="6" fill="#3b82f6" fillOpacity="0.16" />
          <text x="944" y="148" textAnchor="middle" fontSize="10" fontWeight="700" fill="#3b82f6">G002-C007 · Drill-Down →</text>

          <text x="520" y="202" textAnchor="middle" fontSize="10.5" fontWeight="600" fill="var(--text-muted)">
            Zero proxy buffering · 80+ progressive token chunks · Output budget: 8,192 tokens (MEDIUM) / 16,384 (HIGH)
          </text>
        </svg>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/5 p-3.5">
          <div className="text-[11px] font-bold uppercase text-emerald-500">Live Token Efficiency</div>
          <div className="text-xl font-extrabold mt-1">176.9k → <span className="text-emerald-500">29.8k</span></div>
          <div className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>−83.1% token usage via BigQuery QUALIFY dedup</div>
        </div>
        <div className="rounded-xl border border-blue-500/35 bg-blue-500/5 p-3.5">
          <div className="text-[11px] font-bold uppercase text-blue-500">Live Processing Transparency</div>
          <div className="text-xl font-extrabold mt-1 text-blue-500">&lt;200ms First Event</div>
          <div className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>Real-time BigQuery tool timeline + live elapsed timer</div>
        </div>
        <div className="rounded-xl border border-purple-500/35 bg-purple-500/5 p-3.5">
          <div className="text-[11px] font-bold uppercase text-purple-500">Progressive Completeness</div>
          <div className="text-xl font-extrabold mt-1 text-purple-500">100% Untruncated</div>
          <div className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>Full analysis + responsive GFM tables streamed live</div>
        </div>
      </div>
    </div>
  );
}

function ScenariosEvalDiagram() {
  const scenarios = [
    { code: "A", cid: "G001-C001", name: "Creative Fatigue", detail: "Declining CTR & ROAS → Replace creative", color: "#f59e0b" },
    { code: "B", cid: "G003-C004", name: "High CPI, High LTV", detail: "Do NOT pause → Controlled scaling", color: "#10b981" },
    { code: "C", cid: "G002-C007", name: "Low CPI Quality Trap", detail: "$0.21 CPI, 0.75% D30 → Stop campaign", color: "#ef4444" },
    { code: "D", cid: "DE vs FR", name: "Geo Divergence", detail: "AUD-005 wins in DE, loses in FR", color: "#3b82f6" },
    { code: "E", cid: "C002→C005", name: "Budget Misallocation", detail: "Shift saturated budget to 2.06x ROAS", color: "#8b5cf6" },
    { code: "F", cid: "TikTok P03", name: "Platform CPI Shock", detail: "+53.8% CPI across 25 campaigns", color: "#f59e0b" },
    { code: "G", cid: "Control", name: "Seasonal Variance", detail: "Normal holiday/weekend lift (No FP)", color: "#10b981" },
    { code: "H", cid: "G005-C003", name: "Attribution Lag", detail: "Delayed postbacks → Hold pause", color: "#3b82f6" },
    { code: "I", cid: "G002-C019", name: "Traffic Fraud", detail: "63% CTI, 1.08 events/user → Quarantine", color: "#ef4444" },
    { code: "J", cid: "G004-C006", name: "Early Creative Gem", detail: "Small N promising → Controlled A/B test", color: "#8b5cf6" },
  ];

  const metrics = [
    { k: "Scenario Detection", v: "10 / 10 (100%)" },
    { k: "Root-Cause Accuracy", v: "100%" },
    { k: "Rec Precision", v: "100%" },
    { k: "False Positives", v: "0.0%" },
    { k: "Forbidden Actions", v: "0" },
    { k: "Golden Trajectories", v: "6 / 6 (100%)" },
  ];

  return (
    <div className="space-y-3.5">
      <div className="grid grid-cols-2 md:grid-cols-5 gap-2.5">
        {scenarios.map((s) => (
          <div key={s.code} className="rounded-xl border p-2.5 flex flex-col justify-between" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
            <div>
              <div className="flex items-center justify-between gap-1">
                <span className="text-[10px] font-extrabold px-1.5 py-0.5 rounded" style={{ backgroundColor: `${s.color}20`, color: s.color }}>Scen. {s.code}</span>
                <span className="text-[10px] font-mono" style={{ color: "var(--text-muted)" }}>{s.cid}</span>
              </div>
              <div className="text-xs font-bold mt-1.5 leading-tight">{s.name}</div>
              <div className="text-[10.5px] mt-1 leading-snug" style={{ color: "var(--text-muted)" }}>{s.detail}</div>
            </div>
            <div className="mt-2 pt-1.5 border-t flex items-center justify-between text-[10px] font-bold text-emerald-500" style={{ borderColor: "var(--border-subtle)" }}>
              <span>DETECTED</span>
              <span>✓</span>
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/8 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <span className="text-xs font-extrabold text-emerald-500">
            LIVE GROUND-TRUTH EVALUATION RUN: EVAL-EC0CC0C3 · Calibration ECE: 0.099
          </span>
          <span className="text-[10.5px] font-mono" style={{ color: "var(--text-muted)" }}>
            5 Games · 8 Platforms · 15 Countries · 50k Users · 180 Days
          </span>
        </div>
        <div className="grid grid-cols-3 md:grid-cols-6 gap-2">
          {metrics.map((m) => (
            <div key={m.k} className="rounded-lg border p-2 text-center" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
              <div className="text-sm font-extrabold text-emerald-500">{m.v}</div>
              <div className="text-[10px] mt-0.5" style={{ color: "var(--text-muted)" }}>{m.k}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function SecurityDefenseDiagram() {
  const layers = [
    {
      num: "L1",
      color: "#3b82f6",
      title: "Edge, Browser & BFF Transport Security",
      controls: [
        "Dynamic SSR per-request cryptographic CSP nonce + HSTS",
        "X-Frame-Options: DENY · Pure-React UI (Zero dangerouslySetInnerHTML)",
        "Streaming 1 MB body cap + JSON nesting depth guard (+json)",
      ],
    },
    {
      num: "L2",
      color: "#8b5cf6",
      title: "Zero-Key IAM, Sessions & OIDC Verification",
      controls: [
        "3 isolated GCP Service Accounts (web-sa, api-sa, scheduler-sa) · Zero static JSON keys",
        "HMAC __Host- HttpOnly cookies · jti revocation · Session-bound Double-Submit CSRF",
        "Strict OIDC Bearer audience check with zero cookie fallback",
      ],
    },
    {
      num: "L3",
      color: "#10b981",
      title: "Data Warehouse & Tool-Execution Firewall",
      controls: [
        "sqlglot lexical-scope AST firewall: SELECT-only, allowlisted tables, LIMIT cap",
        "Blocks CTE shadowing, cross-project reads, INFORMATION_SCHEMA, AI.*/ML.*, @@, LIMIT 0",
        "Strict Pydantic extra='forbid' on Pub/Sub & API payloads · Ground Truth IAM-blocked",
      ],
    },
    {
      num: "L4",
      color: "#f59e0b",
      title: "AI Action Governance & Human-in-the-Loop",
      controls: [
        "Deterministic Python Policy Gate (Agent 9) audits confidence, lag & fraud flags",
        "Strictly Read-Only v1 Execution Agent (Agent 10) — zero autonomous budget mutations",
        "38/38 automated tests passing (20 core + 18 Adversarial Red-Team regressions)",
      ],
    },
  ];

  return (
    <div className="space-y-2.5">
      {layers.map((layer) => (
        <div key={layer.num} className="rounded-xl border p-3 flex flex-col md:flex-row md:items-center gap-3" style={{ borderColor: `${layer.color}55`, backgroundColor: "var(--bg-surface)" }}>
          <div className="flex items-center gap-2.5 md:w-64 shrink-0">
            <span className="px-2.5 py-1 rounded-lg text-xs font-extrabold" style={{ backgroundColor: `${layer.color}20`, color: layer.color }}>{layer.num}</span>
            <span className="text-xs font-bold leading-snug">{layer.title}</span>
          </div>
          <div className="flex-1 grid grid-cols-1 md:grid-cols-3 gap-2">
            {layer.controls.map((ctrl) => (
              <div key={ctrl} className="text-[11px] rounded-lg px-2.5 py-1.5 leading-snug border" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}>
                {ctrl}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function ModulesRoadmapDiagram() {
  const modules = [
    { num: "01", name: "Executive Dashboard", desc: "Live KPIs, daily spend/ROAS charts, platform, country & game grids" },
    { num: "02", name: "AI Analyst Chat (SSE)", desc: "Real-time ADK 2 progress trace, progressive streaming & drill-down pills" },
    { num: "03", name: "Campaign Explorer", desc: "Filter by game/platform/country/ROAS + deep cohort & creative panel" },
    { num: "04", name: "Proactive Insights", desc: "Autonomous findings with severity, evidence & on-demand DAG triggers" },
    { num: "05", name: "Recommendations Center", desc: "HITL Approve/Reject dialogs, validator badges & outcome tracking" },
    { num: "06", name: "Research Center", desc: "Google-Search grounded industry briefs linked to internal evidence" },
    { num: "07", name: "Experiments Center", desc: "Sample-size calculator & two-arm statistical significance evaluator" },
    { num: "08", name: "Synthetic Data Lab", desc: "Regenerate BigQuery datasets, seeds, volumes & integrity checks" },
    { num: "09", name: "System Health & Evals", desc: "BQ/Vertex connectivity, agent traces, latency & 10-scenario scorecard" },
  ];

  const roadmap = [
    { phase: "LIVE TODAY (v1)", color: "#10b981", text: "Full Cloud Run + ADK 2 + Gemini 4 Hydrogen + BigQuery + SSE Chat + 10-scenario eval + Read-Only HITL" },
    { phase: "NEXT (v1.5 Ops)", color: "#3b82f6", text: "Activate Terraform toggles for Secret Manager, Cloud Workflows, Cloud Monitoring alerts & live MMP ingestion" },
    { phase: "FUTURE (v2 Guarded Write)", color: "#8b5cf6", text: "Enable authorized Meta/Google/TikTok API execution with strict RBAC, budget caps, idempotency & rollback" },
  ];

  return (
    <div className="space-y-3.5">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        {modules.map((m) => (
          <div key={m.num} className="rounded-xl border p-2.5" style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}>
            <div className="flex items-center gap-2">
              <span className="text-[10px] font-extrabold px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-500">{m.num}</span>
              <span className="text-xs font-bold">{m.name}</span>
            </div>
            <p className="text-[10.5px] mt-1 leading-snug" style={{ color: "var(--text-muted)" }}>{m.desc}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
        {roadmap.map((r) => (
          <div key={r.phase} className="rounded-xl border p-2.5" style={{ borderColor: `${r.color}55`, backgroundColor: "var(--bg-elevated)" }}>
            <div className="text-[10.5px] font-extrabold uppercase" style={{ color: r.color }}>{r.phase}</div>
            <p className="text-[11px] mt-1 leading-snug" style={{ color: "var(--text-primary)" }}>{r.text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export function SlideDiagram({ slideId }: DiagramProps) {
  switch (slideId) {
    case "cover":
      return <CoverDiagram />;
    case "gcp_architecture":
      return <GcpArchitectureDiagram />;
    case "multi_agent":
      return <MultiAgentDiagram />;
    case "workflow_dag":
      return <WorkflowDagDiagram />;
    case "data_warehouse":
      return <DataWarehouseDiagram />;
    case "chat_lifecycle":
      return <ChatLifecycleDiagram />;
    case "scenarios_eval":
      return <ScenariosEvalDiagram />;
    case "security_defense":
      return <SecurityDefenseDiagram />;
    case "modules_roadmap":
      return <ModulesRoadmapDiagram />;
  }
}
