"use client";

import React from "react";
import { Scales, Database, ChartBar, Graph } from "@phosphor-icons/react";
import { HealthStatus } from "@/types";

interface HeaderProps {
  health: HealthStatus | null;
  retrievalMode: string;
  setRetrievalMode: (mode: string) => void;
  onOpenBenchmark: () => void;
}

export function Header({
  health,
  retrievalMode,
  setRetrievalMode,
  onOpenBenchmark,
}: HeaderProps) {
  return (
    <header className="border-b border-border-subtle bg-surface/80 backdrop-blur-md sticky top-0 z-30">
      <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
            <Scales size={20} weight="bold" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-semibold text-base tracking-tight text-white font-sans">
                THEMIS
              </span>
              <span className="text-[11px] font-mono uppercase px-1.5 py-0.5 rounded bg-emerald-950/60 text-emerald-400 border border-emerald-800/40">
                VietLegal GraphRAG
              </span>
            </div>
            <p className="text-xs text-muted-foreground hidden sm:block">
              Tra cứu & Hỏi đáp Pháp luật Căn cứ Bằng chứng
            </p>
          </div>
        </div>

        {/* Database Stats & Controls */}
        <div className="flex items-center gap-3">
          {/* Live DB Badge */}
          <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-surface-hover border border-border-subtle text-xs text-muted-foreground">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            <Database size={14} className="text-muted" />
            <span>
              <strong className="text-foreground font-mono font-medium">
                {health ? health.chunks_count : "473"}
              </strong>{" "}
              chunks ·{" "}
              <strong className="text-foreground font-mono font-medium">
                {health ? health.entities_count : "1,559"}
              </strong>{" "}
              thực thể
            </span>
          </div>

          {/* Mode Switcher */}
          <div className="flex items-center p-1 bg-surface-hover rounded-lg border border-border-subtle text-xs">
            <button
              onClick={() => setRetrievalMode("vector_cypher")}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition-all font-medium ${
                retrievalMode === "vector_cypher"
                  ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 shadow-sm"
                  : "text-muted hover:text-foreground"
              }`}
            >
              <Graph size={14} weight="bold" />
              <span>Graph + Vector</span>
            </button>
            <button
              onClick={() => setRetrievalMode("vector")}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition-all font-medium ${
                retrievalMode === "vector"
                  ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 shadow-sm"
                  : "text-muted hover:text-foreground"
              }`}
            >
              <span>Vector Only</span>
            </button>
          </div>

          {/* Benchmark Button */}
          <button
            onClick={onOpenBenchmark}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface-hover hover:bg-surface-elevated border border-border-subtle text-xs font-medium text-foreground transition-all"
            title="Xem kết quả Benchmark 60 câu hỏi Golden Set"
          >
            <ChartBar size={14} className="text-emerald-400" />
            <span className="hidden sm:inline">Benchmark</span>
          </button>
        </div>
      </div>
    </header>
  );
}
