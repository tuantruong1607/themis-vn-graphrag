"use client";

import Image from "next/image";
import Link from "next/link";
import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  ArrowsClockwise,
  CheckCircle,
  Database,
  Graph,
  PaperPlaneRight,
  ShieldCheck,
  WarningCircle,
} from "@phosphor-icons/react";
import { AnswerCard } from "@/components/AnswerCard";
import { BenchmarkModal } from "@/components/BenchmarkModal";
import { EvidenceDrawer } from "@/components/EvidenceDrawer";
import { Navbar } from "@/components/Navbar";
import { PromptSelector } from "@/components/PromptSelector";
import { apiFetch, formatDecimal, formatPercent } from "@/lib/api";
import { BenchmarkReport, EvidenceDetail, QueryResponse } from "@/types";

const STAGES = [
  "Đang chuẩn hóa câu hỏi và ngữ cảnh",
  "Đang truy xuất căn cứ từ đồ thị",
  "Đang kiểm tra mức độ liên quan",
  "Đang đối soát trích dẫn",
];

export default function LandingPage() {
  const [question, setQuestion] = useState("");
  const [retrievalMode, setRetrievalMode] = useState("vector");
  const [loading, setLoading] = useState(false);
  const [loadingStage, setLoadingStage] = useState(0);
  const [response, setResponse] = useState<QueryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [evidenceData, setEvidenceData] = useState<EvidenceDetail | null>(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [isBenchmarkOpen, setIsBenchmarkOpen] = useState(false);
  const [benchmark, setBenchmark] = useState<BenchmarkReport | null>(null);
  const [benchmarkLoading, setBenchmarkLoading] = useState(true);
  const [benchmarkError, setBenchmarkError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<BenchmarkReport>("/api/benchmark")
      .then(setBenchmark)
      .catch((err: unknown) =>
        setBenchmarkError(err instanceof Error ? err.message : "Không tải được báo cáo đánh giá."),
      )
      .finally(() => setBenchmarkLoading(false));
  }, []);

  const handleRunQuery = async (queryText?: string) => {
    const query = queryText || question;
    if (!query.trim() || loading) return;

    setQuestion(query);
    setLoading(true);
    setError(null);
    setLoadingStage(0);
    const timer = window.setInterval(() => {
      setLoadingStage((stage) => Math.min(stage + 1, STAGES.length - 1));
    }, 1000);

    try {
      const data = await apiFetch<QueryResponse>("/api/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: query.trim(),
          retrieval_mode: retrievalMode,
          top_k: 5,
        }),
      });
      setResponse(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Không thể kết nối tới Backend API.");
    } finally {
      window.clearInterval(timer);
      setLoading(false);
    }
  };

  const handleOpenCitation = async (evidenceId: string) => {
    setSelectedEvidenceId(evidenceId);
    setEvidenceData(null);
    setEvidenceError(null);
    setEvidenceLoading(true);
    try {
      setEvidenceData(
        await apiFetch<EvidenceDetail>(`/api/evidence/${encodeURIComponent(evidenceId)}`),
      );
    } catch (err: unknown) {
      setEvidenceError(err instanceof Error ? err.message : "Không tải được căn cứ pháp lý.");
    } finally {
      setEvidenceLoading(false);
    }
  };

  const summary = benchmark?.summary.vector;

  return (
    <div className="min-h-[100dvh] bg-[#f5f7f8] text-[#10222e] selection:bg-[#b9d8e4]">
      <Navbar onOpenBenchmark={() => setIsBenchmarkOpen(true)} />

      <main>
        <section className="border-b border-[#dce5e9] bg-[#f5f7f8]">
          <div className="mx-auto grid max-w-7xl gap-10 px-5 pb-16 pt-12 sm:px-8 lg:grid-cols-[0.84fr_1.16fr] lg:items-center lg:gap-16 lg:pb-20 lg:pt-20">
            <div className="max-w-xl">
              <p className="mb-5 text-xs font-semibold uppercase tracking-[0.16em] text-[#0a6585]">
                Themis VietLegal GraphRAG
              </p>
              <h1 className="text-4xl font-semibold tracking-[-0.045em] text-[#10222e] sm:text-5xl lg:text-6xl lg:leading-[1.03]">
                Câu trả lời pháp lý có căn cứ để kiểm tra.
              </h1>
              <p className="mt-6 max-w-lg text-base leading-7 text-[#52636d] sm:text-lg">
                Tra cứu Luật Bảo vệ môi trường bằng đồ thị tri thức, truy xuất evidence và đối soát từng trích dẫn.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <a
                  href="#demo"
                  className="inline-flex items-center gap-2 rounded-xl bg-[#0a5f7a] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#084f66] active:translate-y-px"
                >
                  Thử một câu hỏi
                  <ArrowRight size={16} weight="bold" />
                </a>
                <Link
                  href="/workbench"
                  className="inline-flex items-center gap-2 rounded-xl border border-[#cddce2] bg-white px-5 py-3 text-sm font-semibold text-[#25404d] transition hover:border-[#98bac6] hover:bg-[#f8fbfc] active:translate-y-px"
                >
                  Mở workbench
                </Link>
              </div>
              <div className="mt-10 grid max-w-md grid-cols-2 gap-x-6 border-t border-[#dce5e9] pt-5 text-sm text-[#52636d]">
                <div>
                  <span className="block font-mono text-lg font-semibold text-[#10222e]">SHA-256</span>
                  Mã hoá evidence độc lập
                </div>
                <div>
                  <span className="block font-mono text-lg font-semibold text-[#10222e]">Neo4j</span>
                  Quan hệ pháp lý có thể truy vết
                </div>
              </div>
            </div>

            <div className="relative overflow-hidden rounded-[1.5rem] border border-[#cbdce2] bg-[#102733] shadow-[0_24px_70px_rgba(20,48,62,0.14)]">
              <Image
                src="/images/themis-graph-hero.png"
                alt="Mạng lưới căn cứ và mối quan hệ pháp lý"
                width={1536}
                height={1024}
                priority
                className="aspect-[16/10] h-auto w-full object-cover opacity-95"
              />
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-[#102733] via-[#102733]/50 to-transparent p-5 sm:p-7">
                <div className="max-w-sm rounded-xl border border-white/15 bg-[#163845]/90 p-4 text-sm text-[#dcecef] backdrop-blur">
                  <div className="flex items-center gap-2 font-semibold text-white">
                    <ShieldCheck size={18} weight="fill" className="text-[#8dc7d9]" />
                    Evidence-first reasoning
                  </div>
                  <p className="mt-1.5 leading-5 text-[#c4d8df]">
                    Không đủ căn cứ, hệ thống sẽ từ chối trả lời thay vì suy đoán.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="demo" className="scroll-mt-24 border-b border-[#dce5e9] bg-white py-14 sm:py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="mb-8 max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#0a6585]">Demo truy vấn</p>
              <h2 className="mt-3 text-3xl font-semibold tracking-[-0.035em] text-[#10222e] sm:text-4xl">
                Hỏi như người dùng, xem như người thẩm định.
              </h2>
              <p className="mt-3 text-base leading-7 text-[#52636d]">
                Trả lời, evidence và quan hệ đồ thị được hiển thị trong cùng một luồng kiểm chứng.
              </p>
            </div>

            <div className="grid gap-6 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)] lg:items-start">
              <div className="rounded-2xl border border-[#d6e2e6] bg-[#f8fbfc] p-5 sm:p-6">
                <div className="flex flex-col gap-4 border-b border-[#dce5e9] pb-5 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <h3 className="font-semibold text-[#10222e]">Đặt câu hỏi pháp lý</h3>
                    <p className="mt-1 text-sm text-[#64757d]">Enter để tra cứu, Shift + Enter để xuống dòng.</p>
                  </div>
                  <div className="inline-flex w-fit rounded-lg border border-[#c9d9df] bg-white p-1 text-xs font-semibold">
                    <button
                      onClick={() => setRetrievalMode("vector_cypher")}
                      className={`rounded-md px-3 py-2 transition ${
                        retrievalMode === "vector_cypher"
                          ? "bg-[#dceef3] text-[#075572]"
                          : "text-[#60727a] hover:text-[#25404d]"
                      }`}
                    >
                      GraphRAG (thử nghiệm)
                    </button>
                    <button
                      onClick={() => setRetrievalMode("vector")}
                      className={`rounded-md px-3 py-2 transition ${
                        retrievalMode === "vector"
                          ? "bg-[#dceef3] text-[#075572]"
                          : "text-[#60727a] hover:text-[#25404d]"
                      }`}
                    >
                      Vector
                    </button>
                  </div>
                </div>

                <label htmlFor="legal-question" className="mt-5 block text-sm font-medium text-[#25404d]">
                  Câu hỏi
                </label>
                <textarea
                  id="legal-question"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      handleRunQuery();
                    }
                  }}
                  placeholder="Ví dụ: Cơ quan nào có thẩm quyền cấp giấy phép môi trường?"
                  rows={5}
                  className="mt-2 w-full resize-none rounded-xl border border-[#c9d9df] bg-white p-4 text-sm leading-6 text-[#10222e] outline-none transition placeholder:text-[#809098] focus:border-[#0a6585] focus:ring-4 focus:ring-[#dceef3]"
                />
                <div className="mt-3 flex items-center justify-between gap-3">
                  <span className="text-xs text-[#74858d]">Top 5 căn cứ được dùng để đánh giá.</span>
                  <button
                    onClick={() => handleRunQuery()}
                    disabled={loading || !question.trim()}
                    className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-[#0a5f7a] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#084f66] disabled:cursor-not-allowed disabled:opacity-45 active:translate-y-px"
                  >
                    {loading ? <ArrowsClockwise size={16} className="animate-spin" /> : <PaperPlaneRight size={16} weight="bold" />}
                    Tra cứu
                  </button>
                </div>

                {loading && (
                  <div className="mt-5 rounded-xl border border-[#c9dfe7] bg-[#eaf5f8] p-4">
                    <div className="flex items-center justify-between gap-4 text-sm">
                      <span className="font-medium text-[#075572]">{STAGES[loadingStage]}</span>
                      <span className="font-mono text-xs text-[#47707e]">{loadingStage + 1}/{STAGES.length}</span>
                    </div>
                    <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-[#c9dfe7]">
                      <div
                        className="h-full rounded-full bg-[#0a5f7a] transition-all duration-500"
                        style={{ width: `${((loadingStage + 1) / STAGES.length) * 100}%` }}
                      />
                    </div>
                  </div>
                )}

                {error && (
                  <div className="mt-5 flex gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
                    <WarningCircle size={18} weight="fill" className="mt-0.5 shrink-0" />
                    {error}
                  </div>
                )}

                {!response && !loading && <div className="mt-6"><PromptSelector onSelectPrompt={handleRunQuery} /></div>}
              </div>

              <div className="min-h-[26rem] rounded-2xl border border-[#d6e2e6] bg-white p-5 sm:p-6">
                {response && !loading ? (
                  <AnswerCard response={response} onOpenCitation={handleOpenCitation} />
                ) : (
                  <div className="flex h-full min-h-[22rem] flex-col justify-between rounded-xl bg-[#f8fbfc] p-6">
                    <div>
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#dceef3] text-[#075572]"><Graph size={20} weight="bold" /></div>
                      <h3 className="mt-5 text-xl font-semibold tracking-[-0.02em] text-[#10222e]">Câu trả lời sẽ xuất hiện ở đây.</h3>
                      <p className="mt-3 max-w-md text-sm leading-6 text-[#64757d]">
                        Mỗi trích dẫn có thể mở để xem nội dung gốc, metadata và các quan hệ đồ thị liên quan.
                      </p>
                    </div>
                    <div className="grid gap-3 text-sm sm:grid-cols-2">
                      <div className="rounded-lg border border-[#dce5e9] bg-white p-3 text-[#52636d]"><CheckCircle size={16} className="mb-2 text-[#0a6585]" weight="fill" />Căn cứ có thể mở lại</div>
                      <div className="rounded-lg border border-[#dce5e9] bg-white p-3 text-[#52636d]"><Database size={16} className="mb-2 text-[#0a6585]" weight="fill" />Nguồn dữ liệu được kiểm soát</div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </section>

        <section className="border-b border-[#dce5e9] bg-[#f5f7f8] py-14 sm:py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="max-w-2xl">
              <h2 className="text-3xl font-semibold tracking-[-0.035em] text-[#10222e] sm:text-4xl">Thiết kế để giữ câu trả lời trong phạm vi bằng chứng.</h2>
              <p className="mt-3 text-base leading-7 text-[#52636d]">Ba lớp kiểm chứng giúp demo thể hiện rõ đâu là câu trả lời, đâu là căn cứ và khi nào hệ thống cần từ chối.</p>
            </div>
            <div className="mt-9 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              <article className="rounded-2xl border border-[#cfdee4] bg-white p-6 lg:col-span-2">
                <Graph size={22} className="text-[#0a6585]" weight="bold" />
                <h3 className="mt-8 text-xl font-semibold text-[#10222e]">Liên kết điều khoản qua đồ thị.</h3>
                <p className="mt-3 max-w-md text-sm leading-6 text-[#5f7179]">Graph retrieval làm rõ quan hệ giữa điều kiện, thẩm quyền, nghĩa vụ và ngoại lệ.</p>
              </article>
              <article className="rounded-2xl border border-[#cfdee4] bg-[#eaf5f8] p-6">
                <ShieldCheck size={22} className="text-[#0a6585]" weight="fill" />
                <h3 className="mt-8 text-lg font-semibold text-[#10222e]">Citations được kiểm tra.</h3>
                <p className="mt-3 text-sm leading-6 text-[#5f7179]">Mỗi ID evidence được xác thực trước khi xuất hiện trong câu trả lời.</p>
              </article>
              <article className="rounded-2xl border border-[#cfdee4] bg-[#edf1f2] p-6">
                <WarningCircle size={22} className="text-[#0a6585]" weight="fill" />
                <h3 className="mt-8 text-lg font-semibold text-[#10222e]">Từ chối khi thiếu căn cứ.</h3>
                <p className="mt-3 text-sm leading-6 text-[#5f7179]">Hệ thống ưu tiên nêu giới hạn thay vì tạo một kết luận không thể kiểm chứng.</p>
              </article>
            </div>
          </div>
        </section>

        <section className="bg-white py-14 sm:py-20">
          <div className="mx-auto grid max-w-7xl gap-8 px-5 sm:px-8 lg:grid-cols-[0.72fr_1.28fr] lg:items-end">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#0a6585]">Đánh giá retrieval</p>
              <h2 className="mt-3 text-3xl font-semibold tracking-[-0.035em] text-[#10222e]">Kết quả benchmark có thể mở để kiểm tra.</h2>
              <button onClick={() => setIsBenchmarkOpen(true)} className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-[#075572] hover:text-[#084f66]">
                Xem báo cáo đầy đủ <ArrowRight size={16} weight="bold" />
              </button>
              {benchmarkError && <p className="mt-3 text-sm text-red-700">{benchmarkError}</p>}
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-[#d6e2e6] p-5"><span className="text-sm text-[#64757d]">Hit@1</span><strong className="mt-5 block font-mono text-3xl tracking-[-0.06em] text-[#10222e]">{formatPercent(summary?.overall_answerable.hit_at_1)}</strong><span className="mt-2 block text-xs text-[#74858d]">Bằng chứng đúng ở kết quả đầu</span></div>
              <div className="rounded-xl border border-[#d6e2e6] p-5"><span className="text-sm text-[#64757d]">Hit@5</span><strong className="mt-5 block font-mono text-3xl tracking-[-0.06em] text-[#10222e]">{formatPercent(summary?.overall_answerable.hit_at_5)}</strong><span className="mt-2 block text-xs text-[#74858d]">Bao phủ trong 5 kết quả</span></div>
              <div className="rounded-xl border border-[#d6e2e6] p-5"><span className="text-sm text-[#64757d]">MRR</span><strong className="mt-5 block font-mono text-3xl tracking-[-0.06em] text-[#10222e]">{formatDecimal(summary?.overall_answerable.mrr)}</strong><span className="mt-2 block text-xs text-[#74858d]">Vị trí của evidence phù hợp</span></div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#dce5e9] bg-[#f5f7f8] py-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-5 text-sm text-[#64757d] sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span className="font-semibold text-[#25404d]">THEMIS · VietLegal GraphRAG</span>
          <span>Prototype nghiên cứu, không thay thế tư vấn pháp lý chuyên nghiệp.</span>
        </div>
      </footer>

      <EvidenceDrawer evidenceId={selectedEvidenceId} evidenceData={evidenceData} isLoading={evidenceLoading} error={evidenceError} onClose={() => { setSelectedEvidenceId(null); setEvidenceData(null); setEvidenceError(null); }} />
      <BenchmarkModal isOpen={isBenchmarkOpen} report={benchmark} isLoading={benchmarkLoading} error={benchmarkError} onClose={() => setIsBenchmarkOpen(false)} />
    </div>
  );
}