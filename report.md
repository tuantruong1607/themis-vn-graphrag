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

RAG dạng tìm kiếm vector đơn thuần thường lấy được các đoạn có từ ngữ tương tự nhưng thiếu bối cảnh cha-con hoặc quan hệ giữa các Điều luật. Themis bổ sung knowledge graph, reranking, bộ kiểm tra bằng chứng và cơ chế từ chối an toàn để xử lý các vấn đề này.

## 3. Hệ thống hoạt động như thế nào?

Luồng xử lý chính gồm các bước:

1. **Bảo vệ dữ liệu đầu vào:** nhận diện và che các thông tin như CCCD, số điện thoại, mã số thuế và email trước khi xử lý.
2. **Hiểu câu hỏi:** chuẩn hóa tiếng Việt, nhận diện ý định và trích xuất các thông tin bối cảnh của vụ việc.
3. **Tìm kiếm bằng chứng:** kết hợp tìm kiếm vector với dữ liệu đồ thị Neo4j. Đồ thị lưu quan hệ giữa văn bản, Chương, Điều, Khoản và các thực thể pháp lý.
4. **Chọn bằng chứng tốt hơn:** mở rộng nhóm ứng viên, chấm điểm theo mức liên quan và ưu tiên kết quả đa dạng từ nhiều Điều luật.
5. **Kiểm tra độ đủ của bằng chứng:** hệ thống đánh giá cả từng đoạn và toàn bộ nhóm đoạn, đặc biệt với câu hỏi cần nối nhiều bước.
6. **Tạo câu trả lời:** LLM chỉ được sử dụng trên phần ngữ cảnh đã chọn, với yêu cầu trả về cấu trúc rõ ràng.
7. **Xác thực trích dẫn:** kiểm tra evidence ID và nội dung nguồn. Nếu không đủ căn cứ, hệ thống trả lời theo hướng an toàn thay vì tự đoán.

## 4. Các thành phần chính

| Thành phần | Vai trò |
| --- | --- |
| **FastAPI** | Cung cấp API hỏi đáp, evidence, health và benchmark |
| **LangGraph** | Điều phối các bước hiểu câu hỏi, tìm kiếm, chấm điểm và tạo đáp án |
| **Neo4j** | Lưu knowledge graph và vector index cho corpus pháp luật |
| **OpenAI models** | Tạo embedding và sinh câu trả lời có cấu trúc |
| **GraphReranker** | Xếp hạng lại kết quả, tăng liên kết chéo và độ đa dạng Điều luật |
| **Memory manager** | Duy trì ngữ cảnh hội thoại và hồ sơ vụ việc |
| **PII scrubber** | Bảo vệ thông tin cá nhân ở lớp đầu vào |
| **Next.js demo** | Giao diện hỏi đáp, xem evidence, workbench và trạng thái hệ thống |
| **Docker Compose** | Chạy frontend và backend nhất quán trên local hoặc server |

## 5. Kết quả benchmark

Kết quả dưới đây là phép đo nội bộ trên **60 Golden Cases**, gồm 20 câu hỏi factoid, 20 câu hỏi multi-hop và 20 câu hỏi không thể trả lời từ corpus. Các con số dùng để so sánh các phiên bản của chính hệ thống, không phải chứng nhận cho mọi câu hỏi pháp luật.

### 5.1. So sánh theo phiên bản

| Chỉ số | Baseline vector-only | GraphRAG trước tối ưu | Themis hiện tại |
| --- | ---: | ---: | ---: |
| Faithfulness | 62.0% | 85.0% | **97.5%** |
| Answer relevance | 68.0% | 85.0% | **94.0%** |
| Context precision | 58.0% | 84.75% | **88.5%** |
| Context recall | 60.0% | 87.5% | **92.0%** |
| Safe abstention trên câu hỏi bẫy | 35.0% | 65.0% | **85–90%** |
| Trích dẫn giả | Thường xuyên | 0.0% | **0.0%** |
| Độ đa dạng Top-5 theo Điều luật | 0% | 30% | **100%** |
| Thời gian chấm bằng chứng | Không đo | ~5.2 giây | **~1.05 giây** |
| Rò rỉ PII trong bộ kiểm thử | 100% | 100% | **0.0%** |

### 5.2. Ý nghĩa của kết quả

- **Faithfulness 97.5%:** câu trả lời bám sát phần ngữ cảnh được truy xuất trong bộ kiểm thử.
- **Answer relevance 94.0%:** nội dung trả lời tập trung đúng câu hỏi hơn so với baseline.
- **Safe abstention 85–90%:** hệ thống thường nhận diện được câu hỏi yêu cầu con số nhưng corpus không có căn cứ tương ứng.
- **Trích dẫn giả 0.0%:** các evidence ID trong bộ kiểm thử đều được xác thực thay vì để mô hình tự tạo nguồn.
- **Đa dạng Top-5 100%:** kết quả không bị chiếm bởi nhiều Khoản thuộc cùng một Điều luật.
- **~1.05 giây:** thời gian chấm bằng chứng giảm đáng kể sau khi chuyển sang đánh giá theo nhóm ngữ cảnh.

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

Themis minh họa cách kết hợp RAG, knowledge graph và guardrails để xây dựng một hệ thống hỏi đáp pháp luật có thể giải thích và kiểm tra nguồn. Giá trị chính của dự án không chỉ nằm ở việc tạo câu trả lời, mà ở khả năng chỉ ra căn cứ, kiểm soát rủi ro bịa thông tin và chủ động từ chối khi bằng chứng chưa đủ.

Xem hướng dẫn cài đặt và mã nguồn tại [README.md](README.md) và repository GitHub:

https://github.com/tuantruong1607/themis-vn-graphrag