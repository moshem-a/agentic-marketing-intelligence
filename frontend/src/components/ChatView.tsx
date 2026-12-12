"use client";

import { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  Loader2,
  Send,
  Sparkles,
  Square,
} from "lucide-react";
import { bffStreamSse } from "@/lib/api";
import { MarkdownRenderer } from "./MarkdownRenderer";

interface Props {
  onSelectCampaign: (campaignId: string) => void;
}

interface ProcessStep {
  id: string;
  kind: "status" | "tool";
  label: string;
  tool?: string;
  summary?: string;
  status: "running" | "done";
  durationMs?: number;
}

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
  activePhase?: string;
  steps?: ProcessStep[];
  stepsExpanded?: boolean;
  elapsedMs?: number;
  meta?: {
    model_identifier: string;
    reasoning_level: string;
    campaign_ids: string[];
    source_tables: string[];
    tool_calls: Array<{ tool: string }>;
    data_freshness: { latest_data_date?: string; dataset?: string };
    usage: { total_tokens: number; latency_ms: number };
    trace_id: string;
  };
}

interface SseEvent {
  type: "status" | "tool_start" | "tool_end" | "delta" | "done" | "error";
  step_id?: string;
  phase?: string;
  label?: string;
  done?: boolean;
  tool?: string;
  summary?: string;
  duration_ms?: number;
  elapsed_ms?: number;
  text?: string;
  detail?: string;
  // done payload fields
  answer?: string;
  model_identifier?: string;
  reasoning_level?: string;
  campaign_ids?: string[];
  source_tables?: string[];
  tool_calls?: Array<{ tool: string }>;
  data_freshness?: { latest_data_date?: string; dataset?: string };
  usage?: { total_tokens: number; latency_ms: number };
  trace_id?: string;
}

const SUGGESTED_PROMPTS = [
  "Which campaigns should we stop and why?",
  "Find campaigns with high CPI but strong long-term profitability.",
  "Which creatives are showing fatigue right now?",
  "Compare Meta Ads and Google Ads performance.",
  "Where should we allocate an additional $20,000 budget?",
  "What are the most important anomalies and attribution issues detected?",
];

export function ChatView({ onSelectCampaign }: Props) {
  const [sessionId] = useState(() => `sess-${Math.random().toString(36).slice(2, 10)}`);
  const [reasoningLevel, setReasoningLevel] = useState<"LOW" | "MEDIUM" | "HIGH" | "XHIGH">("MEDIUM");
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [liveElapsedMs, setLiveElapsedMs] = useState(0);

  const abortRef = useRef<AbortController | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const startTimeRef = useRef<number>(0);

  // Smooth live stopwatch while streaming so the user always sees real-time progress
  useEffect(() => {
    if (!sending) return;
    startTimeRef.current = performance.now();
    setLiveElapsedMs(0);
    const id = window.setInterval(() => {
      setLiveElapsedMs(Math.round(performance.now() - startTimeRef.current));
    }, 100);
    return () => window.clearInterval(id);
  }, [sending]);

  // Keep newest streamed tokens/steps cleanly scrolled into view
  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 220;
    if (sending || nearBottom) {
      el.scrollTop = el.scrollHeight;
    }
  }, [turns, sending]);

  function stopStreaming() {
    abortRef.current?.abort();
  }

  function toggleSteps(turnId: string) {
    setTurns((prev) =>
      prev.map((t) => (t.id === turnId ? { ...t, stepsExpanded: !t.stepsExpanded } : t))
    );
  }

  async function sendMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setError("");
    setInput("");
    setSending(true);

    const userTurnId = `u-${Date.now()}`;
    const assistantTurnId = `a-${Date.now() + 1}`;
    const controller = new AbortController();
    abortRef.current = controller;

    setTurns((prev) => [
      ...prev,
      { id: userTurnId, role: "user", content: trimmed },
      {
        id: assistantTurnId,
        role: "assistant",
        content: "",
        streaming: true,
        activePhase: "Sending question to Google ADK 2 Orchestrator…",
        steps: [
          {
            id: "boot",
            kind: "status",
            label: "Initializing ADK 2 session & BigQuery connection…",
            status: "running",
          },
        ],
        stepsExpanded: true,
      },
    ]);

    const updateAssistant = (updater: (t: ChatTurn) => ChatTurn) => {
      setTurns((prev) => prev.map((t) => (t.id === assistantTurnId ? updater(t) : t)));
    };

    try {
      await bffStreamSse<SseEvent>("chat/stream", {
        body: {
          session_id: sessionId,
          message: trimmed,
          reasoning_level: reasoningLevel,
        },
        signal: controller.signal,
        onEvent: (ev) => {
          if (ev.type === "status") {
            const stepId = ev.step_id || `st-${Date.now()}`;
            const label = ev.label || "Processing…";
            const isDone = Boolean(ev.done);
            updateAssistant((t) => {
              const prevSteps = (t.steps || []).filter((s) => s.id !== "boot");
              // Mark earlier status steps as done when advancing phases
              const updated = prevSteps.map((s) =>
                s.kind === "status" && s.id !== stepId ? { ...s, status: "done" as const } : s
              );
              const existingIdx = updated.findIndex((s) => s.id === stepId);
              const nextStep: ProcessStep = {
                id: stepId,
                kind: "status",
                label,
                status: isDone ? "done" : "running",
              };
              if (existingIdx >= 0) {
                updated[existingIdx] = nextStep;
              } else {
                updated.push(nextStep);
              }
              return {
                ...t,
                activePhase: label,
                steps: updated,
                elapsedMs: ev.elapsed_ms ?? t.elapsedMs,
              };
            });
          } else if (ev.type === "tool_start") {
            const stepId = ev.step_id || `tool-${Date.now()}`;
            const label = ev.label || `Executing ${ev.tool || "tool"}`;
            updateAssistant((t) => {
              const prevSteps = (t.steps || [])
                .filter((s) => s.id !== "boot")
                .map((s) => (s.kind === "status" ? { ...s, status: "done" as const } : s));
              prevSteps.push({
                id: stepId,
                kind: "tool",
                tool: ev.tool,
                label,
                status: "running",
              });
              return {
                ...t,
                activePhase: label,
                steps: prevSteps,
                elapsedMs: ev.elapsed_ms ?? t.elapsedMs,
              };
            });
          } else if (ev.type === "tool_end") {
            const stepId = ev.step_id;
            updateAssistant((t) => {
              const updated = (t.steps || []).map((s) =>
                s.id === stepId || (ev.tool && s.tool === ev.tool && s.status === "running")
                  ? {
                      ...s,
                      status: "done" as const,
                      summary: ev.summary || "Completed",
                      durationMs: ev.duration_ms,
                    }
                  : s
              );
              return {
                ...t,
                activePhase: `Received data from ${ev.tool || "BigQuery"} — reasoning next step…`,
                steps: updated,
                elapsedMs: ev.elapsed_ms ?? t.elapsedMs,
              };
            });
          } else if (ev.type === "delta" && ev.text) {
            const chunk = ev.text;
            updateAssistant((t) => ({
              ...t,
              activePhase: "Writing grounded response live…",
              content: t.content + chunk,
            }));
          } else if (ev.type === "done") {
            const finalElapsed = Math.round(performance.now() - startTimeRef.current);
            updateAssistant((t) => ({
              ...t,
              content: t.content.trim() ? t.content : ev.answer || "",
              streaming: false,
              activePhase: undefined,
              stepsExpanded: false,
              elapsedMs: finalElapsed,
              steps: (t.steps || [])
                .filter((s) => s.id !== "boot")
                .map((s) => ({ ...s, status: "done" as const })),
              meta: {
                model_identifier: ev.model_identifier || "gemini-4-hydrogen",
                reasoning_level: ev.reasoning_level || reasoningLevel,
                campaign_ids: ev.campaign_ids || [],
                source_tables: ev.source_tables || [],
                tool_calls: ev.tool_calls || [],
                data_freshness: ev.data_freshness || {},
                usage: ev.usage || { total_tokens: 0, latency_ms: finalElapsed },
                trace_id: ev.trace_id || "",
              },
            }));
          } else if (ev.type === "error") {
            setError(ev.detail || "Failed to complete streamed response.");
            updateAssistant((t) => ({
              ...t,
              streaming: false,
              activePhase: undefined,
              steps: (t.steps || []).map((s) => ({ ...s, status: "done" as const })),
            }));
          }
        },
      });
    } catch (e) {
      const isAbort = e instanceof DOMException && e.name === "AbortError";
      if (isAbort) {
        updateAssistant((t) => ({
          ...t,
          streaming: false,
          activePhase: undefined,
          content: t.content
            ? `${t.content}\n\n*(Generation stopped by user)*`
            : "*(Generation stopped by user)*",
          steps: (t.steps || []).map((s) => ({ ...s, status: "done" as const })),
        }));
      } else {
        setError(e instanceof Error ? e.message : "Failed to reach AI Analyst");
        updateAssistant((t) => ({
          ...t,
          streaming: false,
          activePhase: undefined,
          content: t.content || "Unable to complete the analytical stream. Please retry.",
        }));
      }
    } finally {
      abortRef.current = null;
      setSending(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-blue-500" />
            AI Marketing Analyst (Google ADK 2 · Gemini 4 Hydrogen)
          </h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-muted)" }}>
            Live streaming execution trace · Real-time BigQuery tools · Progressive Markdown &amp; clickable campaign drill-down
          </p>
        </div>
        <label className="flex items-center gap-2 text-xs font-medium">
          <span>Reasoning Level:</span>
          <select
            value={reasoningLevel}
            onChange={(e) => setReasoningLevel(e.target.value as "LOW" | "MEDIUM" | "HIGH" | "XHIGH")}
            className="px-2.5 py-1.5 rounded-lg border text-xs"
            style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}
          >
            <option value="LOW">LOW (Fast)</option>
            <option value="MEDIUM">MEDIUM (Balanced)</option>
            <option value="HIGH">HIGH (Deep Investigation)</option>
            <option value="XHIGH">XHIGH (Maximum Reasoning)</option>
          </select>
        </label>
      </div>

      <div className="flex flex-wrap gap-2">
        {SUGGESTED_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={sending}
            onClick={() => sendMessage(q)}
            className="text-xs px-3 py-1.5 rounded-full border hover:border-blue-500 disabled:opacity-50 cursor-pointer transition-colors"
            style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}
          >
            {q}
          </button>
        ))}
      </div>

      <div
        ref={scrollRef}
        className="surface-card p-4 min-h-[380px] max-h-[64vh] overflow-y-auto overflow-x-hidden space-y-4"
      >
        {turns.length === 0 && (
          <div className="text-sm py-12 text-center" style={{ color: "var(--text-muted)" }}>
            Ask any analytical question about campaigns, creatives, ROAS, LTV, anomalies, or budget allocation.
            Watch each live BigQuery tool execute step-by-step while Gemini 4 Hydrogen streams the answer in real time.
          </div>
        )}

        {turns.map((turn) => {
          const toolCount = (turn.steps || []).filter((s) => s.kind === "tool").length;
          const displaySec = (
            (turn.streaming ? liveElapsedMs : turn.meta?.usage.latency_ms ?? turn.elapsedMs ?? 0) / 1000
          ).toFixed(1);

          return (
            <div
              key={turn.id}
              className={`p-3.5 rounded-xl text-sm min-w-0 ${
                turn.role === "user"
                  ? "bg-blue-600 text-white ml-auto max-w-[80%]"
                  : "border w-full max-w-full overflow-hidden space-y-3"
              }`}
              style={
                turn.role === "assistant"
                  ? { borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }
                  : undefined
              }
            >
              {turn.role === "user" ? (
                <div className="whitespace-pre-wrap leading-relaxed">{turn.content}</div>
              ) : (
                <>
                  {/* Live / Collapsible ADK 2 Processing Pipeline Panel */}
                  {turn.steps && turn.steps.length > 0 && (
                    <div
                      className="rounded-lg border text-xs overflow-hidden"
                      style={{
                        borderColor: turn.streaming ? "rgb(37 99 235 / 0.4)" : "var(--border-subtle)",
                        backgroundColor: "var(--bg-surface)",
                      }}
                    >
                      <button
                        type="button"
                        onClick={() => toggleSteps(turn.id)}
                        className="w-full px-3 py-2 flex items-center justify-between gap-2 text-left cursor-pointer hover:opacity-90"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          {turn.streaming ? (
                            <Loader2 className="w-3.5 h-3.5 text-blue-500 animate-spin shrink-0" />
                          ) : (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                          )}
                          <span className="font-semibold truncate">
                            {turn.streaming
                              ? turn.activePhase || "Processing with Google ADK 2…"
                              : `Completed ${toolCount} BigQuery tool${toolCount === 1 ? "" : "s"} · ADK 2 Execution Trace`}
                          </span>
                        </div>
                        <div className="flex items-center gap-2 shrink-0" style={{ color: "var(--text-muted)" }}>
                          <span className="font-mono text-[11px]">{displaySec}s</span>
                          {turn.stepsExpanded ? (
                            <ChevronUp className="w-3.5 h-3.5" />
                          ) : (
                            <ChevronDown className="w-3.5 h-3.5" />
                          )}
                        </div>
                      </button>

                      {turn.stepsExpanded && (
                        <div
                          className="px-3 pb-2.5 pt-1.5 border-t space-y-1.5"
                          style={{ borderColor: "var(--border-subtle)" }}
                        >
                          {turn.steps.map((step) => (
                            <div key={step.id} className="flex items-start justify-between gap-2 text-[11.5px]">
                              <div className="flex items-start gap-2 min-w-0">
                                {step.status === "running" ? (
                                  <Loader2 className="w-3.5 h-3.5 text-blue-500 animate-spin shrink-0 mt-0.5" />
                                ) : step.kind === "tool" ? (
                                  <Database className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" />
                                ) : (
                                  <Cpu className="w-3.5 h-3.5 text-blue-500 shrink-0 mt-0.5" />
                                )}
                                <div className="min-w-0">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    {step.tool && (
                                      <code
                                        className="px-1.5 py-0.2 rounded font-mono text-[10.5px] font-semibold text-blue-600 dark:text-blue-400"
                                        style={{ backgroundColor: "var(--bg-elevated)" }}
                                      >
                                        {step.tool}
                                      </code>
                                    )}
                                    <span style={{ color: "var(--text-primary)" }}>{step.label}</span>
                                  </div>
                                  {step.summary && (
                                    <div className="text-[11px] mt-0.5" style={{ color: "var(--text-muted)" }}>
                                      → {step.summary}
                                    </div>
                                  )}
                                </div>
                              </div>
                              {step.durationMs !== undefined && (
                                <span className="font-mono text-[10.5px] shrink-0" style={{ color: "var(--text-muted)" }}>
                                  {step.durationMs}ms
                                </span>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Progressive Streamed Markdown Content */}
                  {turn.content && (
                    <div className="min-w-0">
                      <MarkdownRenderer content={turn.content} onSelectCampaign={onSelectCampaign} />
                      {turn.streaming && (
                        <div className="mt-2 inline-flex items-center gap-1.5 text-[11px] font-medium text-blue-500">
                          <span className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
                          Streaming live from Gemini 4 Hydrogen…
                        </div>
                      )}
                    </div>
                  )}

                  {/* Final Metadata & Clickable Campaign Drill-Down Pills */}
                  {turn.meta && (
                    <div
                      className="pt-2.5 border-t space-y-2 text-xs"
                      style={{ borderColor: "var(--border-subtle)", color: "var(--text-muted)" }}
                    >
                      <div className="flex flex-wrap gap-2">
                        <span>
                          Model: <strong>{turn.meta.model_identifier}</strong> ({turn.meta.reasoning_level})
                        </span>
                        <span>· Freshness: {turn.meta.data_freshness.latest_data_date || "live"}</span>
                        <span>· Tokens: {turn.meta.usage.total_tokens.toLocaleString()}</span>
                        <span>· Latency: {Math.round(turn.meta.usage.latency_ms)}ms</span>
                        {turn.meta.tool_calls.length > 0 && (
                          <span>· Tools: {turn.meta.tool_calls.map((t) => t.tool).join(", ")}</span>
                        )}
                      </div>
                      {turn.meta.campaign_ids.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span>Drill down:</span>
                          {turn.meta.campaign_ids.map((cid) => (
                            <button
                              key={cid}
                              type="button"
                              onClick={() => onSelectCampaign(cid)}
                              className="px-2 py-0.5 rounded bg-blue-600/15 text-blue-500 font-medium hover:bg-blue-600/25 cursor-pointer"
                            >
                              {cid}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          );
        })}
      </div>

      {error && <div className="text-xs text-red-500">{error}</div>}

      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage(input);
        }}
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask the AI Marketing Analyst (e.g., Why did ROAS drop on G001-C001?)…"
          maxLength={2000}
          className="flex-1 px-3.5 py-2.5 rounded-xl border text-sm"
          style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}
        />
        {sending ? (
          <button
            type="button"
            onClick={stopStreaming}
            className="px-4 py-2.5 rounded-xl bg-red-600 hover:bg-red-700 text-white text-sm font-medium flex items-center gap-1.5 cursor-pointer"
          >
            <Square className="w-3.5 h-3.5 fill-current" />
            Stop
          </button>
        ) : (
          <button
            type="submit"
            disabled={!input.trim()}
            className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-medium flex items-center gap-1.5 cursor-pointer"
          >
            <Send className="w-4 h-4" />
            Ask
          </button>
        )}
      </form>
    </div>
  );
}
