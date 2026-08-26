"use client";

import React from "react";
import { X, Trophy, CheckSquare, Lightning, ShieldCheck } from "@phosphor-icons/react";
import { BenchmarkReport } from "@/types";
import { formatDecimal, formatPercent } from "@/lib/api";

interface BenchmarkModalProps {
  isOpen: boolean;
  report: BenchmarkReport | null;
  isLoading?: boolean;
  error?: string | null;
  onClose: () => void;
}

export function BenchmarkModal({
  isOpen,
  report,
  isLoading = false,
  error = null,
  onClose,
}: BenchmarkModalProps) {
  if (!isOpen) return null;
  const summary = report?.summary.vector;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div
        className="w-full max-w-3xl bg-white border border-[#E2E8F0] rounded-3xl shadow-2xl overflow-hidden animate-in zoom-in-95 duration-150"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="p-6 border-b border-[#E2E8F0] flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#eaf5f8] border border-[#c9dfe7] flex items-center justify-center text-[#0a5f7a]">
              <Trophy size={22} weight="bold" />
            </div>
            <div>
              <h2 className="text-base font-bold text-[#062B63] font-sans">
                Báo cáo Đánh giá Golden Set Benchmark (Baseline)
              </h2>
              <p className="text-xs text-slate-500 font-sans">
                {report
                  ? `Tập chuẩn ${report.metadata.total_questions} câu hỏi · Vector mặc định · Top-${report.metadata.top_k}`
                  : "Đang nạp báo cáo benchmark từ backend"}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
          >
            <X size={18} />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 space-y-6 max-h-[75vh] overflow-y-auto">
          {isLoading && <p className="text-sm text-slate-500">Đang tải báo cáo benchmark...</p>}
          {error && <p className="text-sm text-red-700">{error}</p>}
          {/* Summary Matrix Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
            <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
              <div className="flex items-center gap-1 text-xs text-slate-500 mb-1 font-semibold">
                <CheckSquare size={14} className="text-[#0a5f7a]" weight="bold" />
                <span>Hit@1</span>
              </div>
              <div className="text-2xl font-bold font-mono text-[#062B63]">
                {formatPercent(summary?.overall_answerable.hit_at_1)}
              </div>
              <p className="text-[10.5px] text-slate-500 mt-1">Trúng bằng chứng top 1</p>
            </div>

            <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
              <div className="flex items-center gap-1 text-xs text-slate-500 mb-1 font-semibold">
                <CheckSquare size={14} className="text-emerald-600" weight="bold" />
                <span>Hit@5</span>
              </div>
              <div className="text-2xl font-bold font-mono text-emerald-600">
                {formatPercent(summary?.overall_answerable.hit_at_5)}
              </div>
              <p className="text-[10.5px] text-slate-500 mt-1">Bao phủ bằng chứng top 5</p>
            </div>

            <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
              <div className="flex items-center gap-1 text-xs text-slate-500 mb-1 font-semibold">
                <ShieldCheck size={14} className="text-[#0a5f7a]" weight="bold" />
                <span>MRR</span>
              </div>
              <div className="text-2xl font-bold font-mono text-[#0a5f7a]">
                {formatDecimal(summary?.overall_answerable.mrr)}
              </div>
              <p className="text-[10.5px] text-slate-500 mt-1">Mean Reciprocal Rank</p>
            </div>

            <div className="p-4 rounded-2xl bg-slate-50/60 border border-[#E2E8F0]">
              <div className="flex items-center gap-1 text-xs text-slate-500 mb-1 font-semibold">
                <Lightning size={14} className="text-amber-600" weight="bold" />
                <span>Độ trễ p95</span>
              </div>
              <div className="text-2xl font-bold font-mono text-[#062B63]">
                {summary ? `${Math.round(summary.latency_ms.p95)} ms` : "N/A"}
              </div>
              <p className="text-[10.5px] text-slate-500 mt-1">Đạt cam kết SLO &lt; 2.5s</p>
            </div>
          </div>

          {/* Detailed Comparison Table */}
          <div className="border border-[#E2E8F0] rounded-2xl overflow-hidden shadow-2xs">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-100/80 text-slate-600 border-b border-[#E2E8F0] font-semibold">
                <tr>
                  <th className="p-3.5">Phân tầng Câu hỏi</th>
                  <th className="p-3.5 text-right">Số lượng</th>
                  <th className="p-3.5 text-right">Hit@1</th>
                  <th className="p-3.5 text-right">Hit@5</th>
                  <th className="p-3.5 text-right">All-Required@5</th>
                  <th className="p-3.5 text-right">MRR</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700 font-mono">
                <tr className="hover:bg-slate-50/50">
                  <td className="p-3.5 font-sans font-medium text-[#062B63]">
                    1. Factoid (Tra cứu trực tiếp)
                  </td>
                  <td className="p-3.5 text-right text-slate-500">{summary?.factoid.count ?? "N/A"}</td>
                  <td className="p-3.5 text-right font-semibold">{formatPercent(summary?.factoid.hit_at_1)}</td>
                  <td className="p-3.5 text-right text-emerald-600 font-bold">{formatPercent(summary?.factoid.hit_at_5)}</td>
                  <td className="p-3.5 text-right font-semibold">N/A</td>
                  <td className="p-3.5 text-right font-semibold">{formatDecimal(summary?.factoid.mrr)}</td>
                </tr>
                <tr className="hover:bg-slate-50/50">
                  <td className="p-3.5 font-sans font-medium text-[#062B63]">
                    2. Multi-hop (Suy luận đa điều khoản)
                  </td>
                  <td className="p-3.5 text-right text-slate-500">{summary?.multihop.count ?? "N/A"}</td>
                  <td className="p-3.5 text-right font-semibold">{formatPercent(summary?.multihop.hit_at_1)}</td>
                  <td className="p-3.5 text-right text-emerald-600 font-bold">{formatPercent(summary?.multihop.hit_at_5)}</td>
                  <td className="p-3.5 text-right text-[#0a5f7a] font-bold">{formatPercent(summary?.multihop.all_required_at_5)}</td>
                  <td className="p-3.5 text-right font-semibold">{formatDecimal(summary?.multihop.mrr)}</td>
                </tr>
                <tr className="hover:bg-slate-50/50">
                  <td className="p-3.5 font-sans font-medium text-[#062B63]">
                    3. Unanswerable (Bẫy/Ngoài phạm vi)
                  </td>
                  <td className="p-3.5 text-right text-slate-500">{summary?.unanswerable.count ?? "N/A"}</td>
                  <td className="p-3.5 text-right" colSpan={4}>
                    <span className="font-sans text-slate-500 font-normal">
                      Avg Similarity = {formatDecimal(summary?.unanswerable.avg_top_similarity)}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          {report && (
            <p className="text-[11px] text-slate-400 text-right">
              Đánh giá lúc {new Date(report.metadata.evaluated_at).toLocaleString("vi-VN")}
            </p>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-[#E2E8F0] bg-slate-50/50 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-white hover:bg-slate-100 border border-[#E2E8F0] text-xs font-semibold text-slate-700 transition-all shadow-2xs"
          >
            Đóng
          </button>
        </div>
      </div>
    </div>
  );
}
