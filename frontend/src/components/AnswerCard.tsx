"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import {
  CheckCircle,
  WarningCircle,
  Clock,
  Graph,
  ShieldCheck,
  BookmarkSimple,
} from "@phosphor-icons/react";
import { QueryResponse } from "@/types";

interface AnswerCardProps {
  response: QueryResponse;
  onOpenCitation: (evidenceId: string) => void;
}

export function AnswerCard({ response, onOpenCitation }: AnswerCardProps) {
  const { answer, citations, retrieval, abstained } = response;

  const renderFormattedAnswer = (text: string) => {
    const parts = text.split(/(\[evidence_id:\s*sha256:[a-fA-F0-9]{64}\])/g);

    return parts.map((part, index) => {
      const match = part.match(/\[evidence_id:\s*(sha256:[a-fA-F0-9]{64})\]/);
      if (match) {
        const fullId = match[1];
        const shortId = fullId.slice(7, 15);
        return (
          <button
            key={index}
            onClick={() => onOpenCitation(fullId)}
            className="inline-flex items-center gap-1 mx-1 px-2 py-0.5 rounded-md bg-[#eaf5f8] text-[#0a5f7a] hover:bg-[#dceef3] border border-[#c9dfe7] font-mono text-[11.5px] font-semibold transition-all shadow-2xs"
            title={`Xem chi tiết căn cứ pháp lý ${fullId}`}
          >
            <BookmarkSimple size={12} weight="bold" />
            <span>#{shortId}</span>
          </button>
        );
      }
      return (
        <ReactMarkdown
          key={index}
          className="inline font-sans text-slate-800 leading-relaxed font-normal"
        >
          {part}
        </ReactMarkdown>
      );
    });
  };

  return (
    <div
      className={`rounded-2xl border transition-all ${
        abstained
          ? "bg-amber-50/40 border-amber-200"
          : "bg-white border-[#E2E8F0] shadow-sm hover:shadow-md"
      } p-6 space-y-5`}
    >
      {/* Header Status Bar */}
      <div className="flex items-center justify-between border-b border-slate-100 pb-3.5">
        <div className="flex items-center gap-2">
          {abstained ? (
            <div className="flex items-center gap-1.5 text-xs text-amber-800 bg-amber-100/80 px-2.5 py-1 rounded-md border border-amber-300 font-medium font-sans">
              <WarningCircle size={15} weight="fill" className="text-amber-600" />
              <span>Từ chối an toàn (Không đủ căn cứ)</span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 text-xs text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-md border border-emerald-200 font-medium font-sans">
              <ShieldCheck size={15} weight="fill" className="text-emerald-600" />
              <span>Đã đối soát mã trích dẫn với bằng chứng truy xuất</span>
            </div>
          )}
        </div>

        {/* Latency & Graph Hops */}
        <div className="flex items-center gap-3 text-[11.5px] font-mono text-slate-500">
          <div className="flex items-center gap-1">
            <Clock size={13} className="text-[#0a5f7a]" />
            <span>{retrieval.total_latency_ms || retrieval.latency_ms}ms</span>
          </div>
          <div className="flex items-center gap-1">
            <Graph size={13} className="text-[#0a5f7a]" />
            <span>{retrieval.graph_hops}-hop</span>
          </div>
        </div>
      </div>

      {/* Answer Content */}
      <div className="text-[14px] sm:text-[14.5px] text-slate-800 leading-relaxed font-sans space-y-3">
        <div className="whitespace-pre-wrap">
          {renderFormattedAnswer(answer)}
        </div>
      </div>

      {/* Citations Footer */}
      {citations && citations.length > 0 && (
        <div className="border-t border-slate-100 pt-4 space-y-2.5">
          <div className="flex items-center gap-1.5 text-xs text-slate-600 font-semibold font-sans">
            <CheckCircle size={14} className="text-emerald-600" weight="fill" />
            <span>Căn cứ pháp lý trích dẫn ({citations.length}):</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {citations.map((c, i) => (
              <button
                key={i}
                onClick={() => onOpenCitation(c.evidence_id)}
                className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-[#eaf5f8] hover:bg-[#dceef3] border border-[#c9dfe7] text-xs font-mono text-[#0a5f7a] font-medium transition-all"
              >
                <BookmarkSimple size={13} weight="bold" />
                <span>{c.evidence_id.slice(0, 18)}...</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
