"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  BarChart3,
  CheckSquare,
  Database,
  FlaskConical,
  Globe,
  LogOut,
  MessageSquare,
  Presentation,
  Search,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { AuthUser, UserRole, bffFetch, ensureCsrfToken, setCsrfToken } from "@/lib/api";
import { CampaignExplorerView } from "@/components/CampaignExplorerView";
import { ChatView } from "@/components/ChatView";
import { DashboardView } from "@/components/DashboardView";
import { InsightsView, RecommendationsView } from "@/components/InsightsAndRecommendationsView";
import { ExperimentsCenterView, ResearchCenterView } from "@/components/ResearchAndExperimentsView";
import { SyntheticDataLabView, SystemHealthView } from "@/components/SyntheticLabAndHealthView";

type TabId =
  | "dashboard"
  | "chat"
  | "campaigns"
  | "insights"
  | "recommendations"
  | "research"
  | "experiments"
  | "synthetic"
  | "health";

const NAV_ITEMS: Array<{ id: TabId; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "dashboard", label: "Dashboard", icon: BarChart3 },
  { id: "chat", label: "AI Analyst Chat", icon: MessageSquare },
  { id: "campaigns", label: "Campaign Explorer", icon: Search },
  { id: "insights", label: "Proactive Insights", icon: ShieldAlert },
  { id: "recommendations", label: "Recommendations", icon: CheckSquare },
  { id: "research", label: "Research Center", icon: Globe },
  { id: "experiments", label: "Experiments Center", icon: FlaskConical },
  { id: "synthetic", label: "Synthetic Data Lab", icon: Database },
  { id: "health", label: "System Health", icon: Activity },
];

export default function HomePage() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [activeTab, setActiveTab] = useState<TabId>("dashboard");
  const [dataset, setDataset] = useState("marketing_intelligence");
  const [drillCampaignId, setDrillCampaignId] = useState<string | null>(null);
  const [authError, setAuthError] = useState("");
  const [signingIn, setSigningIn] = useState(false);

  useEffect(() => {
    bffFetch<{ authenticated: boolean; user: AuthUser; csrf_token: string }>("auth/me")
      .then((res) => {
        setUser(res.user);
        setCsrfToken(res.csrf_token);
      })
      .catch(() => {
        setUser(null);
        // Proactively replace any stale session-bound CSRF cookie with a fresh preauth token
        ensureCsrfToken(true).catch(() => {});
      })
      .finally(() => setCheckingAuth(false));
  }, []);

  async function signInAsRole(role: UserRole) {
    setSigningIn(true);
    setAuthError("");
    try {
      const preauthCsrf = await ensureCsrfToken(true);
      const res = await bffFetch<{ authenticated: boolean; user: AuthUser; csrf_token: string }>(
        "auth/login",
        {
          method: "POST",
          body: { demo_role: role },
          csrfToken: preauthCsrf,
        }
      );
      setCsrfToken(res.csrf_token);
      setUser(res.user);
    } catch (e) {
      setAuthError(e instanceof Error ? e.message : "Sign-in failed");
    } finally {
      setSigningIn(false);
    }
  }

  async function handleLogout() {
    try {
      await bffFetch("auth/logout", { method: "POST", body: {} });
    } catch {
      // Clear local session state regardless
    }
    setUser(null);
    setCsrfToken("");
    // Secure Web Frontend guideline: full reload clears in-memory state and cache
    window.location.href = "/";
  }

  function handleSelectCampaign(campaignId: string) {
    setDrillCampaignId(campaignId);
    setActiveTab("campaigns");
  }

  if (checkingAuth) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6">
        <div className="surface-card p-6 text-sm">Verifying authenticated session…</div>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6">
        <div className="surface-card p-8 max-w-lg w-full space-y-5">
          <div className="flex items-center gap-2.5">
            <Sparkles className="w-7 h-7 text-blue-500" />
            <div>
              <h1 className="text-xl font-bold">Agentic Marketing Intelligence</h1>
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                Google ADK 2 · Vertex AI Gemini 4 Hydrogen · BigQuery Warehouse
              </p>
            </div>
          </div>

          <p className="text-sm leading-relaxed" style={{ color: "var(--text-muted)" }}>
            Select an RBAC workspace role to start an authenticated session protected by hardened{" "}
            <code>HttpOnly</code> cookies and session-bound Double-Submit CSRF tokens.
          </p>

          {authError && <div className="text-xs text-red-500">{authError}</div>}

          <div className="grid grid-cols-1 gap-2.5">
            <button
              type="button"
              disabled={signingIn}
              onClick={() => signInAsRole("admin")}
              className="p-3.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-left cursor-pointer transition-colors"
            >
              <div className="font-semibold text-sm">Sign in as Platform Admin (Full Access)</div>
              <div className="text-xs opacity-90">Dashboards, AI Analyst, Workflows, Recommendations, Synthetic Data Lab &amp; System Health</div>
            </button>
            <button
              type="button"
              disabled={signingIn}
              onClick={() => signInAsRole("analyst")}
              className="p-3.5 rounded-xl border text-left hover:border-blue-500 cursor-pointer transition-colors"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <div className="font-semibold text-sm">Sign in as Lead Marketing Analyst</div>
              <div className="text-xs" style={{ color: "var(--text-muted)" }}>AI Analyst, Run Workflows, Approve/Reject Recommendations, Research &amp; Experiments</div>
            </button>
            <button
              type="button"
              disabled={signingIn}
              onClick={() => signInAsRole("viewer")}
              className="p-3.5 rounded-xl border text-left hover:border-blue-500 cursor-pointer transition-colors"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <div className="font-semibold text-sm">Sign in as Executive Viewer (Read-Only)</div>
              <div className="text-xs" style={{ color: "var(--text-muted)" }}>Inspect dashboards, campaigns, insights, recommendations, chat &amp; evaluation results</div>
            </button>
          </div>

          <div className="pt-2 border-t flex items-center justify-between text-xs" style={{ borderColor: "var(--border-subtle)" }}>
            <span style={{ color: "var(--text-muted)" }}>Presenting the architecture?</span>
            <Link
              href="/presentation"
              className="inline-flex items-center gap-1.5 font-semibold text-blue-600 dark:text-blue-400 hover:underline"
            >
              <Presentation className="w-3.5 h-3.5" />
              Architecture Deck
            </Link>
          </div>
        </div>
      </main>
    );
  }

  return (
    <div className="min-h-screen flex flex-col md:flex-row">
      <aside
        className="w-full md:w-64 shrink-0 border-b md:border-b-0 md:border-r p-4 flex flex-col gap-4"
        style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}
      >
        <div className="flex items-center gap-2">
          <Sparkles className="w-6 h-6 text-blue-500 shrink-0" />
          <div>
            <div className="font-bold text-sm leading-tight">Marketing Intelligence</div>
            <div className="text-[11px]" style={{ color: "var(--text-muted)" }}>
              ADK 2 · Gemini 4 Hydrogen
            </div>
          </div>
        </div>

        <label className="text-xs space-y-1">
          <span style={{ color: "var(--text-muted)" }}>Active BigQuery Dataset</span>
          <select
            value={dataset}
            onChange={(e) => setDataset(e.target.value)}
            className="w-full px-2.5 py-1.5 rounded-lg border text-xs"
            style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
          >
            <option value="marketing_intelligence">marketing_intelligence</option>
            <option value="marketing_intelligence_demo">marketing_intelligence_demo</option>
          </select>
        </label>

        <nav aria-label="Platform sections" className="flex md:flex-col gap-1 overflow-x-auto md:overflow-visible">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => setActiveTab(item.id)}
                className={`flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium whitespace-nowrap cursor-pointer transition-colors ${
                  active ? "bg-blue-600 text-white" : "hover:bg-blue-600/10"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {item.label}
              </button>
            );
          })}
          <Link
            href="/presentation"
            className="flex items-center gap-2.5 px-3 py-2 mt-1 rounded-lg text-xs font-medium whitespace-nowrap border hover:border-blue-500 transition-colors"
            style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
          >
            <Presentation className="w-4 h-4 shrink-0 text-blue-500" />
            Architecture Deck
          </Link>
        </nav>

        <div className="mt-auto pt-3 border-t flex items-center justify-between gap-2 text-xs" style={{ borderColor: "var(--border-subtle)" }}>
          <div className="truncate">
            <div className="font-semibold truncate">{user.display_name}</div>
            <div className="uppercase text-[10px]" style={{ color: "var(--text-muted)" }}>
              Role: {user.role}
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            className="p-2 rounded-lg border hover:border-red-500 hover:text-red-500 cursor-pointer"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-4 md:p-6 max-w-7xl w-full mx-auto overflow-x-hidden">
        {activeTab === "dashboard" && (
          <DashboardView dataset={dataset} onSelectCampaign={handleSelectCampaign} />
        )}
        {activeTab === "chat" && <ChatView onSelectCampaign={handleSelectCampaign} />}
        {activeTab === "campaigns" && (
          <CampaignExplorerView dataset={dataset} initialCampaignId={drillCampaignId} />
        )}
        {activeTab === "insights" && (
          <InsightsView dataset={dataset} user={user} onSelectCampaign={handleSelectCampaign} />
        )}
        {activeTab === "recommendations" && (
          <RecommendationsView dataset={dataset} user={user} onSelectCampaign={handleSelectCampaign} />
        )}
        {activeTab === "research" && (
          <ResearchCenterView dataset={dataset} user={user} onSelectCampaign={handleSelectCampaign} />
        )}
        {activeTab === "experiments" && (
          <ExperimentsCenterView dataset={dataset} user={user} onSelectCampaign={handleSelectCampaign} />
        )}
        {activeTab === "synthetic" && <SyntheticDataLabView user={user} />}
        {activeTab === "health" && <SystemHealthView dataset={dataset} />}
      </main>
    </div>
  );
}
