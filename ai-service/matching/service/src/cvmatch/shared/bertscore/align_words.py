"""Tìm từ nào của câu JD đã có / chưa có trong câu CV làm bằng chứng (để tô màu khi giải thích).

Với một cặp (câu trách nhiệm JD, câu CV khớp nhất):
- Gộp các token con thành TỪ theo vị trí ký tự (bge-m3 có thể cắt "Kubernetes" thành nhiều mảnh), bỏ hư từ.
- Độ giống của một từ = cosine lớn nhất giữa các token của từ đó với mọi token của câu CV.
- Độ giống >= `word_sim_min` -> từ "đã có" (matched), còn lại -> "chưa có" (missing).
Từ trả về theo đúng chữ trong câu gốc.
"""

from __future__ import annotations

import re

import numpy as np

from cvmatch.shared.ai_models.encoder_interface import TokenEmb
from cvmatch.shared.bertscore.prepare_text import PreparedText

# Một từ: bắt đầu và kết thúc bằng chữ / số, bên trong được có + # . / - (giữ nguyên "C++", "C#", "Node.js", "CI/CD")
_WORD = re.compile(r"[\w][\w+#./-]*[\w+#]|[\w]", re.UNICODE)
# Hư từ: không mang nghĩa nghề nghiệp nên không tô màu, không tính là "thiếu"
STOPWORDS = {
    "và", "cho", "các", "của", "với", "những", "một", "là", "trong", "bằng", "để", "được", "có", "theo",
    "từ", "đến", "về", "tại", "hoặc", "hay", "khi", "này", "đó", "the", "and", "for", "with", "of", "to",
    "in", "on", "a", "an", "or", "by", "as", "at", "from", "n",
}


def word_spans(text: str, segmenter=None) -> list[tuple[int, int]]:
    """Vị trí (đầu, cuối) của từng TỪ trong câu.

    Có `segmenter` (công cụ tách từ tiếng Việt pyvi) -> gộp các âm tiết thành từ ("thiết kế" là một từ);
    không có -> mỗi âm tiết / chuỗi liền nhau là một từ.
    """
    if segmenter is None:
        return [(match.start(), match.end()) for match in _WORD.finditer(text)]
    spans, search_from = [], 0
    for token in segmenter.segment(text):           # pyvi trả "thiết_kế": các âm tiết nối bằng "_"
        syllables = [part for part in token.split("_") if part]
        if not syllables or not _WORD.search(token):
            continue
        start = text.find(syllables[0], search_from)
        if start < 0:
            continue
        end, found_all = start + len(syllables[0]), True
        for syllable in syllables[1:]:
            next_start = text.find(syllable, end)
            if next_start < 0 or text[end:next_start].strip():   # âm tiết sau không liền kề -> không gộp
                found_all = False
                break
            end = next_start + len(syllable)
        if not found_all:
            end = start + len(syllables[0])
        spans.append((start, end))
        search_from = end
    return spans


def _appears_literally(word: str, cv_text_lower: str) -> bool:
    return re.search(r"(?<![\w+#])" + re.escape(word.lower()) + r"(?![\w+#])", cv_text_lower) is not None


def align_words(jd_prep: PreparedText, jd_emb: TokenEmb, cv_emb: TokenEmb, word_sim_min: float = 0.75,
                segmenter=None, cv_text: str | None = None) -> tuple[list[str], list[str], list[tuple[str, float]]]:
    """Trả về (từ đã có, từ chưa có, [(từ, độ giống)]) theo thứ tự trong câu JD.

    `cv_text` (câu CV đã chuẩn bị): nếu có, từ xuất hiện nguyên văn trong câu CV cũng tính là "đã có".
    """
    cv_lower = cv_text.lower() if cv_text else None
    if not len(jd_emb.tokens):
        return [], [], []
    if len(cv_emb.tokens):
        # ma trận cosine (token JD x token CV), lấy giá trị lớn nhất theo hàng: mỗi token JD giống token CV nào nhất
        best_similarity = (jd_emb.emb @ cv_emb.emb.T).max(axis=1)
    else:
        best_similarity = np.zeros(len(jd_emb.tokens), dtype=np.float32)
    matched, missing, detail = [], [], []
    for word_start, word_end in word_spans(jd_prep.text, segmenter):
        # các token nằm trong từ này
        token_indexes = [k for k, (a, b) in enumerate(jd_emb.offsets) if a < word_end and b > word_start and b > a]
        if not token_indexes:
            continue
        raw_start, raw_end = jd_prep.to_raw_span(word_start, word_end)
        word = jd_prep.raw[raw_start:raw_end]
        if word.lower() in STOPWORDS or jd_prep.text[word_start:word_end].lower() in STOPWORDS:
            continue
        similarity = float(best_similarity[token_indexes].max())
        detail.append((word, round(similarity, 4)))
        is_match = similarity >= word_sim_min or (
            cv_lower is not None and _appears_literally(jd_prep.text[word_start:word_end], cv_lower))
        (matched if is_match else missing).append(word)
    return matched, missing, detail
