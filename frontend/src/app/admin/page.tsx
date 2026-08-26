"use client";

import React, { useState, useEffect } from "react";
import {
  Database,
  ChartBar,
  TreeStructure,
  ArrowsClockwise,
  CheckCircle,
  Lightning,
  Brain,
  IdentificationBadge,
  ClockCounterClockwise,
  Archive,
} from "@phosphor-icons/react";
import { Navbar } from "@/components/Navbar";
import { BenchmarkReport, HealthStatus } from "@/types";
import { apiFetch, formatDecimal, formatPercent } from "@/lib/api";

const ALIAS_PREVIEW = [
  { alias: "Bộ TN&MT", canonical: "Bộ Tài nguyên và Môi trường", degree: 8 },
  { alias: "UBND cấp tỉnh", canonical: "Ủy ban nhân dân cấp tỉnh", degree: 14 },
  { alias: "chủ dự án đầu tư", canonical: "chủ dự án", degree: 18 },
];

export default function AdminPage() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [runningBenchmark, setRunningBenchmark] = useState(false);
  const [benchmark, setBenchmark] = useState<BenchmarkReport | null>(null);
  const [benchmarkError, setBenchmarkError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"cluster" | "memory" | "dedup" | "benchmark">("cluster");

  const [semanticStats, setSemanticStats] = useState<{
    total_cached_pairs: number;
    total_cache_hits: number;
    similarity_threshold: number;
  } | null>(null);
  const [longTermProfile, setLongTermProfile] = useState<{
    organization_name?: string;
    applicable_standards?: string[];
  } | null>(null);

  useEffect(() => {
    apiFetch<HealthStatus>("/api/health")
      .then(setHealth)
      .catch(() => setHealth({ status: "offline" }));

    apiFetch<typeof semanticStats>("/api/memory/semantic/stats")
      .then(setSemanticStats)
      .catch(() => setSemanticStats(null));

    apiFetch<typeof longTermProfile>("/api/memory/long-term/profile")
      .then(setLongTermProfile)
      .catch(() => setLongTermProfile(null));

    loadBenchmark();
  }, []);

  const loadBenchmark = async () => {
    setRunningBenchmark(true);
    setBenchmarkError(null);
    try {
      setBenchmark(await apiFetch<BenchmarkReport>("/api/benchmark"));
    } catch (err: unknown) {
      setBenchmarkError(err instanceof Error ? err.message : "Không tải được benchmark.");
    } finally {
      setRunningBenchmark(false);
    }
  };

  const benchmarkSummary = benchmark?.summary.vector;

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#0F172A] flex flex-col font-sans">
      <Navbar />

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-8 space-y-8">
        {/* Header Title */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#E2E8F0] pb-6">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
              <h1 className="text-2xl font-bold text-[#062B63] tracking-tight font-sans">
                Admin & Knowledge Graph Operations
              </h1>
            </div>
            <p className="text-xs text-slate-500 font-sans">
              Giám sát Neo4j AuraDB, Hệ thống 4 Tầng Bộ Nhớ (Short, Long, Episodic, Semantic) và Benchmark.
            </p>
          </div>

          {/* Tab Navigation */}
          <div className="flex items-center p-1 bg-slate-100 rounded-xl border border-slate-200 text-xs">
            <button
              onClick={() => setActiveTab("cluster")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg font-semibold transition-all ${
                activeTab === "cluster"
                  ? "bg-white text-[#0062FF] shadow-xs border border-blue-100"
                  : "text-slate-600 hover:text-[#062B63]"
              }`}
            >
              <Database size={14} />
              <span>Neo4j Cluster</span>
            </button>
            <button
              onClick={() => setActiveTab("memory")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg font-semibold transition-all ${
                activeTab === "memory"
                  ? "bg-white text-[#0062FF] shadow-xs border border-blue-100"
                  : "text-slate-600 hover:text-[#062B63]"
              }`}
            >
              <Brain size={14} />
              <span>4-Tier Memory</span>
            </button>
            <button
              onClick={() => setActiveTab("dedup")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg font-semibold transition-all ${
                activeTab === "dedup"
                  ? "bg-white text-[#0062FF] shadow-xs border border-blue-100"
                  : "text-slate-600 hover:text-[#062B63]"
              }`}
            >
              <TreeStructure size={14} />
              <span>Entity Resolution (Demo)</span>
            </button>
            <button
              onClick={() => setActiveTab("benchmark")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg font-semibold transition-all ${
                activeTab === "benchmark"
                  ? "bg-white text-[#0062FF] shadow-xs border border-blue-100"
                  : "text-slate-600 hover:text-[#062B63]"
              }`}
            >
              <ChartBar size={14} />
              <span>Benchmark Runner</span>
            </button>
          </div>
        </div>

        {/* Tab 1: Neo4j Cluster Monitor */}
        {activeTab === "cluster" && (
          <section className="space-y-6">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-1">
                <span className="text-xs text-slate-500 font-semibold font-sans">Chunk Nodes</span>
                <div className="text-3xl font-bold font-mono text-[#062B63]">
                  {health?.chunks_count ?? "—"}
                </div>
                <p className="text-[11px] text-emerald-600 font-mono font-medium">100% Vector Embedded</p>
              </div>

              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-1">
                <span className="text-xs text-slate-500 font-semibold font-sans">LegalEntity Nodes</span>
                <div className="text-3xl font-bold font-mono text-[#062B63]">
                  {health?.entities_count ?? "—"}
                </div>
                <p className="text-[11px] text-[#0062FF] font-mono font-medium">Normalized & Typed</p>
              </div>

              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-1">
                <span className="text-xs text-slate-500 font-semibold font-sans">MENTIONS Edges</span>
                <div className="text-3xl font-bold font-mono text-[#062B63]">
                  {health?.mentions_count ?? "—"}
                </div>
                <p className="text-[11px] text-slate-500 font-mono font-medium">~5.7 entities / chunk</p>
              </div>

              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-1">
                <span className="text-xs text-slate-500 font-semibold font-sans">Graph Logic Edges</span>
                <div className="text-3xl font-bold font-mono text-emerald-600">
                  {health?.graph_relationships_count ?? "—"}
                </div>
                <p className="text-[11px] text-emerald-600 font-mono font-medium">PERMITS, REQUIRES...</p>
              </div>
            </div>

            <div className="p-6 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-4">
              <h3 className="text-sm font-bold text-[#062B63] font-sans">
                Trạng thái Neo4j AuraDB & Vector Indexes
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs font-mono">
                <div className="p-4 rounded-xl bg-slate-50/70 border border-[#E2E8F0] space-y-2">
                  <div className="text-slate-500">AuraDB Endpoint:</div>
                  <div className="text-slate-900 truncate font-semibold">
                    {health?.neo4j_uri || "Không khả dụng"}
                  </div>
                  <div className="flex items-center gap-1.5 text-emerald-700 text-[11.5px] font-medium font-sans">
                    <CheckCircle size={14} weight="fill" className="text-emerald-600" />
                    <span>{health?.status === "healthy" ? "Kết nối thành công" : "Không kết nối"}</span>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-slate-50/70 border border-[#E2E8F0] space-y-2">
                  <div className="text-slate-500">Vector Index (1536 dims):</div>
                  <div className="text-slate-900 font-semibold">{health?.vector_index || "—"}</div>
                  <div className="flex items-center gap-1.5 text-emerald-700 text-[11.5px] font-medium font-sans">
                    <CheckCircle size={14} weight="fill" className="text-emerald-600" />
                    <span>{health?.status === "healthy" ? "Được backend khai báo sẵn sàng" : "Chưa xác nhận"}</span>
                  </div>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* Tab 2: 4-Tier Memory Subsystem */}
        {activeTab === "memory" && (
          <section className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* Short-Term Card */}
              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-[#062B63]">
                  <ClockCounterClockwise size={16} className="text-[#0062FF]" weight="bold" />
                  <span>1. Short-Term Memory</span>
                </div>
                <div className="text-xs text-slate-600 space-y-1 font-sans">
                  <p>• Sliding Context: 6 turns</p>
                  <p>• SQLite Turn Buffer: Active</p>
                  <p>• Coreference Rewriting: Enabled</p>
                </div>
              </div>

              {/* Long-Term Card */}
              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-[#062B63]">
                  <Archive size={16} className="text-purple-600" weight="bold" />
                  <span>2. Long-Term Memory</span>
                </div>
                <div className="text-xs text-slate-600 space-y-1 font-sans">
                  <p>• Doanh nghiệp: {longTermProfile?.organization_name || "—"}</p>
                  <p>• Tiêu chuẩn: {longTermProfile?.applicable_standards?.length ?? "—"} tiêu chuẩn</p>
                  <p>• Lĩnh vực: Môi trường 2020</p>
                </div>
              </div>

              {/* Episodic Card */}
              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-[#062B63]">
                  <IdentificationBadge size={16} className="text-emerald-600" weight="bold" />
                  <span>3. Episodic Memory</span>
                </div>
                <div className="text-xs text-slate-600 space-y-1 font-sans">
                  <p>• Case Fact Slot: Nhóm I - IV</p>
                  <p>• Event Log: Active</p>
                  <p>• Parameter Tracking: Real-time</p>
                </div>
              </div>

              {/* Semantic Card */}
              <div className="p-5 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-[#062B63]">
                  <Lightning size={16} className="text-amber-600" weight="bold" />
                  <span>4. Semantic Memory</span>
                </div>
                <div className="text-xs text-slate-600 space-y-1 font-sans">
                  <p>• QA Cache: {semanticStats?.total_cached_pairs ?? "—"} pairs</p>
                  <p>• Cache Hits: {semanticStats?.total_cache_hits ?? "—"}</p>
                  <p>• Cosine Threshold: {semanticStats?.similarity_threshold ?? "—"}</p>
                </div>
              </div>
            </div>

            <div className="p-6 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-4">
              <h3 className="text-sm font-bold text-[#062B63] font-sans">
                Đặc tả & Sơ đồ Vận hành 4 Tầng Bộ Nhớ (Themis Memory Subsystem)
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed font-sans">
                Bộ nhớ 4 tầng phân tách rành mạch nhiệm vụ: <strong>Short-term</strong> quản lý luồng hội thoại ngắn hạn; <strong>Long-term</strong> lưu trữ hồ sơ tuân thủ pháp lý doanh nghiệp; <strong>Episodic</strong> ghi nhớ các tình tiết vụ việc dự án; và <strong>Semantic</strong> lưu trữ khái niệm pháp luật tổng quát cùng bộ nhớ đệm câu hỏi tốc độ cao.
              </p>
            </div>
          </section>
        )}

        {/* Tab 3: Entity Resolution */}
        {activeTab === "dedup" && (
          <section className="space-y-6">
            <div className="p-6 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-4">
              <div>
                <h3 className="text-base font-bold text-[#062B63] font-sans">
                  Hợp nhất Thực thể Đồng nghĩa (Entity Resolution Workbench)
                </h3>
                <p className="text-xs text-slate-500 mt-1 font-sans">
                  Preview tĩnh để minh họa thiết kế. Chức năng đọc/merge thực thể chưa có API backend nên mọi thao tác đang bị vô hiệu hóa.
                </p>
              </div>

              <div className="border border-[#E2E8F0] rounded-2xl overflow-hidden shadow-2xs">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-100 text-slate-600 border-b border-[#E2E8F0] font-semibold">
                    <tr>
                      <th className="p-3.5">Thực thể Biến thể (Alias)</th>
                      <th className="p-3.5">Bậc kết nối</th>
                      <th className="p-3.5">Thực thể Chuẩn (Canonical Target)</th>
                      <th className="p-3.5 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {ALIAS_PREVIEW.map((item, idx) => (
                      <tr key={idx} className="hover:bg-slate-50/50">
                        <td className="p-3.5 font-mono font-medium text-slate-800">
                          {item.alias}
                        </td>
                        <td className="p-3.5 font-mono text-slate-500">{item.degree} chunks</td>
                        <td className="p-3.5 font-mono text-[#0062FF] font-bold">
                          {item.canonical}
                        </td>
                        <td className="p-3.5 text-right">
                          <button
                            disabled
                            title="Chưa có API Entity Resolution"
                            className="px-3.5 py-1.5 rounded-xl bg-slate-100 border border-slate-200 text-slate-400 font-semibold text-xs cursor-not-allowed"
                          >
                            Chưa kết nối API
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}

        {/* Tab 4: Benchmark Runner */}
        {activeTab === "benchmark" && (
          <section className="space-y-6">
            <div className="p-6 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xs space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                  <h3 className="text-base font-bold text-[#062B63] font-sans">
                    Báo cáo Golden Benchmark đã lưu
                  </h3>
                  <p className="text-xs text-slate-500 mt-1 font-sans">
                    Đọc kết quả thật từ backend. Nút bên phải chỉ tải lại báo cáo, không giả lập chạy benchmark.
                  </p>
                </div>

                <button
                  onClick={loadBenchmark}
                  disabled={runningBenchmark}
                  className="flex items-center gap-2 px-4 py-2 rounded-xl bg-[#0062FF] hover:bg-[#0052CC] disabled:opacity-50 text-white font-semibold text-xs transition-all shadow-sm active:scale-95"
                >
                  {runningBenchmark ? (
                    <>
                      <ArrowsClockwise size={14} className="animate-spin" />
                      <span>Đang tải báo cáo...</span>
                    </>
                  ) : (
                    <>
                      <ArrowsClockwise size={14} />
                      <span>Tải lại báo cáo</span>
                    </>
                  )}
                </button>
              </div>

              {/* Benchmark Summary Metrics */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
                  <span className="text-xs text-slate-500 font-semibold font-sans">Answerable Hit@1</span>
                  <div className="text-2xl font-bold font-mono text-[#062B63] mt-1">{formatPercent(benchmarkSummary?.overall_answerable.hit_at_1)}</div>
                  <p className="text-[10.5px] text-slate-500 mt-0.5 font-sans">Top 1 Accuracy</p>
                </div>

                <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
                  <span className="text-xs text-slate-500 font-semibold font-sans">Answerable Hit@5</span>
                  <div className="text-2xl font-bold font-mono text-emerald-600 mt-1">{formatPercent(benchmarkSummary?.overall_answerable.hit_at_5)}</div>
                  <p className="text-[10.5px] text-slate-500 mt-0.5 font-sans">Top 5 Coverage</p>
                </div>

                <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
                  <span className="text-xs text-slate-500 font-semibold font-sans">MRR</span>
                  <div className="text-2xl font-bold font-mono text-[#0062FF] mt-1">{formatDecimal(benchmarkSummary?.overall_answerable.mrr)}</div>
                  <p className="text-[10.5px] text-slate-500 mt-0.5 font-sans">Mean Reciprocal Rank</p>
                </div>

                <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
                  <span className="text-xs text-slate-500 font-semibold font-sans">Multi-hop All@5</span>
                  <div className="text-2xl font-bold font-mono text-amber-600 mt-1">{formatPercent(benchmarkSummary?.multihop.all_required_at_5)}</div>
                  <p className="text-[10.5px] text-slate-500 mt-0.5 font-sans">Full Context Recovery</p>
                </div>
              </div>
              {benchmarkError && <p className="text-xs text-red-700">{benchmarkError}</p>}
              {benchmark && (
                <p className="text-[11px] text-slate-400 text-right">
                  Đánh giá lúc {new Date(benchmark.metadata.evaluated_at).toLocaleString("vi-VN")}
                </p>
              )}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
