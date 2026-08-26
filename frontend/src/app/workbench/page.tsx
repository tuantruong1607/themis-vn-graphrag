"use client";

import React, { useState, useEffect } from "react";
import {
  PaperPlaneRight,
  ArrowsClockwise,
  Scales,
  Clock,
  Graph,
  ShieldCheck,
  Article,
  WarningCircle,
  Sparkle,
  Plus,
  FolderOpen,
  Trash,
  IdentificationBadge,
  CheckCircle,
} from "@phosphor-icons/react";
import { Navbar } from "@/components/Navbar";
import { AnswerCard } from "@/components/AnswerCard";
import { PromptSelector } from "@/components/PromptSelector";
import { EvidenceDrawer } from "@/components/EvidenceDrawer";
import {
  QueryResponse,
  EvidenceDetail,
  SessionDetail,
  SessionItem,
  CaseFactSheet,
} from "@/types";
import { apiFetch } from "@/lib/api";

interface MessageItem {
  id: string;
  sender: "user" | "themis";
  text?: string;
  response?: QueryResponse;
  timestamp: string;
}

const STAGES = [
  "1. Chuẩn hóa & Nạp ngữ cảnh hội thoại",
  "2. Trích xuất & Cập nhật Hồ sơ Dự án (Fact Sheet)",
  "3. Truy vấn Đồ thị Neo4j & Vector",
  "4. Sinh câu trả lời & Đối soát trích dẫn SHA-256",
];

export default function WorkbenchPage() {
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string>("");
  const [activeFactSheet, setActiveFactSheet] = useState<CaseFactSheet>({});
  const [question, setQuestion] = useState("");
  const [retrievalMode, setRetrievalMode] = useState("vector");
  const [loading, setLoading] = useState(false);
  const [loadingStage, setLoadingStage] = useState(0);
  const [messages, setMessages] = useState<MessageItem[]>([
    {
      id: "m0",
      sender: "themis",
      text: "Chào bạn! Tôi là **Themis — Trợ lý Nghiên cứu Pháp luật Căn cứ Bằng chứng**. Mọi thông tin dự án bạn cung cấp (ngành nghề, công suất, địa bàn) sẽ được tự động lưu vào **Hồ sơ Vụ việc (Fact Sheet)** và duy trì xuyên suốt phiên hội thoại.",
      timestamp: "07:30",
    },
  ]);

  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [evidenceData, setEvidenceData] = useState<EvidenceDetail | null>(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);

  // Fetch initial sessions
  useEffect(() => {
    fetchSessions();
  }, []);

  const fetchSessions = async (preferredSessionId?: string) => {
    try {
      const data = await apiFetch<SessionItem[]>("/api/sessions");
      setSessions(data);
      if (data.length > 0) {
        const targetId =
          preferredSessionId ||
          (data.some((session) => session.session_id === activeSessionId)
            ? activeSessionId
            : data[0].session_id);
        if (targetId) await handleSelectSession(targetId);
      } else {
        await createDefaultSession();
      }
    } catch (err: unknown) {
      setSessions([]);
      setActiveSessionId("");
      setMessages([
        {
          id: "session-load-error",
          sender: "themis",
          text: `⚠️ Không tải được danh sách phiên: ${err instanceof Error ? err.message : "Lỗi không xác định"}`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    }
  };

  const createDefaultSession = async () => {
    try {
      const data = await apiFetch<SessionItem>("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: "Luật Bảo vệ môi trường 2020",
          category: "Luật Bảo vệ môi trường",
        }),
      });
      await fetchSessions(data.session_id);
    } catch (err: unknown) {
      throw err;
    }
  };

  const handleSelectSession = async (sessionId: string) => {
    setActiveSessionId(sessionId);
    try {
      const data = await apiFetch<SessionDetail>(
        `/api/sessions/${encodeURIComponent(sessionId)}`,
      );
        setActiveFactSheet(data.fact_sheet || {});
        if (data.messages && data.messages.length > 0) {
          const loadedMsgs: MessageItem[] = data.messages.map((m) => ({
            id: m.id,
            sender: m.role,
            text: m.role === "user" ? m.content : undefined,
            response:
              m.role === "themis"
                ? {
                    answer: m.content,
                    citations: m.citations || [],
                    retrieval: {
                      ...(m.retrieval || {}),
                      method: m.retrieval?.method || "unknown",
                      top_k: m.retrieval?.top_k ?? 0,
                      latency_ms: m.retrieval?.latency_ms ?? 0,
                      graph_hops: m.retrieval?.graph_hops ?? 0,
                    },
                    abstained: false,
                    request_id: m.id,
                  }
                : undefined,
            timestamp: new Date(m.created_at * 1000).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            }),
          }));
          setMessages(loadedMsgs);
        } else {
          setMessages([
            {
              id: "m0",
              sender: "themis",
              text: `Đã mở phiên: **${data.title}**. Hãy nhập câu hỏi pháp lý của bạn.`,
              timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
            },
          ]);
        }
    } catch (err: unknown) {
      setMessages([
        {
          id: "session-detail-error",
          sender: "themis",
          text: `⚠️ Không mở được phiên: ${err instanceof Error ? err.message : "Lỗi không xác định"}`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    }
  };

  const handleCreateNewSession = async () => {
    const title = prompt("Nhập tiêu đề hồ sơ nghiên cứu mới:", "Tư vấn Pháp luật Dự án");
    if (!title) return;

    try {
      const data = await apiFetch<SessionItem>("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title }),
      });
      await fetchSessions(data.session_id);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Không tạo được phiên mới.");
    }
  };

  const handleDeleteSession = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm("Bạn có chắc chắn muốn xóa phiên nghiên cứu này?")) return;

    try {
      await apiFetch<{ status: string }>(`/api/sessions/${encodeURIComponent(sessionId)}`, {
        method: "DELETE",
      });
      if (sessionId === activeSessionId) setActiveSessionId("");
      await fetchSessions();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Không xóa được phiên.");
    }
  };

  const handleSendMessage = async (queryText?: string) => {
    const q = queryText || question;
    if (!q.trim() || loading || !activeSessionId) return;

    const userMsg: MessageItem = {
      id: `user-${Date.now()}`,
      sender: "user",
      text: q.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setLoading(true);
    setLoadingStage(0);

    const timer = setInterval(() => {
      setLoadingStage((prev) => (prev < STAGES.length - 1 ? prev + 1 : prev));
    }, 1100);

    try {
      const data = await apiFetch<QueryResponse>("/api/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: q.trim(),
          session_id: activeSessionId,
          retrieval_mode: retrievalMode,
          top_k: 5,
        }),
      });

      const aiMsg: MessageItem = {
        id: `ai-${Date.now()}`,
        sender: "themis",
        response: data,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, aiMsg]);

      // Update local fact sheet if backend returned new parameters
      if (data.retrieval && data.retrieval.case_facts) {
        setActiveFactSheet(data.retrieval.case_facts);
      }
    } catch (err: unknown) {
      const errorMsg: MessageItem = {
        id: `err-${Date.now()}`,
        sender: "themis",
        text: `⚠️ **Lỗi kết nối:** ${err instanceof Error ? err.message : "Không thể kết nối đến Backend."}`,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      clearInterval(timer);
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
      setEvidenceError(err instanceof Error ? err.message : "Không tải được bằng chứng.");
    } finally {
      setEvidenceLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#0F172A] flex flex-col font-sans">
      <Navbar />

      <div className="flex-1 max-w-[1600px] w-full mx-auto flex overflow-hidden">
        {/* Left Sidebar (Sessions & Case Fact Sheet Memory) */}
        <aside className="w-80 border-r border-[#E2E8F0] bg-white hidden md:flex flex-col justify-between p-4 space-y-4 shadow-2xs">
          <div className="space-y-4 overflow-y-auto">
            <button
              onClick={handleCreateNewSession}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl bg-blue-50 hover:bg-blue-100 border border-blue-200 text-xs font-semibold text-[#0062FF] transition-all shadow-2xs active:scale-95"
            >
              <Plus size={14} weight="bold" />
              <span>Tạo Hồ sơ Nghiên cứu Mới</span>
            </button>

            {/* Sessions List */}
            <div className="space-y-1">
              <span className="text-[10.5px] font-mono uppercase tracking-wider text-slate-400 font-semibold px-2">
                Hồ sơ Phiên làm việc ({sessions.length})
              </span>
              <div className="space-y-1.5 mt-2">
                {sessions.map((sess) => (
                  <div
                    key={sess.session_id}
                    onClick={() => handleSelectSession(sess.session_id)}
                    className={`w-full text-left p-3 rounded-xl text-xs flex items-center justify-between transition-all cursor-pointer group ${
                      activeSessionId === sess.session_id
                        ? "bg-blue-50 border border-blue-200 text-[#0062FF] font-semibold shadow-2xs"
                        : "text-slate-600 hover:bg-slate-50 hover:text-[#062B63] border border-transparent"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 truncate flex-1 mr-2">
                      <FolderOpen
                        size={15}
                         className={activeSessionId === sess.session_id ? "text-[#0062FF]" : "text-slate-400"}
                      />
                      <span className="truncate">{sess.title}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-mono text-slate-400">
                        {sess.message_count || 0}
                      </span>
                      <button
                         onClick={(e) => handleDeleteSession(sess.session_id, e)}
                        className="opacity-0 group-hover:opacity-100 p-1 hover:text-red-500 transition-opacity"
                        title="Xóa phiên"
                      >
                        <Trash size={12} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Case Fact Sheet Inspector (Tier 2 Memory) */}
            <div className="p-4 rounded-2xl bg-slate-50/80 border border-[#E2E8F0] space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-bold text-[#062B63] font-sans">
                <IdentificationBadge size={16} className="text-[#0062FF]" weight="bold" />
                <span>Hồ sơ Tham số Vụ việc (Fact Sheet)</span>
              </div>
              <p className="text-[11px] text-slate-500 leading-normal font-sans">
                Bộ nhớ ngữ cảnh dự án được trích xuất tự động qua các lượt hội thoại:
              </p>

              <div className="space-y-1.5 text-xs font-mono">
                <div className="flex justify-between p-1.5 rounded-lg bg-white border border-[#E2E8F0]">
                  <span className="text-slate-500 font-sans">Phân nhóm:</span>
                  <span className="font-semibold text-[#0062FF]">
                    {activeFactSheet.project_group || "Chưa xác định"}
                  </span>
                </div>
                <div className="flex justify-between p-1.5 rounded-lg bg-white border border-[#E2E8F0]">
                  <span className="text-slate-500 font-sans">Ngành nghề:</span>
                  <span className="font-semibold text-slate-800">
                    {activeFactSheet.industry || "Chưa xác định"}
                  </span>
                </div>
                <div className="flex justify-between p-1.5 rounded-lg bg-white border border-[#E2E8F0]">
                  <span className="text-slate-500 font-sans">Công suất:</span>
                  <span className="font-semibold text-slate-800">
                    {activeFactSheet.capacity || "Chưa xác định"}
                  </span>
                </div>
                <div className="flex justify-between p-1.5 rounded-lg bg-white border border-[#E2E8F0]">
                  <span className="text-slate-500 font-sans">Địa bàn:</span>
                  <span className="font-semibold text-slate-800">
                    {activeFactSheet.location || "Chưa xác định"}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Quick Retrieval Mode */}
          <div className="p-3.5 rounded-2xl bg-slate-50 border border-[#E2E8F0] space-y-2.5 text-xs">
            <div className="flex items-center justify-between text-slate-600 font-semibold font-sans">
              <span>Chế độ Tra cứu:</span>
              <span className="font-mono text-[#0062FF] font-bold">
                {retrievalMode === "vector_cypher" ? "GraphRAG (thử nghiệm)" : "Vector"}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-1 bg-slate-200/70 p-1 rounded-xl border border-slate-200">
              <button
                onClick={() => setRetrievalMode("vector_cypher")}
                className={`py-1.5 rounded-lg text-[11px] font-semibold transition-all ${
                  retrievalMode === "vector_cypher"
                    ? "bg-white text-[#0062FF] shadow-xs"
                    : "text-slate-600 hover:text-[#062B63]"
                }`}
              >
                Graph + Vector (thử nghiệm)
              </button>
              <button
                onClick={() => setRetrievalMode("vector")}
                className={`py-1.5 rounded-lg text-[11px] font-semibold transition-all ${
                  retrievalMode === "vector"
                    ? "bg-white text-[#0062FF] shadow-xs"
                    : "text-slate-600 hover:text-[#062B63]"
                }`}
              >
                Vector Only
              </button>
            </div>
          </div>
        </aside>

        {/* Main Chat Canvas */}
        <main className="flex-1 flex flex-col justify-between bg-[#F8FAFC] relative">
          {/* Active Session Header Bar */}
          <div className="h-13 border-b border-[#E2E8F0] px-6 flex items-center justify-between bg-white backdrop-blur-sm text-xs shadow-2xs">
            <div className="flex items-center gap-2.5">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
              <span className="font-bold text-[#062B63] font-sans text-sm">
                 {sessions.find((s) => s.session_id === activeSessionId)?.title || "Phiên Nghiên cứu Pháp luật"}
              </span>
              <span className="text-slate-400 text-xs font-mono">· ID: {activeSessionId}</span>
            </div>

            <div className="flex items-center gap-4 text-slate-500 font-mono text-[11.5px]">
              <span>Memory: SQLite Persisted</span>
              <span>·</span>
              <span className="text-emerald-700 font-semibold">Semantic Cache: Active</span>
            </div>
          </div>

          {/* Messages Scroll Area */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-6 max-w-4xl mx-auto w-full">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex gap-3.5 ${
                  msg.sender === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {msg.sender === "themis" && (
                  <div className="w-8 h-8 rounded-xl bg-blue-50 border border-blue-200 flex-shrink-0 flex items-center justify-center text-[#0062FF] mt-1 shadow-2xs">
                    <Scales size={16} weight="bold" />
                  </div>
                )}

                <div
                  className={`max-w-2xl ${
                    msg.sender === "user"
                      ? "bg-[#0062FF] text-white rounded-3xl rounded-tr-sm p-4 text-sm font-medium shadow-sm"
                      : "w-full"
                  }`}
                >
                  {msg.text && (
                    <div
                      className={`text-sm leading-relaxed font-sans ${
                        msg.sender === "user"
                          ? "text-white whitespace-pre-wrap"
                          : "p-5 rounded-2xl bg-white border border-[#E2E8F0] text-slate-800 shadow-sm whitespace-pre-wrap font-normal"
                      }`}
                    >
                      {msg.text}
                    </div>
                  )}

                  {msg.response && (
                    <AnswerCard
                      response={msg.response}
                      onOpenCitation={handleOpenCitation}
                    />
                  )}
                  <span
                    className={`text-[10px] font-mono mt-1 block text-right ${
                      msg.sender === "user" ? "text-blue-100" : "text-slate-400"
                    }`}
                  >
                    {msg.timestamp}
                  </span>
                </div>
              </div>
            ))}

            {/* Loading stage bar */}
            {loading && (
              <div className="p-4 rounded-2xl bg-blue-50/60 border border-blue-200 space-y-2 max-w-xl animate-pulse">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-[#0062FF] font-sans">
                    {STAGES[loadingStage]}
                  </span>
                  <span className="font-mono text-slate-500">
                    {loadingStage + 1}/{STAGES.length}
                  </span>
                </div>
                <div className="w-full bg-blue-200/60 rounded-full h-1.5 overflow-hidden">
                  <div
                    className="bg-[#0062FF] h-1.5 rounded-full transition-all duration-300"
                    style={{ width: `${((loadingStage + 1) / STAGES.length) * 100}%` }}
                  />
                </div>
              </div>
            )}
          </div>

          {/* Sticky Bottom Input Area */}
          <div className="p-4 border-t border-[#E2E8F0] bg-white shadow-md">
            <div className="max-w-4xl mx-auto space-y-3">
              {messages.length <= 2 && !loading && (
                <PromptSelector onSelectPrompt={(p) => handleSendMessage(p)} />
              )}

              <div className="relative flex flex-col gap-2 sm:block">
                <textarea
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleSendMessage();
                    }
                  }}
                  placeholder="Hỏi tiếp về điều khoản này hoặc cung cấp thêm thông số dự án..."
                  rows={2}
                  className="w-full bg-slate-50/80 hover:bg-slate-50 focus:bg-white rounded-2xl p-3.5 sm:pr-24 text-sm text-slate-900 placeholder:text-slate-400 border border-[#E2E8F0] focus:border-[#0062FF] focus:outline-none resize-none font-sans font-medium transition-all shadow-2xs"
                />
                <button
                  onClick={() => handleSendMessage()}
                  disabled={loading || !question.trim() || !activeSessionId}
                  className="w-full sm:w-auto sm:absolute sm:right-3 sm:bottom-3.5 flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-[#0062FF] hover:bg-[#0052CC] disabled:opacity-40 text-white font-semibold text-xs transition-all shadow-sm active:scale-95"
                >
                  {loading ? (
                    <ArrowsClockwise size={14} className="animate-spin" />
                  ) : (
                    <>
                      <span>Gửi</span>
                      <PaperPlaneRight size={14} weight="bold" />
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </main>
      </div>

      {/* Slide-over Evidence Drawer */}
      <EvidenceDrawer
        evidenceId={selectedEvidenceId}
        evidenceData={evidenceData}
        isLoading={evidenceLoading}
        error={evidenceError}
        onClose={() => {
          setSelectedEvidenceId(null);
          setEvidenceData(null);
          setEvidenceError(null);
        }}
      />
    </div>
  );
}
