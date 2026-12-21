"""Model bge-m3 thật (BAAI/bge-m3), nạp MỘT lần cho mỗi tiến trình.

Dùng thẳng thư viện `transformers` để lấy cả hai loại đầu ra từ cùng một model:

- `encode`: vector cả đoạn = vector của token đầu câu (CLS) ở tầng cuối, chuẩn hoá độ dài 1 (đúng cách bge-m3
  tạo vector dense); trọng số từng từ = relu(sparse_linear(vector token)), lấy giá trị lớn nhất nếu một từ lặp lại.
  File `sparse_linear.pt` tải từ cùng repo, cùng phiên bản.
- `token_embeddings`: vector từng token ở tầng `layer` (24 = tầng cuối), bỏ token đặc biệt, chuẩn hoá từng
  token, kèm vị trí ký tự. Đây là đầu vào của BERTScore.

Ghim `revision` (commit `5617a9f61b`) để chạy lại ở máy khác vẫn ra cùng kết quả.
Văn bản dài hơn `max_len` token khi `encode`: chia theo đoạn (xuống dòng), lấy trung bình vector các phần rồi
chuẩn hoá lại.
"""

from __future__ import annotations

import logging
import threading
from functools import lru_cache

import numpy as np

from cvmatch.shared.ai_models.encoder_interface import EncodeResult, TokenEmb, l2_normalize

log = logging.getLogger(__name__)
# Chỉ một luồng được dùng GPU tại một thời điểm (model không an toàn khi gọi song song).
_GPU_LOCK = threading.Lock()


class BgeM3:
    dim = 1024

    def __init__(self, model_id: str = "BAAI/bge-m3", revision: str = "5617a9f61b",
                 device: str = "cuda", dtype: str = "fp32", batch_size: int = 16, max_len: int = 8192,
                 key: str | None = None):
        import torch
        from huggingface_hub import hf_hub_download
        from transformers import AutoModel, AutoTokenizer

        if device == "cuda" and not torch.cuda.is_available():
            log.warning("Không có CUDA, bge-m3 chạy trên CPU (chậm)")
            device = "cpu"
        self.torch = torch
        self.device = device
        self.model_id, self.revision = model_id, revision
        self.batch_size, self.max_len = batch_size, max_len
        self._key = key or f"{model_id.split('/')[-1]}@{revision}"
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
        torch_dtype = torch.float16 if (dtype == "fp16" and device == "cuda") else torch.float32
        self.model = AutoModel.from_pretrained(model_id, revision=revision, dtype=torch_dtype).to(device).eval()
        # Lớp nhỏ biến vector token thành trọng số từ (phần "sparse" của bge-m3)
        self.sparse_linear = torch.nn.Linear(self.model.config.hidden_size, 1)
        state = torch.load(hf_hub_download(model_id, "sparse_linear.pt", revision=revision), map_location="cpu")
        self.sparse_linear.load_state_dict(state)
        self.sparse_linear = self.sparse_linear.to(device=device, dtype=torch_dtype).eval().requires_grad_(False)
        self._special_ids = set(self.tokenizer.all_special_ids)

    def key(self) -> str:
        return self._key

    # ----------------------------------------------------------------- tiện ích

    def _batches(self, texts: list[str], batch_size: int):
        """Chia văn bản thành từng lô, sắp theo độ dài để các câu trong lô dài gần bằng nhau (đỡ tốn phần đệm).

        Trả về (vị trí gốc của từng văn bản, lô văn bản) để ghép kết quả về đúng thứ tự ban đầu.
        """
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        for start in range(0, len(order), batch_size):
            positions = order[start:start + batch_size]
            yield positions, [texts[i] for i in positions]

    def _forward(self, batch: list[str], max_len: int, *, hidden_states: bool, offsets: bool = False):
        """Cho một lô câu chạy qua model."""
        inputs = self.tokenizer(batch, padding=True, truncation=True, max_length=max_len,
                                return_tensors="pt", return_offsets_mapping=offsets)
        char_offsets = inputs.pop("offset_mapping", None)
        inputs = {name: tensor.to(self.device) for name, tensor in inputs.items()}
        with self.torch.inference_mode():
            outputs = self.model(**inputs, output_hidden_states=hidden_states, return_dict=True)
        return inputs, outputs, char_offsets

    def _run_with_oom_retry(self, run, texts, batch_size):
        """Chạy `run(texts, batch_size)`; nếu GPU hết bộ nhớ thì giảm nửa kích thước lô và thử lại."""
        current_batch_size = batch_size
        while True:
            try:
                return run(texts, current_batch_size)
            except self.torch.cuda.OutOfMemoryError:
                if current_batch_size == 1:
                    raise
                current_batch_size = max(1, current_batch_size // 2)
                log.warning("GPU hết bộ nhớ, giảm lô xuống %d", current_batch_size)
                self.torch.cuda.empty_cache()

    # ----------------------------------------------------------------- vector cả đoạn + trọng số từ

    def _chunks(self, text: str) -> list[str]:
        """Chia văn bản dài theo đoạn (xuống dòng) sao cho mỗi phần <= max_len token."""
        if len(self.tokenizer(text, add_special_tokens=True)["input_ids"]) <= self.max_len:
            return [text]
        chunks, current = [], ""
        for paragraph in text.split("\n"):
            candidate = f"{current}\n{paragraph}" if current else paragraph
            if current and len(self.tokenizer(candidate)["input_ids"]) > self.max_len:
                chunks.append(current)
                current = paragraph
            else:
                current = candidate
        if current:
            chunks.append(current)
        return chunks

    def _encode_raw(self, texts: list[str], batch_size: int, max_len: int | None = None) -> EncodeResult:
        dense = np.zeros((len(texts), self.dim), dtype=np.float32)
        sparse: list[dict[str, float]] = [{} for _ in texts]
        for positions, batch in self._batches(texts, batch_size):
            inputs, outputs, _ = self._forward(batch, max_len or self.max_len, hidden_states=False)
            last_layer = outputs.last_hidden_state
            with self.torch.inference_mode():
                cls_vectors = self.torch.nn.functional.normalize(last_layer[:, 0].float(), dim=-1).cpu().numpy()
                token_weights = self.torch.relu(self.sparse_linear(last_layer)).squeeze(-1).float().cpu().numpy()
            token_ids = inputs["input_ids"].cpu().numpy()
            mask = inputs["attention_mask"].cpu().numpy()
            for row, position in enumerate(positions):
                dense[position] = cls_vectors[row]
                weights: dict[str, float] = {}
                for token_id, weight, is_real in zip(token_ids[row], token_weights[row], mask[row]):
                    if not is_real or token_id in self._special_ids or weight <= 0:
                        continue
                    token = self.tokenizer.convert_ids_to_tokens(int(token_id)).replace("▁", "")
                    if token and weight > weights.get(token, 0.0):
                        weights[token] = round(float(weight), 4)
                sparse[position] = weights
        return EncodeResult(dense=dense, sparse=sparse)

    def encode(self, texts: list[str], batch_size: int | None = None, *,
               max_tokens: int | None = None) -> EncodeResult:
        """Vector cả đoạn cho từng văn bản.

        `max_tokens`: có giá trị -> cắt văn bản ở số token này (giữ phần đầu) thay vì chia đoạn rồi lấy trung bình.
        Vector CV dùng cách này, cắt ở 2.048 token; kinh nghiệm gần nhất nằm đầu CV nên luôn được giữ.
        """
        batch_size = batch_size or self.batch_size
        if max_tokens is not None:
            with _GPU_LOCK:
                return self._run_with_oom_retry(lambda t, b: self._encode_raw(t, b, max_tokens),
                                                [t or "" for t in texts], batch_size)
        # Chia văn bản dài thành nhiều phần, nhớ phần nào thuộc văn bản nào
        pieces, owner = [], []
        for index, text in enumerate(texts):
            for chunk in self._chunks(text or ""):
                pieces.append(chunk)
                owner.append(index)
        with _GPU_LOCK:
            raw = self._run_with_oom_retry(self._encode_raw, pieces, batch_size)
        if len(pieces) == len(texts):
            return raw
        # Gộp các phần: cộng vector rồi chuẩn hoá lại (tương đương lấy trung bình); trọng số từ lấy lớn nhất
        dense = np.zeros((len(texts), self.dim), dtype=np.float32)
        sparse: list[dict[str, float]] = [{} for _ in texts]
        for piece_index, text_index in enumerate(owner):
            dense[text_index] += raw.dense[piece_index]
            for word, weight in raw.sparse[piece_index].items():
                sparse[text_index][word] = max(weight, sparse[text_index].get(word, 0.0))
        return EncodeResult(dense=l2_normalize(dense), sparse=sparse)

    # ----------------------------------------------------------------- vector từng token (cho BERTScore)

    def _tokens_raw(self, texts: list[str], batch_size: int, layer: int, max_len: int) -> list[TokenEmb]:
        results: list[TokenEmb | None] = [None] * len(texts)
        for positions, batch in self._batches(texts, batch_size):
            inputs, outputs, char_offsets = self._forward(batch, max_len, hidden_states=True, offsets=True)
            layer_vectors = outputs.hidden_states[layer]  # hidden_states[0] = lớp embedding, [24] = tầng cuối
            layer_vectors = self.torch.nn.functional.normalize(layer_vectors.float(), dim=-1).cpu().numpy()
            token_ids = inputs["input_ids"].cpu().numpy()
            mask = inputs["attention_mask"].cpu().numpy()
            char_offsets = char_offsets.numpy()
            for row, position in enumerate(positions):
                # giữ token thật, bỏ phần đệm và token đặc biệt <s>, </s>
                keep = [col for col in range(token_ids.shape[1])
                        if mask[row, col] and token_ids[row, col] not in self._special_ids]
                results[position] = TokenEmb(
                    tokens=self.tokenizer.convert_ids_to_tokens([int(token_ids[row, col]) for col in keep]),
                    offsets=[(int(char_offsets[row, col, 0]), int(char_offsets[row, col, 1])) for col in keep],
                    emb=layer_vectors[row, keep],
                )
        return results  # type: ignore[return-value]

    def token_embeddings(self, texts: list[str], layer: int = 24, max_len: int = 2048,
                         batch_size: int | None = None) -> list[TokenEmb]:
        batch_size = batch_size or self.batch_size
        with _GPU_LOCK:
            return self._run_with_oom_retry(
                lambda t, b: self._tokens_raw(t, b, layer, max_len), texts, batch_size)


@lru_cache(maxsize=4)
def load_bge_m3(model_id: str, revision: str, device: str, dtype: str, batch_size: int, max_len: int,
                key: str) -> BgeM3:
    """Nạp model một lần; gọi lại với cùng tham số thì dùng lại model đã nạp."""
    return BgeM3(model_id, revision, device, dtype, batch_size, max_len, key)
