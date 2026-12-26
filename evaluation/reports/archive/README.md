# Báo cáo cũ, không dùng để so sánh

Các file ở đây được giữ để truy vết. Không trích số từ chúng, vì:

- Chúng đo trên bộ câu hỏi cũ. Bộ hiện tại (`evaluation/test_ids.json`) chỉ trùng 7/60 câu với báo cáo RAGAS và answer eval, 6/30 câu với báo cáo nhanh.
- Các cột baseline của độ chính xác trích dẫn và từ chối an toàn là hằng số viết trong script, không phải kết quả đo.
- Điểm faithfulness và relevance có thể gồm điểm mặc định khi giám khảo LLM lỗi, và câu từ chối được tính 100%.

Báo cáo hiện hành do `python -m evaluation.run_benchmark` tạo ra, nằm ở thư mục cha.
