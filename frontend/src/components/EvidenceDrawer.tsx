"use client";

import React, { useState } from "react";
import {
  X,
  Copy,
  Check,
  Article,
  GitFork,
  TreeStructure,
  WarningCircle,
  SpinnerGap,
  SealCheck,
} from "@phosphor-icons/react";
import { EvidenceDetail } from "@/types";

interface EvidenceDrawerProps {
  evidenceId: string | null;
  evidenceData: EvidenceDetail | null;
  isLoading?: boolean;
  error?: string | null;
  onClose: () => void;
}

export function EvidenceDrawer({
  evidenceId,
  evidenceData,
  isLoading = false,
  error = null,
  onClose,
}: EvidenceDrawerProps) {
  const [copied, setCopied] = useState(false);

  if (!evidenceId) return null;

  const handleCopy = () => {
    navigator.clipboard.writeText(evidenceId);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div
      className="fixed inset-0 z-50 overflow-hidden bg-slate-900/40 backdrop-blur-xs flex justify-end transition-opacity"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl bg-white border-l border-[#E2E8F0] h-full flex flex-col shadow-2xl animate-in slide-in-from-right duration-200"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="p-5 border-b border-[#E2E8F0] flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#eaf5f8] border border-[#c9dfe7] flex items-center justify-center text-[#0a5f7a]">
              <Article size={18} weight="bold" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-[#062B63] font-sans">
                Căn cứ Bằng chứng Pháp lý
              </h3>
              <p className="text-[11px] font-mono text-slate-500">
                SHA-256 Canonical Chunk
              </p>
            </div>
          </div>

          {evidenceData && (
            <div className="p-4 rounded-xl bg-[#eaf5f8]/50 border border-[#d6e9ef] space-y-2 text-xs">
              <div className="flex items-center gap-1.5 font-bold text-[#062B63]">
                <SealCheck size={15} className="text-[#0a5f7a]" weight="fill" />
                <span>Nguồn và metadata</span>
              </div>
              <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1.5 text-slate-600">
                <dt>Văn bản</dt>
                <dd className="font-semibold text-slate-800">
                  {evidenceData.law_name || "Chưa có metadata"}
                </dd>
                <dt>Số hiệu</dt>
                <dd className="font-mono">{evidenceData.document_number || "N/A"}</dd>
                <dt>Điều khoản</dt>
                <dd>
                  {evidenceData.article_number
                    ? `Điều ${evidenceData.article_number}${evidenceData.clause_number ? `, khoản ${evidenceData.clause_number}` : ""}`
                    : "Chưa đối chiếu được từ heading"}
                </dd>
                <dt>Trạng thái</dt>
                <dd>
                  {evidenceData.metadata_status === "verified_heading"
                    ? "Đã nhận diện từ heading"
                    : "Chưa phân loại điều khoản"}
                </dd>
              </dl>
              {evidenceData.official_source_url && (
                <a
                  href={evidenceData.official_source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-block text-[#0a5f7a] hover:underline font-semibold"
                >
                  Mở nguồn văn bản chính thức
                </a>
              )}
            </div>
          )}
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
          >
            <X size={18} />
          </button>
        </div>

        {/* Content Scrollable */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* ID Bar */}
          <div className="p-3 rounded-xl bg-slate-50 border border-[#E2E8F0] flex items-center justify-between">
            <div className="font-mono text-xs text-slate-600 truncate mr-2 font-medium">
              {evidenceId}
            </div>
            <button
              onClick={handleCopy}
              className="p-1.5 rounded-md hover:bg-white text-slate-500 hover:text-[#0a5f7a] border border-transparent hover:border-slate-200 transition-all shadow-2xs"
              title="Copy ID"
            >
              {copied ? (
                <Check size={14} className="text-emerald-600" weight="bold" />
              ) : (
                <Copy size={14} />
              )}
            </button>
          </div>

          {/* Text Content */}
          <div className="space-y-2">
            <span className="text-[11px] font-bold text-[#062B63] uppercase tracking-wider">
              Nội dung trích đoạn:
            </span>
            <div className="p-4 rounded-xl bg-slate-50/80 border border-[#E2E8F0] text-sm text-slate-800 leading-relaxed font-sans whitespace-pre-wrap font-normal">
              {isLoading && (
                <span className="flex items-center gap-2 text-slate-500">
                  <SpinnerGap size={16} className="animate-spin" />
                  Đang tải nội dung từ kho bằng chứng...
                </span>
              )}
              {!isLoading && error && (
                <span className="flex items-center gap-2 text-red-700">
                  <WarningCircle size={16} weight="fill" />
                  {error}
                </span>
              )}
              {!isLoading && !error && evidenceData?.content}
            </div>
          </div>

          {/* Graph Entities */}
          {evidenceData && evidenceData.entities && evidenceData.entities.length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center gap-1.5 text-[11px] font-bold text-[#062B63] uppercase tracking-wider">
                <TreeStructure size={14} className="text-[#0a5f7a]" />
                <span>Thực thể liên quan ({evidenceData.entities.length}):</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {evidenceData.entities.map((ent, idx) => (
                  <span
                    key={idx}
                    className="text-xs px-3 py-1 rounded-lg bg-slate-100 border border-slate-200 text-slate-700 font-sans font-medium"
                  >
                    {ent}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Graph Relationships */}
          {evidenceData && evidenceData.relationships && evidenceData.relationships.length > 0 && (
            <div className="space-y-2">
              <div className="flex items-center gap-1.5 text-[11px] font-bold text-[#062B63] uppercase tracking-wider">
                <GitFork size={14} className="text-[#0a5f7a]" />
                <span>Quan hệ đồ thị 1-hop Neo4j ({evidenceData.relationships.length}):</span>
              </div>
              <div className="space-y-2">
                {evidenceData.relationships.map((rel, idx) => (
                  <div
                    key={idx}
                    className="text-xs p-2.5 rounded-lg bg-[#eaf5f8]/60 border border-[#c9dfe7] font-mono text-[#075572] leading-normal font-medium"
                  >
                    {rel}
                  </div>
                ))}
              </div>
            </div>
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
