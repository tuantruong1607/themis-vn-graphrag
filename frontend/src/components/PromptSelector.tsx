"use client";

import React from "react";
import { ArrowUpRight, GitFork, Hash, ShieldWarning, Sparkle } from "@phosphor-icons/react";

interface PromptSelectorProps {
  onSelectPrompt: (question: string) => void;
}

const SAMPLE_PROMPTS = [
  { label: "Suy luận đa điều khoản", icon: GitFork, text: "Sự khác biệt về tính chất áp dụng giữa quy chuẩn kỹ thuật môi trường và tiêu chuẩn môi trường là gì?" },
  { label: "Tra cứu trực tiếp", icon: Sparkle, text: "Theo Luật Bảo vệ môi trường, Giấy phép môi trường được định nghĩa như thế nào?" },
  { label: "Phạm vi áp dụng", icon: Hash, text: "Đối tượng nào phải thực hiện đánh giá tác động môi trường?" },
  { label: "Kiểm tra từ chối", icon: ShieldWarning, text: "Mức phạt đối với tổ chức không có Giấy phép môi trường khi nhập khẩu phế liệu là bao nhiêu triệu đồng?" },
];

export function PromptSelector({ onSelectPrompt }: PromptSelectorProps) {
  return (
    <div>
      <p className="mb-3 text-sm font-medium text-[#25404d]">Hoặc thử một kịch bản có sẵn</p>
      <div className="grid gap-2 sm:grid-cols-2">
        {SAMPLE_PROMPTS.map(({ label, icon: Icon, text }) => (
          <button key={label} onClick={() => onSelectPrompt(text)} className="group rounded-xl border border-[#d6e2e6] bg-white p-3.5 text-left transition hover:border-[#9fc6d2] hover:bg-[#f8fbfc] active:translate-y-px">
            <span className="flex items-center justify-between text-xs font-semibold text-[#0a6585]"><span className="inline-flex items-center gap-1.5"><Icon size={14} weight="bold" />{label}</span><ArrowUpRight size={14} className="opacity-0 transition group-hover:opacity-100" /></span>
            <span className="mt-2 block line-clamp-2 text-sm leading-5 text-[#52636d]">{text}</span>
          </button>
        ))}
      </div>
    </div>
  );
}