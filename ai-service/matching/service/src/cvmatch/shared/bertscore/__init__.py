"""Phần BERTScore dùng chung cho cả ba bước: lúc nạp CV / JD (tính sẵn vector token), lúc chấm điểm, lúc giải thích.

BERTScore là gì (ví dụ ngắn):
    JD:  "Xây dựng REST API"          CV: "Developed RESTful services with Spring"
    1. bge-m3 biến MỖI token của hai câu thành một vector.
    2. Với mỗi token JD, tìm token CV giống nó nhất (cosine lớn nhất): "REST" ~ "RESTful" 0,9; "API" ~ "services" 0,7...
    3. Recall = trung bình các giá trị đó: câu CV "phủ" được bao nhiêu ý của câu JD.
Khác so khớp từ khoá: từ khác nhau nhưng nghĩa gần ("API" và "services") vẫn được điểm cao.

Các file:
- prepare_text.py   chuẩn bị câu trước khi đưa vào model (đổi tên gọi khác về tên chuẩn, che con số)
- stored_tokens.py  tính và lưu sẵn vector token vào database để lúc chấm không phải chạy model lại
- align_words.py    tìm từ nào trong JD đã có / chưa có trong CV (để tô màu khi giải thích)
"""
