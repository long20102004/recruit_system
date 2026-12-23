"""Công cụ đánh giá và train (chạy offline, không dùng khi phục vụ API).

    evaluate_retrieval.py     đo chất lượng bước 2 (tìm ứng viên) trên tập JD kiểm tra
    evaluate_ranking.py       đo chất lượng bước 3 (xếp hạng) và các phương án so sánh
    export_features.py        xuất feature của các cặp có nhãn ra file để train
    train_ranker.py           train hai model LightGBM (F, L) và bảng hiệu chỉnh isotonic
    metrics.py                công thức chỉ số (Recall@K, nDCG@10, AUC...)
    confidence_interval.py    khoảng tin cậy 95% bằng bootstrap
    fairness_invariance.py    thí nghiệm công bằng (đổi tên, giới tính... điểm không được đổi)
    preprocessing_quality.py  lấy mẫu kiểm tay chất lượng bước 1
    module1_coverage.py       dữ liệu của module bóc tách CV đủ trường cho feature nào
    speed_benchmark.py        đo thời gian match
    fp16_check.py             kiểm có nên dùng số thực 16 bit cho BERTScore không
    golden/                   bộ cặp câu chuẩn để kiểm BERTScore không bị lệch
    labels/                   đọc / ghi file nhãn, chọn cặp cần chấm
"""


