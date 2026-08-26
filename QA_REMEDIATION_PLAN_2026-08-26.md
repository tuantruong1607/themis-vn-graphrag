# Kế hoạch cải thiện sau QA — 2026-08-26

Nguồn: `QA_REPORT_2026-08-26.md`

## Mục tiêu

1. Không hiển thị dữ liệu giả như dữ liệu thật.
2. Không gán số điều/chương khi nguồn không đủ metadata.
3. Không để Luật Doanh nghiệp lọt vào corpus Luật Bảo vệ môi trường.
4. Mọi session, evidence và benchmark trên UI phải đến từ API thật.
5. Ưu tiên cấu hình retrieval có benchmark tốt hơn cho đến khi GraphRAG vượt baseline.

## Kế hoạch và trạng thái

| Ưu tiên | Hạng mục | Findings | Trạng thái | Tiêu chí chấp nhận |
|---|---|---|---|---|
| P0 | Evidence provenance | A-01 | Hoàn tất | Click citation gọi `GET /api/evidence/{id}`; có loading/error; nội dung chuẩn lấy từ registry đã lọc, quan hệ graph lấy từ Neo4j |
| P0 | Corpus purity | A-03, A-04 | Hoàn tất lớp an toàn runtime | Manifest chỉ chọn row `0..205`; runtime chặn row `>=206`; không còn article giả `index + 1` |
| P0 | Session integrity | A-06, A-07 | Hoàn tất | Session lạ trả 404; detail có title/category/timestamps/message_count |
| P1 | Benchmark truthfulness | A-02, A-05 | Hoàn tất | Home/Admin/Modal đọc `/api/benchmark`; nút Admin chỉ ghi “Tải lại báo cáo” |
| P1 | API configuration | A-09 | Hoàn tất | Client dùng `/api`; Docker bake `INTERNAL_API_URL`; không còn URL backend trong component |
| P1 | Case fact extraction | AI-02 | Hoàn tất | “giấy phép” không tạo ngành “sản xuất giấy”; chỉ nhận cụm ngành rõ nghĩa |
| P1 | Determinism | AI-01 | Hoàn tất và đã QA sau deploy | LLM `temperature=0`, `seed=0`; semantic cache lưu được cả truy vấn không session; lần lặp trả cùng answer/citation |
| P1 | Retrieval policy | AI-03 | Hoàn tất | Vector là mặc định; Graph + Vector được gắn nhãn thử nghiệm |
| P2 | Entity Resolution | A-08 | Hoàn tất theo phạm vi hiện tại | UI ghi rõ Demo và disable merge cho đến khi có read/write API thật |
| P2 | UX nhỏ | A-10, A-11 | Hoàn tất | Có `icon.svg`; nút gửi/tra cứu không đè textarea trên mobile |
| P2 | Abstention guidance | AI-04 | Hoàn tất | Nêu rõ thông tin cần bổ sung theo loại câu hỏi/vụ việc |

## Quyết định dữ liệu

- Dataset upstream gồm 420 record của nhiều luật; sản phẩm hiện chỉ phục vụ Luật Bảo vệ môi trường 2020.
- Manifest chọn 206 record đầu, tạo 231 evidence chunk duy nhất.
- Chỉ 15 chunk có heading điều luật đủ rõ để nhận diện trực tiếp. 216 chunk còn lại được gắn `metadata_status=unclassified`, không suy diễn số điều.
- Full coverage 171 điều chỉ có thể đạt khi ingest toàn văn chính thức có cấu trúc/OCR. Không được “lấp” coverage bằng metadata phỏng đoán.

## Kết quả nghiệm thu sau sửa

- Backend: `40 passed`; `compileall` pass.
- Frontend: production build pass cho Home, Workbench, Admin và `icon.svg`.
- Docker: backend `healthy`, frontend hoạt động tại `http://localhost:3005`.
- Runtime corpus: 231 chunk hợp lệ; 865 entity; 1.346 mention; 1.005 quan hệ graph trong phạm vi corpus.
- Benchmark 60 câu: Vector Hit@1 `82,5%`, Hit@5 `95%`, MRR `87,92%`; Vector+Cypher Hit@1 `10%`, Hit@5 `85%`, MRR `40,17%`.
- Workbench/API: session lifecycle pass; ID trùng trả 409; session lạ trả 404; query có citation và mở được evidence; nhánh abstain vẫn lưu đủ hai message.
- Determinism: truy vấn đầu lưu một verified pair; truy vấn lặp trả cache hit, answer và citation giống hệt.

## Việc cần phê duyệt riêng

Prune vật lý Neo4j là thao tác phá hủy dữ liệu remote. Dry-run xác định 242/473 chunk nằm ngoài manifest và 0 chunk hợp lệ bị thiếu. Script `python -m ingestion.sync_corpus --apply` chỉ được chạy sau khi có phê duyệt rõ ràng; trước đó backend áp dụng runtime filter không phá hủy.

## Cổng phát hành

- Toàn bộ pytest pass.
- `npm run build` pass.
- Docker backend/frontend rebuild thành công và health trả `healthy`.
- Smoke QA: Home query, citation drawer, Workbench create/select/query/delete, Admin health/benchmark, session lạ 404.
- Chạy lại benchmark retrieval sau khi runtime filter được deploy; UI chỉ hiển thị artifact benchmark mới.
