# Themis rework: thiết kế

Ngày 26/12/2026. Mục đích: **portfolio**. Người đọc chính là nhà tuyển dụng và kỹ sư AI mở repo, chạy demo và kiểm tra số liệu.

## 1. Vì sao làm lại

| Hiện trạng | Bằng chứng |
|---|---|
| Thêm đồ thị làm truy xuất kém đi: Hit@1 82,5% → 10%, Hit@5 95% → 85% (40 câu có đáp án) | `evaluation/reports/retrieval_baseline.md` |
| Trang demo lại mặc định dùng chế độ đồ thị | `frontend/src/app/page.tsx:33` |
| Số trong `report.md` (context precision 88,5%, từ chối 85–90%) không có file kết quả nào chứng minh | `evaluation/reports/` |
| Baseline 62,5% / 70% / 35% viết cứng trong script, không phải số đo | `evaluation/run_*.py` |
| Báo cáo RAGAS và answer eval chạy trên bộ câu hỏi khác bộ hiện tại (chỉ trùng 7/60 câu), nên không so được với nhau | `evaluation/test_ids.json` |
| Hỏi LLM "bằng chứng đủ chưa" nhưng bỏ qua câu trả lời | `app/nodes/grade_evidence.py:86` |
| Câu trả lời không dẫn nguồn vẫn được tự gắn một nguồn | `app/nodes/validate_citations.py` |
| Corpus là đoạn trích từ bộ hỏi đáp, nhiều đoạn không rõ Điều nào | `ingestion/hierarchical_parser.py` |

## 2. Mục tiêu

- Mọi con số công bố đều tái tạo được từ một file kết quả trong repo.
- Trả lời trên **toàn văn** pháp luật môi trường, đúng hiệu lực tại một ngày (`as_of`).
- Mỗi ý dẫn tới đúng Điều/Khoản và mở được nguyên văn. Thiếu căn cứ thì từ chối.
- Đồ thị chỉ được bật mặc định khi benchmark chứng minh nó có ích.
- Gọi được từ Onyx, Claude hoặc MCP client khác.

**Ngoài phạm vi:** tài khoản, phân quyền, nhiều tổ chức, connector, các lĩnh vực luật khác, tư vấn pháp lý.

**Sẽ là thất bại nếu:** số đẹp nhưng không kiểm chứng được, hoặc repo thành một bản fork của Onyx.

## 3. Các hướng đã xét

| Hướng | Được | Mất |
|---|---|---|
| **A. Themis độc lập, học cách làm của Onyx (đã chọn)** | Phần pháp lý tự làm nổi bật; triển khai nhẹ | Tự giữ giao diện |
| B. Onyx làm giao diện, Themis là công cụ phía sau | Có sẵn chat, đăng nhập | Hơn 10 dịch vụ; người xem khó thấy phần tự làm |
| C. Fork Onyx rồi thêm phần pháp lý | Nhiều tính năng ngay | Khoảng 1,4 triệu dòng Python của người khác; công cụ đồ thị của Onyx chưa được cài đặt |

Học từ Onyx: tìm kiếm kết hợp, lọc theo metadata, MCP server. Không chép code từ Onyx; các thư mục `ee` có giấy phép riêng.

## 4. Kiến trúc đích

```
Kho văn bản luật (nguồn ngoài)            Themis
crawl → hiệu lực → chunk → embed          nạp gói → Neo4j (vector + đồ thị)
        └─ gói dữ liệu parquet ──────────►  câu hỏi + as_of
                                              → tra thẳng "Điều N + số hiệu" | dense + sparse
                                              → (tùy chọn) đi theo dẫn chiếu
                                              → kiểm đủ căn cứ → trả lời → kiểm trích dẫn
                                              → Web UI | REST | MCP
```

### Dữ liệu
- Themis **không tự crawl hay chunk**. Nó nạp gói parquet do kho văn bản luật xuất: chunk theo Khoản, prefix, `valid_from/valid_to`, Điều cha, embedding BGE-M3 dense và sparse, văn bản, quan hệ giữa văn bản.
- Phạm vi môi trường, lõi dự kiến: 72/2020/QH14, 08/2022/NĐ-CP, 05/2025/NĐ-CP, 45/2022/NĐ-CP, 02/2022/TT-BTNMT, 07/2025/TT-BTNMT. Cần đối chiếu danh sách này với nguồn chính thức.
- Gói chỉ gồm văn bản quy phạm từ nguồn được phép công khai. Khi nạp, từ chối chunk không ghi nguồn hoặc nguồn chỉ cho dùng nội bộ.
- Tài liệu và code của Themis chỉ mô tả định dạng gói, không mô tả bên trong kho nguồn.

### Embedding
- Dùng **BGE-M3 tự chạy**, không gọi API embedding trả phí.
- Embed hàng loạt cho corpus chạy trên **GPU Kaggle**, trả về parquet dense + sparse. Câu hỏi được embed tại backend bằng cùng model.
- Trước khi nạp, so một mẫu Kaggle với bản chạy local: cosine nhỏ nhất ≥ 0,999. Gói dữ liệu ghi tên model; lệch với model đang chạy thì từ chối nạp.
- Áp dụng từ đợt 2 cùng corpus mới. Đợt 1 giữ embedding hiện có vì corpus cũ sẽ bị thay.

### Đồ thị
- Giữ Neo4j, thay nội dung: bỏ thực thể do LLM trích, dùng `Document → Article → Clause`, quan hệ `SUA_DOI/THAY_THE/BAI_BO/...` giữa văn bản và `REFERS_TO` giữa các Điều, trích bằng luật từ cụm "theo quy định tại Điều N".

### Truy xuất
Dựa trên các lần đo trước, sẽ đo lại trên corpus của Themis:
- Chunk cấp Khoản kèm Điều cha không quá 1.000 token; dense + sparse BGE-M3, trọng số sparse 0,1–0,2, không dùng RRF chia đều.
- Lọc theo `as_of`; khi câu hỏi nêu rõ số hiệu và Điều thì lọc theo chúng.
- **Reranker không bật mặc định**: với BGE-M3 nó không tăng recall@1 mà tốn khoảng 2 giây/câu trên CPU. Đây là thay đổi so với ý ban đầu "thêm một reranker thật".
- Đồ thị chỉ bật mặc định khi Recall@5 trên nhóm câu dẫn chiếu tăng với cận dưới CI95 lớn hơn 0, và không nhóm nào khác giảm quá 2 điểm.

### Trả lời
- LLM trích dẫn bằng nhãn ngắn, server đổi sang mã Khoản. Không có trích dẫn, trích dẫn lạ hoặc bước kiểm lỗi thì từ chối.
- Hiển thị số hiệu, Điều/Khoản, hiệu lực và nguyên văn.

### MCP
Ba công cụ chỉ đọc: `themis_search(query, as_of)`, `themis_get_article(so_ky_hieu, dieu, as_of)`, `themis_ask(question, as_of)`.

## 5. Đánh giá

- Bộ câu hỏi mới khoảng 100 câu, nhãn cấp Khoản, chia dev/test. Các nhóm: tra cứu, nhiều điều, dẫn chiếu, theo thời điểm, ngoài phạm vi. LLM có thể soạn nháp nhưng người phải duyệt nhãn.
- **Không tái dùng nhãn "không trả lời được" cũ.** Ví dụ câu hỏi về hồ sơ cấp giấy phép môi trường bị coi là không có đáp án chỉ vì corpus cũ là đoạn trích; toàn văn luật có thể trả lời được.
- Mốc giữ từ `docs/product-requirements.md`: từ chối đúng ≥ 90%, độ trễ p95 ≤ 12 giây. Luôn báo thêm tỷ lệ từ chối nhầm.
- Báo cáo ghi số câu, CI95, commit, mã băm bộ câu hỏi và số ca lỗi.

## 6. Chia đợt

| Đợt | Kết quả | Cần từ chủ repo |
|---|---|---|
| **1. Số liệu và cổng an toàn** | Benchmark thật; sửa lỗi từ chối và trích dẫn; demo dùng vector; `report.md` đúng | Khóa Neo4j và LLM để đo lại |
| **2. Toàn văn và truy xuất** | Nạp gói `environment`, `as_of`, dense + sparse, đồ thị dẫn chiếu, bộ câu hỏi mới | Xuất gói dữ liệu; duyệt nhãn |
| **3. Trải nghiệm và MCP** | Trích dẫn mở nguyên văn, chọn ngày, MCP server, README kể câu chuyện trước/sau | Xem demo |

Mỗi đợt dùng được độc lập và có plan riêng. Plan đợt 2 viết sau khi đợt 1 xong.

## 7. Rủi ro

- BGE-M3 phải chạy lúc truy vấn, nên backend cần nhiều RAM hơn hiện tại; đo trước khi chọn gói Railway.
- Từ chối chặt hơn có thể tăng từ chối nhầm; benchmark đo cả hai.
- Kho nguồn có thể thiếu văn bản môi trường; khi đó bổ sung ở nguồn, không vá trong Themis.

## 8. Để người làm quyết định
Cấu trúc module, định dạng nhãn trích dẫn, giao diện chi tiết, tên index Neo4j.
