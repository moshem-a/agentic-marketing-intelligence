export interface SlideSpeakerNotes {
  duration: string;
  openingHook: string;
  talkingPoints: string[];
  demoTip: string;
}

export interface PresentationSlide {
  id:
    | "cover"
    | "gcp_architecture"
    | "multi_agent"
    | "workflow_dag"
    | "data_warehouse"
    | "chat_lifecycle"
    | "scenarios_eval"
    | "security_defense"
    | "modules_roadmap";
  slideNumber: number;
  tag: string;
  title: string;
  subtitle: string;
  takeaways: string[];
  notes: SlideSpeakerNotes;
}

export const PRESENTATION_SLIDES: PresentationSlide[] = [
  {
    id: "cover",
    slideNumber: 1,
    tag: "Executive Architecture Overview",
    title: "Agentic Marketing Intelligence Platform",
    subtitle:
      "Proactive Multi-Agent AI Analyst built on Google ADK 2, Vertex AI Gemini 4 Hydrogen, BigQuery & Cloud Run",
    takeaways: [
      "10 specialized Google ADK 2 agents + Central Orchestrator running live on GCP",
      "Deterministic SQL & Python calculate every metric — Gemini 4 Hydrogen never invents numbers",
      "10/10 hidden business scenarios detected with 100% root-cause accuracy & 0% false positives",
    ],
    notes: {
      duration: "~60 sec",
      openingHook:
        "Open by positioning this as a fully executable, live GCP production-style platform — not a static BI dashboard or prompt demo.",
      talkingPoints: [
        "Highlight the core architectural separation: BigQuery is the single source of truth, deterministic Python/SQL computes every KPI and anomaly, and Gemini 4 Hydrogen handles reasoning, investigation, and clear explanation.",
        "Point out the 4 KPI badges on this slide: 10 specialized ADK 2 agents, 10/10 hidden scenarios detected, 0% false positives, and 38/38 passing automated security and regression tests.",
        "Emphasize Human-in-the-Loop governance: v1 is strictly read-only for ad platforms — zero unauthorized spend mutations.",
      ],
      demoTip:
        "If presenting live, click 'Open Live Platform' in the top bar at any moment to query BigQuery live with streaming SSE.",
    },
  },
  {
    id: "gcp_architecture",
    slideNumber: 2,
    tag: "End-to-End Cloud Topology",
    title: "Live GCP Architecture & Data Flow",
    subtitle:
      "Zero-key IAM isolation across Cloud Run BFF, Private ADK 2 API, Cloud Scheduler OIDC, Vertex AI & BigQuery",
    takeaways: [
      "Private Backend API (--no-allow-unauthenticated) reached solely via IAM identity tokens",
      "Three separated least-privilege service accounts: web-sa, api-sa, and scheduler-sa",
      "Vertex AI gemini-4-hydrogen accessed on global endpoint via Application Default Credentials",
    ],
    notes: {
      duration: "~2 min",
      openingHook:
        "Walk the audience left-to-right across the diagram to show how both human analysts and scheduled autonomous jobs traverse the same hardened core.",
      talkingPoints: [
        "Browser traffic hits only the Next.js 16 BFF (marketing-intel-web), which authenticates to the private FastAPI service using X-Serverless-Authorization GCP identity tokens.",
        "4 live Cloud Scheduler jobs (Hourly, Daily, Weekly, Monthly) invoke the backend directly via verified OIDC JWTs and publish events to Pub/Sub (marketing-intel-workflows).",
        "Point to the red isolation wall on the right: marketing-intel-sa can query operational BigQuery datasets, while marketing_intelligence_ground_truth is strictly blocked at the IAM level.",
        "Every request and agent call emits structured JSON logs to Cloud Logging and OpenTelemetry traces to Cloud Trace.",
      ],
      demoTip:
        "Expected Q: 'Why global for Vertex AI?' Answer: gemini-4-hydrogen is served on the Vertex AI global endpoint while BigQuery stays in US and Cloud Run runs in us-central1.",
    },
  },
  {
    id: "multi_agent",
    slideNumber: 3,
    tag: "Google ADK 2 Orchestration",
    title: "Multi-Agent Cognitive Architecture (10 + 1)",
    subtitle:
      "Central Orchestrator coordinating 10 specialized ADK 2 agents across Data, Discovery, Optimization & Governance",
    takeaways: [
      "All 10 PRD agents + Central Orchestrator are native google.adk.Agent instances (ADK 2.16)",
      "Configurable Gemini 4 Hydrogen reasoning depth: LOW, MEDIUM, HIGH, XHIGH",
      "Strict separation of powers: Agent 9 (Validation) can reject Agent 5 (Optimization) proposals",
    ],
    notes: {
      duration: "~2 min",
      openingHook:
        "Explain why we built 10 distinct specialized agents instead of one monolithic mega-prompt: testability, least-privilege tool scoping, and adversarial self-checking.",
      talkingPoints: [
        "Lane 1 (Data & KPIs): Agent 1 enforces the sqlglot AST SQL firewall; Agent 2 computes verified CPI, ROAS, Retention, LTV, and Contribution Margin.",
        "Lane 2 (Discovery): Agent 3 runs 9 statistical detectors; Agent 4 runs an 8-point root-cause tree; Agent 6 gathers Google-Search-grounded external market intelligence.",
        "Lane 3 (Optimization & Learning): Agent 7 runs Python ML models (LTV, diminishing-returns budget reallocation); Agent 5 drafts structured JSON recommendations; Agent 8 designs power-sized A/B experiments.",
        "Lane 4 (Governance): Agent 9 runs deterministic Python policy rules (blocks scaling flagged fraud or premature pausing during attribution lag); Agent 10 generates idempotent read-only change plans with rollback.",
      ],
      demoTip:
        "Emphasize that every agent's tool call trace, latency, model ID, and token count are persisted to BigQuery (fact_agent_executions).",
    },
  },
  {
    id: "workflow_dag",
    slideNumber: 4,
    tag: "Autonomous Proactive Workflows",
    title: "Google ADK 2 Workflow DAG & Scheduled Cadences",
    subtitle:
      "Event-driven & scheduled pipelines running independently without waiting for user prompts",
    takeaways: [
      "Built natively on Google ADK 2 Workflow, FunctionNode, RetryConfig & Runner",
      "Idempotent execution with workflow_id correlation and full retry safety",
      "4 live Cloud Scheduler cadences: Hourly alerts, Daily analysis, Weekly portfolio, Monthly executive",
    ],
    notes: {
      duration: "~90 sec",
      openingHook:
        "A true AI analyst doesn't wait to be asked — it wakes up every hour and morning, investigates anomalies, validates its own recommendations, and prepares the brief.",
      talkingPoints: [
        "Trace the 5-node ADK 2 DAG from START to END: Data Quality & KPIs -> 9 Statistical Detectors -> Root-Cause & ML Forecasts -> Optimization + Deterministic Governance Gate -> Gemini 4 Hydrogen Executive Brief & BigQuery Write.",
        "Highlight that Node 4 embeds the Validation & Governance Gate directly inside the pipeline: unsupported or dangerous actions are flagged 'rejected_by_validator' before reaching the UI.",
        "Explain the 4 cadences at the bottom: Hourly catches acute fraud or spend spikes; Daily runs full campaign optimization; Weekly optimizes cross-platform budget; Monthly audits predictive model calibration.",
      ],
      demoTip:
        "In the live app under 'Proactive Insights', click 'Run Daily Workflow' to watch this exact ADK 2 DAG execute end-to-end.",
    },
  },
  {
    id: "data_warehouse",
    slideNumber: 5,
    tag: "BigQuery Single Source of Truth",
    title: "Warehouse Schema, Revenue Separation & Ground-Truth Wall",
    subtitle:
      "17 BigQuery tables + 2 analytical views across 4 datasets with strict 3-layer evaluation isolation",
    takeaways: [
      "15 PRD star-schema tables + agent execution observability + external research briefs",
      "4 distinct non-additive financial metrics prevent attribution double-counting",
      "3-layer isolation prevents agents from ever peeking at hidden scenario ground truth",
    ],
    notes: {
      duration: "~90 sec",
      openingHook:
        "In marketing analytics, sloppy schemas destroy trust — especially mixing ad-network attributed revenue with actual in-app purchase cohorts.",
      talkingPoints: [
        "Left column: 7 dimension tables (games, platforms, countries, campaigns, ad groups, audiences, creatives) enforce clean relational keys.",
        "Center column: 8 core fact tables + 2 operational/research tables + 2 pre-validated analytical views powering sub-second dashboard & agent queries.",
        "Bottom strip: Clearly explain the 4 separated revenue streams — Platform Attributed Revenue, Actual Cohort IAP Revenue, Modeled 90-Day LTV, and Contribution Profit.",
        "Right red box: Explain our 3-layer firewall protecting marketing_intelligence_ground_truth: (1) GCP IAM denies dataset read to api-sa, (2) sqlglot AST parser rejects ground_truth references, (3) Pydantic allowlist validates dataset names.",
      ],
      demoTip:
        "Point out that users can switch live in the sidebar between marketing_intelligence (50k users) and marketing_intelligence_demo (15k users) without touching production.",
    },
  },
  {
    id: "chat_lifecycle",
    slideNumber: 6,
    tag: "Natural Language AI Analyst",
    title: "Real-Time SSE Streaming Chat & Efficiency Gains",
    subtitle:
      "Live ADK 2 tool telemetry, progressive Gemini 4 Hydrogen token streaming & interactive campaign drill-down",
    takeaways: [
      "End-to-end SSE streaming: first live status in <200ms + progressive Markdown rendering",
      "BigQuery QUALIFY deduplication cut chat tokens by 83% (176.9k -> 29.8k) with zero truncation",
      "Pure-React XSS-safe Markdown renderer turns tables & campaign IDs into interactive UI elements",
    ],
    notes: {
      duration: "~90 sec",
      openingHook:
        "Show how a real executive question — 'Which campaigns should we stop and why?' — streams live steps and grounded figures end-to-end with zero hallucination.",
      talkingPoints: [
        "Walk through the 5 stages: Next.js BFF pass-through SSE stream -> FastAPI RBAC & rate limit -> ADK 2 StreamingMode.SSE emitting live tool_start/tool_end telemetry -> Gemini 4 Hydrogen streaming incremental Markdown chunks -> Pure-React MarkdownRenderer with clickable campaign pills.",
        "Highlight the concrete engineering optimization: adding BigQuery QUALIFY ROW_NUMBER() deduplication and raising the MEDIUM output budget to 8,192 tokens reduced token consumption by 83% (176.9k -> 29.8k) while eliminating mid-table truncation.",
      ],
      demoTip:
        "Live demo idea: ask 'Which campaigns should we stop and why?' in AI Analyst Chat, watch each BigQuery tool complete live, then click G002-C007 to jump into its cohort retention curve.",
    },
  },
  {
    id: "scenarios_eval",
    slideNumber: 7,
    tag: "Synthetic Engine & Quantitative Evals",
    title: "10 Hidden Business Scenarios (A–J) & Live Scorecard",
    subtitle:
      "No 'vibe-testing' — deterministic ground-truth scoring across 50,000 simulated users & 180 days of history",
    takeaways: [
      "10/10 planted scenarios detected (100%), 100% root-cause accuracy, 100% precision, 0% FP",
      "0 forbidden actions: agents never paused high-LTV G003-C004 or scaled fraud G002-C019",
      "6/6 Golden ADK 2 ReAct Trajectories verified tool-selection recall & argument invariants",
    ],
    notes: {
      duration: "~2 min",
      openingHook:
        "How do we prove the agents actually understand marketing unit economics instead of flagging every red KPI? We built a realistic mobile gaming simulator with 10 hidden traps.",
      talkingPoints: [
        "Highlight the nuanced 'anti-naive' scenarios: Scenario B (G003-C004) has HIGH CPI but massive 90-day LTV — a naive rule pauses it; our agents recommend controlled scaling. Scenario C (G002-C007) has super-cheap $0.21 CPI but terrible D7/D30 retention — our agents catch the quality trap.",
        "Point to Scenario G (Seasonality Control) and Scenario H (Attribution Lag on G005-C003): proving the agents avoid false alarms during holidays and incomplete attribution windows.",
        "Highlight Scenario I (Traffic Fraud on G002-C019): 63%+ click-to-install ratio and 1.08 events/user flagged for quarantine rather than budget scaling.",
        "Read the verified live run EVAL-EC0CC0C3 at the bottom: 100% detection, 100% root-cause, 0% false positives, ECE 0.099, and 6/6 Golden Trajectories.",
      ],
      demoTip:
        "Show the 'Synthetic Data Lab' tab to prove anyone can regenerate datasets with custom seeds, user counts, and scenario toggles right into BigQuery.",
    },
  },
  {
    id: "security_defense",
    slideNumber: 8,
    tag: "Security-by-Design & Adversarial Red-Teaming",
    title: "4-Layer Defense-in-Depth Architecture",
    subtitle:
      "Hardened via adversarial red-team verification with 38/38 automated security & regression tests passing",
    takeaways: [
      "Zero static GCP keys, zero dangerouslySetInnerHTML, zero SQL regex shortcuts",
      "Lexical-scope sqlglot AST firewall blocks DML, cross-project reads, AI.*/ML.*, @@ & LIMIT 0",
      "Hardened __Host- HttpOnly sessions, jti revocation, session-bound CSRF & per-request nonce CSP",
    ],
    notes: {
      duration: "~90 sec",
      openingHook:
        "Agentic AI introduces new attack surfaces — prompt injection, SQL exfiltration, unauthorized spend actions. We subjected the entire codebase to an adversarial red-team gate.",
      talkingPoints: [
        "Layer 1 (Browser & Edge): Dynamic SSR injects a fresh cryptographic CSP nonce per request plus HSTS, X-Frame-Options: DENY, and a streaming 1 MB payload cap in the BFF.",
        "Layer 2 (Identity & Session): Separate GCP service accounts per tier; HMAC HttpOnly __Host- cookies with revocation and session-bound Double-Submit CSRF; strict Authorization OIDC verification with zero cookie fallback.",
        "Layer 3 (Data & Tool Firewall): Full sqlglot lexical-scope AST inspection enforces single SELECT on allowlisted operational tables only, blocking CTE shadowing, UDFs, and cross-project reads.",
        "Layer 4 (AI Governance): Deterministic Python policy engine validates every recommendation; v1 execution agent is strictly read-only.",
      ],
      demoTip:
        "Cite tests/test_adversarial_regressions.py — all 18 adversarial regression tests plus 20 core platform tests pass continuously.",
    },
  },
  {
    id: "modules_roadmap",
    slideNumber: 9,
    tag: "Platform Capabilities & Roadmap",
    title: "9 Live Application Modules & Production Evolution",
    subtitle:
      "Complete end-to-end analyst workspace deployed live on Cloud Run — ready for customer adoption & API activation",
    takeaways: [
      "All 9 PRD UI modules live with real BigQuery data, charts, drill-down & native HITL dialogs",
      "One-command customer bootstrap (scripts/deploy_gcp.sh) & Terraform IaC ready for any GCP project",
      "Clear phased path to guarded write-enabled ad platform execution (Meta, Google, TikTok APIs)",
    ],
    notes: {
      duration: "~90 sec",
      openingHook:
        "Wrap up by connecting the architecture directly to what marketing teams use every day across all 9 live screens, plus the safe path to Phase 2 automation.",
      talkingPoints: [
        "Walk briefly through the 9 live modules: Executive Dashboard, Live-Streaming AI Analyst Chat, Campaign Explorer (with cohort & creative drill-down), Proactive Insights, Recommendations Center (HITL approve/reject), Research Center, Experiments Center, Synthetic Data Lab, and System Health & Eval Scorecard.",
        "Explain the clean v1 -> v2 roadmap: (1) Enable optional GCP APIs already wired in Terraform (Secret Manager, Cloud Workflows, Cloud Monitoring alert policies), (2) Connect live MMP & ad-network pipelines into BigQuery, (3) Unlock guarded, budget-capped API execution for approved recommendations.",
        "Invite questions and transition immediately into the live Cloud Run demo.",
      ],
      demoTip:
        "Best closing move: click 'Open Live Platform' in the top bar and walk through Dashboard -> Streaming AI Chat -> Campaign Drill-Down -> System Health Scorecard.",
    },
  },
];
