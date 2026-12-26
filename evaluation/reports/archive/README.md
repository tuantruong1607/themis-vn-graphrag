# Báo cáo cũ, không dùng để so sánh

Các file ở đây được giữ để truy vết. Không trích số từ chúng, vì:

- Chúng đo trên bộ câu hỏi cũ. Bộ hiện tại (`evaluation/test_ids.json`) chỉ trùng 7/60 câu với báo cáo RAGAS và answer eval, 6/30 câu với báo cáo nhanh.
- Các cột baseline của độ chính xác trích dẫn và từ chối an toàn là hằng số viết trong script, không phải kết quả đo.
- Trong báo cáo RAGAS, 28/60 câu có đúng cặp faithfulness 0.95 và relevance 0.90. Cặp này trùng với điểm mặc định của script khi thiếu điểm và điểm mẫu trong prompt giám khảo.

Báo cáo hiện hành do `python -m evaluation.run_benchmark` tạo ra, nằm ở thư mục cha.
