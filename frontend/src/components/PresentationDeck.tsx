"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  Clock,
  ExternalLink,
  Eye,
  EyeOff,
  LayoutGrid,
  Lightbulb,
  Maximize2,
  Mic,
  Minimize2,
  Moon,
  Printer,
  Sparkles,
  Sun,
} from "lucide-react";
import { PRESENTATION_SLIDES, PresentationSlide } from "./presentation/slidesData";
import { SlideDiagram } from "./presentation/SlideDiagrams";

type DeckTheme = "auto" | "light" | "dark";

export function PresentationDeck() {
  const [showNotes, setShowNotes] = useState<boolean>(true);
  const [slideIdx, setSlideIdx] = useState<number>(0);
  const [showGrid, setShowGrid] = useState<boolean>(false);
  const [theme, setTheme] = useState<DeckTheme>("auto");
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const deckRef = useRef<HTMLDivElement>(null);

  const total = PRESENTATION_SLIDES.length;
  const current: PresentationSlide = PRESENTATION_SLIDES[slideIdx];

  const goNext = useCallback(() => {
    setSlideIdx((i) => Math.min(total - 1, i + 1));
  }, [total]);

  const goPrev = useCallback(() => {
    setSlideIdx((i) => Math.max(0, i - 1));
  }, []);

  const toggleFullscreen = useCallback(() => {
    if (typeof document === "undefined") return;
    if (!document.fullscreenElement && deckRef.current) {
      deckRef.current.requestFullscreen?.().catch(() => {});
    } else if (document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", onFsChange);
    return () => document.removeEventListener("fullscreenchange", onFsChange);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;

      if (e.key === "ArrowRight" || e.key === " " || e.key === "PageDown") {
        e.preventDefault();
        goNext();
      } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
        e.preventDefault();
        goPrev();
      } else if (e.key === "n" || e.key === "N") {
        e.preventDefault();
        setShowNotes((v) => !v);
      } else if (e.key === "g" || e.key === "G") {
        e.preventDefault();
        setShowGrid((v) => !v);
      } else if (e.key === "f" || e.key === "F") {
        e.preventDefault();
        toggleFullscreen();
      } else if (e.key === "Escape" && showGrid) {
        setShowGrid(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [goNext, goPrev, showGrid, toggleFullscreen]);

  function cycleTheme() {
    setTheme((cur) => (cur === "auto" ? "dark" : cur === "dark" ? "light" : "auto"));
  }

  function renderSlideCard(slide: PresentationSlide, isPrintCopy = false) {
    return (
      <article
        key={isPrintCopy ? `print-${slide.id}` : slide.id}
        className={`surface-card p-5 md:p-7 flex flex-col justify-between gap-4 shadow-sm ${
          isPrintCopy ? "deck-print-slide mb-6" : ""
        }`}
      >
        <header
          className="flex flex-wrap items-start justify-between gap-3 border-b pb-3.5"
          style={{ borderColor: "var(--border-subtle)" }}
        >
          <div className="space-y-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-blue-600/15 text-blue-600 dark:text-blue-400">
                {String(slide.slideNumber).padStart(2, "0")} / {String(total).padStart(2, "0")}
              </span>
              <span
                className="text-xs font-semibold uppercase tracking-wide"
                style={{ color: "var(--text-muted)" }}
              >
                {slide.tag}
              </span>
            </div>
            <h1 className="text-xl md:text-2xl font-extrabold tracking-tight leading-tight">
              {slide.title}
            </h1>
            <p className="text-xs md:text-sm" style={{ color: "var(--text-muted)" }}>
              {slide.subtitle}
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span
              className="text-[11px] font-semibold px-2.5 py-1 rounded-lg border"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-elevated)",
                color: "var(--text-muted)",
              }}
            >
              ADK 2 · Gemini 4 Hydrogen · BigQuery
            </span>
          </div>
        </header>

        <section className="my-1">
          <SlideDiagram slideId={slide.id} />
        </section>

        <footer
          className="pt-3 border-t grid grid-cols-1 md:grid-cols-3 gap-2.5"
          style={{ borderColor: "var(--border-subtle)" }}
        >
          {slide.takeaways.map((point, idx) => (
            <div
              key={idx}
              className="rounded-lg px-3 py-2 text-xs leading-snug border flex items-start gap-2"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <span className="w-4 h-4 rounded-full bg-blue-600/15 text-blue-500 text-[10px] font-extrabold flex items-center justify-center shrink-0 mt-0.5">
                {idx + 1}
              </span>
              <span>{point}</span>
            </div>
          ))}
        </footer>

        {showNotes && (
          <aside
            aria-label="Speaker Notes"
            className="mt-1 rounded-xl border p-4 space-y-3"
            style={{
              borderColor: "rgb(245 158 11 / 0.4)",
              backgroundColor: "rgb(245 158 11 / 0.06)",
            }}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wide text-amber-600 dark:text-amber-400">
                <Mic className="w-4 h-4" />
                Speaker Notes (Presenter Mode)
              </div>
              <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-600 dark:text-amber-400">
                <Clock className="w-3.5 h-3.5" />
                {slide.notes.duration}
              </div>
            </div>

            <p className="text-xs md:text-sm font-medium leading-relaxed">
              {slide.notes.openingHook}
            </p>

            <ul className="space-y-1.5 text-xs leading-relaxed">
              {slide.notes.talkingPoints.map((tp, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-amber-500 font-bold">•</span>
                  <span>{tp}</span>
                </li>
              ))}
            </ul>

            <div
              className="rounded-lg border px-3 py-2 text-xs flex items-start gap-2"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}
            >
              <Lightbulb className="w-4 h-4 text-blue-500 shrink-0 mt-0.5" />
              <div>
                <span className="font-bold text-blue-500">Live Demo / Q&amp;A Cue: </span>
                <span>{slide.notes.demoTip}</span>
              </div>
            </div>
          </aside>
        )}
      </article>
    );
  }

  return (
    <div
      ref={deckRef}
      dir="ltr"
      lang="en"
      data-deck-theme={theme === "auto" ? undefined : theme}
      className="min-h-screen flex flex-col transition-colors"
      style={{ backgroundColor: "var(--bg-page)", color: "var(--text-primary)" }}
    >
      <header
        className="no-print sticky top-0 z-30 border-b px-4 py-2.5 backdrop-blur-md"
        style={{
          borderColor: "var(--border-subtle)",
          backgroundColor: "color-mix(in srgb, var(--bg-surface) 92%, transparent)",
        }}
      >
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-blue-500 shrink-0" />
              <div>
                <div className="text-sm font-bold leading-tight">System Architecture Deck</div>
                <div className="text-[11px]" style={{ color: "var(--text-muted)" }}>
                  Agentic Marketing Intelligence Platform
                </div>
              </div>
            </div>

            <Link
              href="/"
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium hover:border-blue-500 transition-colors"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <ExternalLink className="w-3.5 h-3.5 text-blue-500" />
              Open Live Platform
            </Link>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Speaker notes mode"
              className="inline-flex rounded-lg border p-0.5 text-xs font-semibold"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <button
                type="button"
                onClick={() => setShowNotes(true)}
                aria-pressed={showNotes}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md cursor-pointer transition-colors ${
                  showNotes ? "bg-blue-600 text-white" : ""
                }`}
              >
                <Eye className="w-3.5 h-3.5" />
                With Speaker Notes
              </button>
              <button
                type="button"
                onClick={() => setShowNotes(false)}
                aria-pressed={!showNotes}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md cursor-pointer transition-colors ${
                  !showNotes ? "bg-blue-600 text-white" : ""
                }`}
              >
                <EyeOff className="w-3.5 h-3.5" />
                Clean Mode (No Notes)
              </button>
            </div>

            <button
              type="button"
              onClick={() => setShowGrid((v) => !v)}
              title="All slides overview (G)"
              className={`p-1.5 rounded-lg border cursor-pointer transition-colors ${
                showGrid ? "bg-blue-600 text-white border-blue-600" : "hover:border-blue-500"
              }`}
              style={
                showGrid
                  ? undefined
                  : { borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }
              }
            >
              <LayoutGrid className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={cycleTheme}
              title={`Theme: ${theme}`}
              className="p-1.5 rounded-lg border hover:border-blue-500 cursor-pointer transition-colors"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              {theme === "dark" ? (
                <Moon className="w-4 h-4 text-blue-400" />
              ) : (
                <Sun className="w-4 h-4 text-amber-500" />
              )}
            </button>

            <button
              type="button"
              onClick={() => window.print()}
              title="Print / Save PDF (All slides)"
              className="p-1.5 rounded-lg border hover:border-blue-500 cursor-pointer transition-colors"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <Printer className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={toggleFullscreen}
              title="Fullscreen (F)"
              className="p-1.5 rounded-lg border hover:border-blue-500 cursor-pointer transition-colors"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </header>

      <main className="no-print flex-1 w-full max-w-7xl mx-auto px-4 py-5 flex flex-col justify-center">
        {showGrid ? (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold">All 9 Architecture Slides</h2>
              <button
                type="button"
                onClick={() => setShowGrid(false)}
                className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold cursor-pointer"
              >
                Back to Slide
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
              {PRESENTATION_SLIDES.map((s, idx) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => {
                    setSlideIdx(idx);
                    setShowGrid(false);
                  }}
                  className={`surface-card p-4 text-start hover:border-blue-500 cursor-pointer transition-colors ${
                    idx === slideIdx ? "ring-2 ring-blue-500" : ""
                  }`}
                >
                  <div className="flex items-center justify-between text-xs mb-1.5">
                    <span className="font-extrabold text-blue-500">
                      {String(s.slideNumber).padStart(2, "0")}
                    </span>
                    <span style={{ color: "var(--text-muted)" }}>{s.notes.duration}</span>
                  </div>
                  <div className="font-bold text-sm leading-snug">{s.title}</div>
                  <div className="text-xs mt-1 line-clamp-2" style={{ color: "var(--text-muted)" }}>
                    {s.subtitle}
                  </div>
                </button>
              ))}
            </div>
          </div>
        ) : (
          renderSlideCard(current, false)
        )}
      </main>

      <div className="hidden print:block p-4">
        {PRESENTATION_SLIDES.map((s) => renderSlideCard(s, true))}
      </div>

      <footer
        className="no-print sticky bottom-0 z-20 border-t px-4 py-2.5"
        style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-surface)" }}
      >
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={goPrev}
              disabled={slideIdx === 0}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-semibold disabled:opacity-40 hover:border-blue-500 cursor-pointer transition-colors"
              style={{ borderColor: "var(--border-subtle)", backgroundColor: "var(--bg-elevated)" }}
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Previous
            </button>
            <button
              type="button"
              onClick={goNext}
              disabled={slideIdx === total - 1}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white text-xs font-semibold cursor-pointer transition-colors"
            >
              Next
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="flex items-center gap-1.5" role="tablist" aria-label="Slide navigation">
            {PRESENTATION_SLIDES.map((s, idx) => (
              <button
                key={s.id}
                type="button"
                role="tab"
                aria-selected={idx === slideIdx}
                title={`${s.slideNumber}. ${s.title}`}
                onClick={() => {
                  setSlideIdx(idx);
                  setShowGrid(false);
                }}
                className={`h-2.5 rounded-full cursor-pointer transition-all ${
                  idx === slideIdx ? "w-7 bg-blue-600" : "w-2.5 bg-slate-400/40 hover:bg-blue-500/60"
                }`}
              />
            ))}
          </div>

          <div className="hidden md:flex items-center gap-2 text-[11px]" style={{ color: "var(--text-muted)" }}>
            <span>Keys: Arrows navigate · N notes · G grid · F fullscreen</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
