# Báo cáo hệ thống Themis VietLegal GraphRAG

## 1. Themis là gì?

Themis là trợ lý nghiên cứu pháp luật Việt Nam, tập trung vào các câu hỏi về Luật Bảo vệ môi trường 2020. Người dùng đặt câu hỏi bằng tiếng Việt và nhận được câu trả lời kèm căn cứ pháp lý, thông tin văn bản và mã định danh evidence để kiểm tra lại.

Đây là một **research prototype**, không thay thế tư vấn pháp lý chính thức. Mục tiêu của hệ thống là giúp người dùng tìm đúng nội dung liên quan nhanh hơn, đồng thời làm rõ khi dữ liệu hiện có chưa đủ để kết luận.

## 2. Vấn đề hệ thống giải quyết

Các câu hỏi pháp luật thường không nằm gọn trong một đoạn văn. Một câu hỏi có thể cần:

- nối thông tin từ Luật, Chương, Điều và Khoản;
- đối chiếu nhiều Điều luật hoặc nhiều nhóm thực thể;
- phân biệt số liệu được quy định trực tiếp với số liệu được giao cho văn bản hướng dẫn;
- cung cấp nguồn để người đọc tự kiểm tra.

RAG dạng tìm kiếm vector đơn thuần thường lấy được các đoạn có từ ngữ tương tự nhưng thiếu bối cảnh cha-con hoặc quan hệ giữa các Điều luật. Themis thử nghiệm knowledge graph và reranking cho vấn đề này, cùng bộ kiểm tra bằng chứng và cơ chế từ chối an toàn. Kết quả đo ở mục 5 cho thấy phần đồ thị hiện tại chưa cải thiện truy xuất.

## 3. Hệ thống hoạt động như thế nào?

Luồng xử lý chính gồm các bước:

1. **Bảo vệ dữ liệu đầu vào:** nhận diện và che các thông tin như CCCD, số điện thoại, mã số thuế và email trước khi xử lý.
2. **Hiểu câu hỏi:** chuẩn hóa tiếng Việt, nhận diện ý định và trích xuất các thông tin bối cảnh của vụ việc.
3. **Tìm kiếm bằng chứng:** mặc định dùng tìm kiếm vector trên Neo4j. Chế độ thử nghiệm mở rộng thêm bằng đồ thị, nơi lưu quan hệ giữa văn bản, Chương, Điều, Khoản và các thực thể pháp lý.
4. **Xếp hạng lại (chỉ ở chế độ đồ thị):** mở rộng nhóm ứng viên, chấm điểm theo mức liên quan và ưu tiên kết quả đa dạng từ nhiều Điều luật.
5. **Kiểm tra độ đủ của bằng chứng:** hệ thống đánh giá cả từng đoạn và toàn bộ nhóm đoạn, đặc biệt với câu hỏi cần nối nhiều bước.
6. **Tạo câu trả lời:** LLM chỉ được sử dụng trên phần ngữ cảnh đã chọn, với yêu cầu trả về cấu trúc rõ ràng.
7. **Xác thực trích dẫn:** kiểm tra evidence ID và nội dung nguồn. Hệ thống từ chối khi câu trả lời không có trích dẫn, trích dẫn sai, hoặc bước kiểm tra không xác nhận được.

## 4. Các thành phần chính

| Thành phần | Vai trò |
| --- | --- |
| **FastAPI** | Cung cấp API hỏi đáp, evidence, health và benchmark |
| **LangGraph** | Điều phối các bước hiểu câu hỏi, tìm kiếm, chấm điểm và tạo đáp án |
| **Neo4j** | Lưu knowledge graph và vector index cho corpus pháp luật |
| **OpenAI models** | Tạo embedding và sinh câu trả lời có cấu trúc |
| **GraphReranker** | Xếp hạng lại kết quả ở chế độ đồ thị (thử nghiệm) |
| **Memory manager** | Duy trì ngữ cảnh hội thoại và hồ sơ vụ việc |
| **PII scrubber** | Bảo vệ thông tin cá nhân ở lớp đầu vào |
| **Next.js demo** | Giao diện hỏi đáp, xem evidence, workbench và trạng thái hệ thống |
| **Docker Compose** | Chạy frontend và backend nhất quán trên local hoặc server |

## 5. Kết quả benchmark

### 5.1. Truy xuất

Đo trên 40 câu có đáp án trong bộ 60 câu hiện tại (`evaluation/test_ids.json`), top-5. Nguồn: `evaluation/reports/retrieval_baseline_raw.json`.

| Chỉ số | Vector | Vector + đồ thị | Chênh lệch (điểm %) |
| --- | ---: | ---: | ---: |
| Hit@1 | **82.5%** | 10.0% | -72.5 |
| Hit@5 | **95.0%** | 85.0% | -10.0 |
| MRR | **0.879** | 0.402 | |
| Đủ mọi căn cứ trong top-5 (20 câu multi-hop) | **80.0%** | 65.0% | -15.0 |

Mở rộng bằng đồ thị hiện **làm truy xuất kém đi**, nên vector là chế độ mặc định và chế độ đồ thị được ghi là thử nghiệm.

### 5.2. Trả lời, trích dẫn và từ chối

Chưa có số liệu cho phiên bản hiện tại. Kết quả sẽ do `python -m evaluation.run_benchmark` tạo ra, đo hai chế độ trên cùng câu hỏi, kèm khoảng tin cậy và số lượt lỗi.

### 5.3. Đính chính

Bản trước của báo cáo này công bố điểm faithfulness, relevance, context precision/recall, tỷ lệ từ chối an toàn và rò rỉ PII. Các số đó đã được gỡ:

- **Faithfulness 97.5% và relevance 94.0%** đo trên bộ câu hỏi cũ. 28/60 câu có đúng cặp điểm 0.95 và 0.90, trùng với điểm mặc định của script và điểm mẫu trong prompt giám khảo, nên không đáng tin.
- **Context precision 88.5% và recall 92.0%** trái với kết quả đã lưu trong báo cáo RAGAS cũ: 31.0% và 32.5%.
- **Từ chối an toàn 85–90%** trái với các kết quả đã lưu: 65.0% (answer eval) và 30.0% (RAGAS).
- **Rò rỉ PII 0%** và cột baseline vector-only không có file kết quả nào trong repo chứng minh.

Báo cáo cũ được giữ tại `evaluation/reports/archive/`.

## 6. Giao diện demo

Frontend cung cấp ba khu vực:

- **Trang demo:** nhập câu hỏi, chọn retrieval mode và xem câu trả lời có evidence.
- **Research Workbench:** theo dõi phiên hội thoại và ngữ cảnh nghiên cứu.
- **Admin & Graph Ops:** xem health, thống kê corpus, cache và benchmark.

Chạy bằng Docker:

```bash
docker compose up --build -d
```

Sau đó mở:

- Frontend: http://localhost:3005
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/health

## 7. Giới hạn hiện tại

- Corpus minh họa hiện tập trung vào Luật Bảo vệ môi trường 2020, chưa bao phủ toàn bộ pháp luật Việt Nam.
- Kết quả phụ thuộc vào chất lượng và độ cập nhật của corpus Neo4j.
- Benchmark nội bộ có quy mô giới hạn và cần mở rộng thêm dữ liệu đánh giá độc lập.
- Hệ thống chưa phải sản phẩm production hoàn chỉnh: cần bổ sung authentication, rate limiting, monitoring và quy trình cập nhật văn bản.
- Người dùng vẫn cần kiểm tra văn bản gốc và hiệu lực pháp lý trước khi đưa ra quyết định.

## 8. Kết luận

Themis là hệ thống hỏi đáp pháp luật ưu tiên khả năng kiểm chứng: chỉ ra căn cứ, từ chối khi bằng chứng chưa đủ và công bố cả kết quả không tốt. Bản đồ thị đầu tiên thua tìm kiếm vector; bước tiếp theo là làm lại trên toàn văn luật và chỉ bật đồ thị khi số đo chứng minh nó có ích. Xem [thiết kế làm lại](docs/superpowers/specs/2026-12-26-themis-rework-design.md).

Xem hướng dẫn cài đặt và mã nguồn tại [README.md](README.md) và repository GitHub:

https://github.com/tuantruong1607/themis-vn-graphrag