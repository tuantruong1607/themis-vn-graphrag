# Đợt 1: Số liệu thật và cổng an toàn — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Themis từ chối đúng khi thiếu căn cứ, và mọi con số công bố đều đến từ một lần đo tái tạo được.

**Architecture:** Sửa hai node LangGraph để chặn khi không chắc. Tách phần chạy pipeline khỏi phần memory để benchmark không đụng cache. Gộp ba script đánh giá thành một runner đo vector và vector_cypher trên cùng câu hỏi.

**Tech Stack:** Python 3.11+, FastAPI, LangGraph, Neo4j, numpy, pytest, Next.js 14.

**Spec:** `docs/superpowers/specs/2026-12-26-themis-rework-design.md` (đợt 1 ở mục 6)

## Global Constraints

- Không thêm dependency mới.
- Test đơn vị không gọi mạng, Neo4j hay LLM.
- Mọi delta trong báo cáo tính từ hai lần đo trong cùng một run; cấm hằng số baseline.
- Chuỗi hiển thị cho người dùng viết bằng tiếng Việt.
- Không đổi `evaluation/test_ids.json`.
- 43 test hiện có phải tiếp tục đạt, trừ các lời gọi cần cập nhật theo chữ ký mới.

## Review Focus

- LLM trả JSON hỏng (`extract_structured` trả `{}`) → từ chối, không coi là đã kiểm (Task 2).
- LLM trả `"false"` dạng chuỗi → hiểu là sai, vì `bool("false")` là `True` (Task 1).
- Database cache cũ còn câu trả lời từ trước khi sửa → không được phục vụ lại (Task 3).
- Một câu lỗi mạng giữa benchmark → ghi là lỗi và hiện trong báo cáo, không tính là 0 điểm (Task 5).
- Chạy tiếp từ checkpoint của bộ câu hỏi hoặc commit khác → bỏ checkpoint đó (Task 5).

---

### Task 1: Dùng kết luận "đủ căn cứ" của bước chấm

**Files:** Create `app/utils/parsing.py`; Modify `app/nodes/grade_evidence.py`, `app/prompts.py`; Test `tests/test_evidence_gate.py`

**Interfaces — Produces:** `parse_bool(value: Any) -> bool | None`

- [ ] **Step 1: Viết test**

```python
import pytest
from unittest.mock import MagicMock
from app.nodes.grade_evidence import grade_evidence_node
from app.schemas import EvidenceItem
from app.utils.parsing import parse_bool

EID = "sha256:" + "1" * 64

def grade(keep, **extra):
    llm = MagicMock()
    llm.extract_structured.return_value = {
        "evaluations": [{"evidence_id": EID, "score": 0.9, "keep": keep}], **extra}
    state = {"question": "q", "retrieved_items": [EvidenceItem(evidence_id=EID, content="c", score=0.9)]}
    return grade_evidence_node(state, llm_client=llm)

@pytest.mark.parametrize("raw,expected", [
    (True, True), (False, False), ("true", True), ("False", False),
    ("Có", True), (" không ", False), (None, None), ("maybe", None), (1, None)])
def test_parse_bool(raw, expected):
    assert parse_bool(raw) is expected

@pytest.mark.parametrize("flag", [False, "false"])
def test_insufficient_evidence_abstains(flag):
    assert grade(True, is_sufficient=flag)["should_abstain"] is True

def test_sufficient_evidence_proceeds():
    assert grade(True, is_sufficient=True)["should_abstain"] is False

def test_missing_flag_keeps_relevance_decision():
    assert grade(True)["should_abstain"] is False

def test_string_false_keep_is_dropped():
    assert grade("false", is_sufficient=True)["graded_items"] == []
```

- [ ] **Step 2:** `pytest tests/test_evidence_gate.py -q` → FAIL (`app.utils.parsing` chưa có).
- [ ] **Step 3:** Cài `parse_bool`: chuẩn hóa NFC, strip, casefold; nhận `true/false`, `có/không`, `yes/no`; còn lại trả `None`. Trong `grade_evidence_node`, `keep` cần `parse_bool(...) is True`; `should_abstain` đúng khi không còn item **hoặc** `parse_bool(res.get("is_sufficient")) is False`. Ghi `trace["is_sufficient"]`.
- [ ] **Step 4:** Thêm vào `DOC_GRADER_SYSTEM_PROMPT`, ngay trước phần định dạng JSON:

```text
QUY TẮC CHẤM "is_sufficient" CHO TOÀN BỘ DANH SÁCH:
- true: các đoạn được giữ, gộp lại, trả lời trực tiếp được MỌI vế của câu hỏi.
- false: thiếu ít nhất một vế, hoặc câu hỏi cần con số, thời hạn, thẩm quyền, thủ tục mà các đoạn chỉ nhắc chủ đề nhưng không nêu.
- Cùng chủ đề KHÔNG có nghĩa là đủ căn cứ.
```

- [ ] **Step 5:** `pytest -q` → PASS toàn bộ.
- [ ] **Step 6:** Commit `fix: abstain when the grader finds the evidence insufficient`.

### Task 2: Trích dẫn không được bịa hộ, bước kiểm lỗi thì từ chối

**Files:** Modify `app/nodes/validate_citations.py`; Test `tests/test_citation_gate.py`

**Interfaces — Consumes:** `parse_bool` (Task 1)

- [ ] **Step 1: Viết test**

```python
import pytest
from unittest.mock import MagicMock
from app.nodes.validate_citations import validate_citations_node
from app.schemas import EvidenceItem

IDS = ["sha256:" + str(i) * 64 for i in range(1, 6)]
ITEMS = [EvidenceItem(evidence_id=e, content=f"noi-dung-{i}") for i, e in enumerate(IDS, 1)]

def validate(answer, verdict):
    llm = MagicMock()
    llm.extract_structured.return_value = verdict
    return validate_citations_node({"answer": answer, "graded_items": ITEMS}, llm_client=llm), llm

def test_answer_without_citation_abstains():
    res, _ = validate("Doanh nghiệp phải lưu hồ sơ.", {"grounded": "có"})
    assert res["should_abstain"] is True and res["citations"] == []

@pytest.mark.parametrize("verdict", [{}, {"grounded": "không"}, {"grounded": "???"}])
def test_unconfirmed_grounding_abstains(verdict):
    assert validate(f"A [{IDS[0]}]", verdict)[0]["should_abstain"] is True

def test_grounding_check_sees_every_evidence_item():
    _, llm = validate(f"A [{IDS[4]}]", {"grounded": "có"})
    assert "noi-dung-5" in llm.extract_structured.call_args.kwargs["prompt"]

def test_citations_keep_answer_order_without_duplicates():
    res, _ = validate(f"A [{IDS[2]}] B [{IDS[0]}] C [{IDS[2]}]", {"grounded": "có"})
    assert [c.evidence_id for c in res["citations"]] == [IDS[2], IDS[0]]
```

- [ ] **Step 2:** `pytest tests/test_citation_gate.py -q` → FAIL.
- [ ] **Step 3:** Bỏ đoạn tự gắn `graded_items[0]`; không có mã trích dẫn thì từ chối trước khi gọi LLM. Gửi toàn bộ `graded_items` cho bước kiểm. Chỉ qua khi `parse_bool(res.get("grounded")) is True`. Loại trùng bằng `dict.fromkeys`.
- [ ] **Step 4:** `pytest -q` → PASS.
- [ ] **Step 5:** Commit `fix: never attach citations the model did not make`.

### Task 3: Mặc định vector và cache không trả câu cũ

**Files:** Modify `app/nodes/retrieve.py`, `app/workflow.py`, `app/memory/semantic.py`, `frontend/src/app/page.tsx:33`, `docs/api-contract.md`; Test `tests/test_retrieval_mode.py`, `tests/test_memory.py`

**Interfaces — Produces:**
- `app.workflow.PIPELINE_VERSION: str = "2"`
- `app.workflow.execute_pipeline(question: str, retrieval_mode: str = "vector", top_k: int = 5, chat_history: str = "", session_id: str = "", case_facts: dict | None = None) -> GraphState`: chạy graph, không đọc hay ghi memory; `trace` có `request_id` và `total_latency_ms`
- `SemanticMemory.lookup(normalized_question: str, cache_key: str) -> QueryResponse | None`
- `SemanticMemory.store_verified_qa(..., cache_key: str)`; `MemoryManager.record_turn(..., cache_key: str)`

- [ ] **Step 1: Viết test**
  - `test_adaptive_uses_vector_retriever`: patch hai lớp retriever trong `app.nodes.retrieve`; `retrieval_mode="adaptive"` gọi `VectorRetriever`, không gọi `VectorCypherRetriever`.
  - `test_execute_pipeline_does_not_touch_memory`: patch `get_workflow_app` trả graph giả và `get_memory_manager` ném lỗi; `execute_pipeline("q")` vẫn trả state.
  - `test_cache_is_scoped_by_key`: lưu với `"2:vector"`; `lookup(q, "2:vector")` có kết quả, `lookup(q, "2:vector_cypher")` là `None`.
  - `test_legacy_cache_rows_are_ignored`: tạo database bằng schema cũ (không có cột `cache_key`) với một dòng; mở `SemanticMemory` không lỗi, `lookup` là `None`, dòng cũ vẫn còn.
- [ ] **Step 2:** `pytest tests/test_retrieval_mode.py tests/test_memory.py -q` → FAIL.
- [ ] **Step 3:** Cài đặt. `adaptive` đi nhánh vector. `run_workflow` gọi `execute_pipeline` và dùng khóa `f"{PIPELINE_VERSION}:{retrieval_mode}"`. `_init_db` thêm cột `cache_key TEXT` bằng `ALTER TABLE` khi `PRAGMA table_info` chưa có; SQL lọc theo `cache_key`. Cập nhật lời gọi trong test cũ.
- [ ] **Step 4:** Đổi mặc định trang demo sang `"vector"`, nhãn chế độ kia thành "GraphRAG (thử nghiệm)" như ở workbench. Ghi trong `docs/api-contract.md` rằng `adaptive` hiện dùng vector.
- [ ] **Step 5:** `pytest -q` và `cd frontend && npm ci && npx tsc --noEmit` → PASS.
- [ ] **Step 6:** Commit `fix: default to vector retrieval and scope the answer cache`.

### Task 4: Hàm đo thuần

**Files:** Create `evaluation/__init__.py`, `evaluation/metrics.py`; Test `tests/test_eval_metrics.py`

**Interfaces — Produces:**
- `citation_scores(cited: list[str], gold: list[str]) -> dict[str, float]` với khóa `precision`, `recall`, `f1`
- `bootstrap_ci(values: list[float], n_resamples: int = 2000, seed: int = 0) -> tuple[float, float]`
- `paired_delta(base: dict[int, float], other: dict[int, float]) -> dict[str, float]` với khóa `mean`, `lo`, `hi`, `n`; mean = other − base
- `judge_answer(question: str, answer: str, contexts: list[str], llm: LLMClient) -> dict[str, float] | None` với khóa `faithfulness`, `relevance`

- [ ] **Step 1: Viết test**

```python
import pytest
from unittest.mock import MagicMock
from evaluation.metrics import bootstrap_ci, citation_scores, judge_answer, paired_delta

def test_citation_scores():
    s = citation_scores(["a", "b"], ["a", "c"])
    assert s == {"precision": 0.5, "recall": 0.5, "f1": 0.5}
    assert citation_scores([], ["a"])["f1"] == 0.0

def test_bootstrap_is_deterministic_and_ordered():
    v = [0.0, 1.0] * 20
    assert bootstrap_ci(v) == bootstrap_ci(v)
    lo, hi = bootstrap_ci(v)
    assert lo < 0.5 < hi

def test_paired_delta_can_be_negative():
    d = paired_delta({1: 1.0, 2: 1.0}, {1: 0.0, 2: 1.0})
    assert d["mean"] == -0.5 and d["n"] == 2

def test_paired_delta_rejects_different_questions():
    with pytest.raises(ValueError):
        paired_delta({1: 1.0}, {2: 1.0})

@pytest.mark.parametrize("raw", [{}, {"faithfulness": 0.9}, {"faithfulness": "x", "relevance": 1}, {"faithfulness": 1.4, "relevance": 1}])
def test_bad_judge_output_is_missing_not_a_score(raw):
    llm = MagicMock()
    llm.extract_structured.return_value = raw
    assert judge_answer("q", "a", ["c"], llm) is None

def test_judge_exception_is_missing():
    llm = MagicMock()
    llm.extract_structured.side_effect = TimeoutError
    assert judge_answer("q", "a", ["c"], llm) is None
```

- [ ] **Step 2:** `pytest tests/test_eval_metrics.py -q` → FAIL.
- [ ] **Step 3:** Cài đặt. Prompt giám khảo lấy lại tiêu chí ở `run_ragas_full_eval.py`, nhận **mọi** context, mô tả kiểu JSON bằng `<số từ 0 đến 1>` và không chứa điểm mẫu.
- [ ] **Step 4:** `pytest tests/test_eval_metrics.py -q` → PASS.
- [ ] **Step 5:** Commit `feat: add evaluation metrics that report missing scores as missing`.

### Task 5: Một runner, một báo cáo

**Files:** Create `evaluation/run_benchmark.py`, `evaluation/report.py`; Delete `evaluation/run_answer_eval.py`, `evaluation/run_light_benchmark.py`, `evaluation/run_ragas_full_eval.py`; Move các file `answer_eval_*`, `ragas_full_*`, `benchmark_light_*` sang `evaluation/reports/archive/`; Modify `.gitignore`; Test `tests/test_benchmark_runner.py`

**Interfaces**
- Consumes: `execute_pipeline`, `PIPELINE_VERSION` (Task 3); mọi hàm ở Task 4
- Produces:
  - `run_benchmark(cases: list[dict], modes: list[str], top_k: int, execute: Callable, judge: Callable, checkpoint: Path, commit: str) -> dict`
  - `render_report(run: dict) -> str`
  - CLI `python -m evaluation.run_benchmark --modes vector vector_cypher [--limit N]`, ghi `evaluation/reports/benchmark.json` và `benchmark.md`

`run` gồm `metadata` (`run_key`, `commit`, `questions_sha256`, `pipeline_version`, `top_k`, `n_questions`, `evaluated_at`), `summary[mode]`, `deltas[mode]` so với mode đầu tiên, và `cases`.
Mỗi `summary[mode]` có `hit_at_1`, `hit_at_5`, `citation_f1`, `correct_abstention`, `false_abstention`, `faithfulness`, `relevance` dạng `{mean, lo, hi, n}`, cùng `latency_p50_ms`, `latency_p95_ms`, `errors`, `judge_missing`.

- [ ] **Step 1: Viết test** với `execute` và `judge` giả:
  - `test_every_mode_sees_the_same_questions`.
  - `test_error_is_counted_not_scored`: `execute` ném `RuntimeError` ở 1/3 câu; `errors == 1`, `n` giảm 1 và delta chỉ tính trên các câu cả hai mode đều xong.
  - `test_refusals_are_not_judged`: câu bị từ chối không gọi `judge`, không vào `faithfulness`.
  - `test_checkpoint_resumes_same_run`: chạy lần hai cùng khóa thì `execute` không được gọi.
  - `test_checkpoint_ignored_when_questions_or_commit_change`.
  - `test_errors_are_retried_on_resume`.
  - `test_report_shows_regression_as_negative`: delta Hit@1 −0.725 hiển thị `-72.5`, không có `+-`.
  - `test_report_flags_incomplete_run`: có lỗi thì báo cáo chứa "CHƯA HOÀN TẤT".
- [ ] **Step 2:** `pytest tests/test_benchmark_runner.py -q` → FAIL.
- [ ] **Step 3:** Cài đặt. `run_key` là SHA-256 của câu hỏi, modes, `top_k`, `PIPELINE_VERSION`, commit; checkpoint lưu kèm khóa này. Hit@k tính trên `retrieved_items`; context cho giám khảo là `graded_items`. Báo cáo chỉ in số và chú thích cách đo, không có lời khen. CLI dừng với thông báo rõ khi working tree chưa commit, vì commit không mô tả đúng code đang đo.
- [ ] **Step 4:** Thêm `evaluation/reports/archive/README.md` nói rõ: các file này đo trên bộ câu hỏi cũ, cột baseline là hằng số, không dùng để so sánh. Thêm `evaluation/reports/*_checkpoint.json` vào `.gitignore`.
- [ ] **Step 5:** `pytest -q` → PASS.
- [ ] **Step 6:** Commit `feat: replace three evaluators with one measured benchmark`.

### Task 6: Sửa số đã công bố

**Files:** Modify `report.md`, `README.md`; Test `tests/test_published_numbers.py`

- [ ] **Step 1: Viết test**

```python
import json
from pathlib import Path

RAW = json.loads(Path("evaluation/reports/retrieval_baseline_raw.json").read_text(encoding="utf-8"))
REPORT = Path("report.md").read_text(encoding="utf-8")

def test_report_quotes_measured_retrieval_numbers():
    for mode in ("vector", "vector_cypher"):
        m = RAW["summary"][mode]["overall_answerable"]
        for key in ("hit_at_1", "hit_at_5"):
            assert f"{m[key] * 100:.1f}%" in REPORT

def test_unsupported_claims_are_gone():
    for claim in ("97.5%", "94.0%", "88.5%", "92.0%", "85–90%", "Rò rỉ PII"):
        assert claim not in REPORT
```

- [ ] **Step 2:** `pytest tests/test_published_numbers.py -q` → FAIL.
- [ ] **Step 3:** Viết lại mục 5 của `report.md`: bảng vector và vector_cypher từ `retrieval_baseline_raw.json`, một câu nói rõ đồ thị hiện làm truy xuất kém đi nên không còn là mặc định, và một mục "Đính chính" nói các số cũ đã gỡ vì hai lý do: faithfulness và relevance đo trên bộ câu hỏi cũ, tính cả điểm mặc định khi giám khảo lỗi; các số còn lại không có file kết quả chứng minh. Sửa mục 3, 4, 8 ở chỗ nói đồ thị cải thiện kết quả. README: cập nhật mục đánh giá, lệnh benchmark mới và link spec.
- [ ] **Step 4:** `pytest -q` → PASS.
- [ ] **Step 5:** Commit `docs: publish only measured benchmark numbers`.

### Task 7: Đo lại với hệ thống thật

Cần `NEO4J_*`, `LLM_API_KEY`, `LLM_MODEL`, `EMBEDDING_MODEL` trong môi trường. Thiếu thì dừng ở đây và báo chủ repo; không điền số thay thế.

**Files:** Create `evaluation/reports/benchmark.json`, `evaluation/reports/benchmark.md`; Modify `report.md`

- [ ] **Step 1:** `python -m evaluation.run_benchmark --modes vector vector_cypher --limit 3` → 3 câu × 2 mode, `errors == 0`.
- [ ] **Step 2:** Chạy đủ 60 câu → `errors == 0` ở cả hai mode. Còn lỗi thì chạy lại lệnh để tiếp tục từ checkpoint.
- [ ] **Step 3:** Đọc tay mọi câu bị từ chối nhầm. Ghi trong `report.md` tỷ lệ từ chối đúng và từ chối nhầm cạnh nhau, kể cả khi kết quả xấu.
- [ ] **Step 4:** Commit `docs: add end-to-end benchmark for the safety gate`.
