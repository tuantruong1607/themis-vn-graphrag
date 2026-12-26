"""Render a benchmark run as Markdown, using only numbers found in the run."""

from __future__ import annotations

from typing import Any

LABELS = {
    "hit_at_1": "Hit@1",
    "hit_at_5": "Hit@5",
    "citation_f1": "Citation F1",
    "correct_abstention": "Từ chối đúng (câu bẫy)",
    "false_abstention": "Từ chối nhầm (câu có đáp án)",
    "faithfulness": "Faithfulness (LLM chấm)",
    "relevance": "Relevance (LLM chấm)",
}
MISSING = "không có dữ liệu"


def _value(m: dict[str, Any] | None) -> str:
    if m is None:
        return MISSING
    return f"{m['mean'] * 100:.1f}% [{m['lo'] * 100:.1f}, {m['hi'] * 100:.1f}] (n={m['n']})"


def _delta(m: dict[str, Any] | None) -> str:
    if m is None:
        return MISSING
    return f"{m['mean'] * 100:+.1f} [{m['lo'] * 100:+.1f}, {m['hi'] * 100:+.1f}] (n={m['n']})"


def _row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def render_report(run: dict[str, Any]) -> str:
    """Return the Markdown report for one run."""
    meta, summary, deltas = run["metadata"], run["summary"], run["deltas"]
    modes = meta["modes"]
    lines = ["# Benchmark Themis", ""]
    errors = sum(summary[m]["errors"] for m in modes)
    if errors:
        lines += [f"> **CHƯA HOÀN TẤT:** {errors} lượt chạy bị lỗi và không được tính điểm.", ""]
    lines += [
        f"- Thời điểm: `{meta['evaluated_at']}`",
        f"- Commit: `{meta['commit']}` · pipeline `{meta['pipeline_version']}`",
        "- Cấu hình (LLM trả lời cũng là LLM chấm): "
        + ", ".join(f"{k}=`{v}`" for k, v in meta["settings"].items()),
        f"- Bộ câu hỏi: {meta['n_questions']} câu, SHA-256 `{meta['questions_sha256']}`",
        f"- top_k: {meta['top_k']}",
        "",
        _row(["Chỉ số", *modes, *(f"Δ {m} − {modes[0]} (điểm %)" for m in modes[1:])]),
        _row(["---"] * (2 * len(modes))),
    ]
    for key, label in LABELS.items():
        values = [_value(summary[m][key]) for m in modes]
        lines.append(_row([label, *values, *(_delta(deltas[m][key]) for m in modes[1:])]))
    blanks = [""] * (len(modes) - 1)
    for key, label in (("latency_p50_ms", "Độ trễ p50"), ("latency_p95_ms", "Độ trễ p95")):
        cells = [MISSING if summary[m][key] is None else f"{summary[m][key]:.0f} ms" for m in modes]
        lines.append(_row([label, *cells, *blanks]))
    for key, label in (("errors", "Lượt lỗi"), ("judge_missing", "Thiếu điểm LLM chấm")):
        lines.append(_row([label, *(str(summary[m][key]) for m in modes), *blanks]))
    lines += [
        "",
        "Cách đọc:",
        "",
        "- Khoảng trong ngoặc vuông là CI95 bootstrap. "
        "Δ chỉ tính trên các câu cả hai chế độ có điểm.",
        "- Hit@k, Citation F1 và từ chối nhầm chỉ tính trên câu có đáp án. "
        "Câu bị từ chối nhầm có Citation F1 bằng 0.",
        "- Faithfulness và Relevance chỉ tính trên câu được trả lời, không tính câu từ chối.",
        "",
    ]
    return "\n".join(lines)
