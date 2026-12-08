# Data Model: 015-synth-cv-gaps

## SynthProfile (`data/synth_v7c/profiles.jsonl`)

| Trường | Ý nghĩa |
|---|---|
| `id` | `s7c-NNN` |
| `lang` | `vi` hoặc `en`, theo CV nguồn |
| `groups` | tập con của `multi_exp_interleaved`, `languages`, `wrapped` |
| `layout` | bố cục dự định |
| `profile` | nhãn đúng schema v7 (`personal_info` hư cấu; các mục khác chép nguyên văn từ nguồn) |
| `provenance` | `{section: [doc_id, ...]}`, chỉ gồm doc thuộc tập train |
| `seed` | seed tạo |

Bất biến:

- mọi doc trong `provenance` ∈ tập doc train;
- `personal_info` ∩ giá trị thật = ∅;
- mỗi doc xuất hiện trong ≤4 hồ sơ.

## Rendered (`data/synth_v7c/rendered.jsonl` + `pdf/`, `html/`, `text/`)

| Trường | Ý nghĩa |
|---|---|
| `id`, `layout` | như trên |
| `input` | văn bản do `PdfTextExtractor` trích |
| `label` | nhãn sau `ground_label` |
| `dropped` | số giá trị bị loại, theo đường dẫn trường |
| `status` | `ok` / `rejected:<lý do>` |

## TrainRow v7c (`data/retrain_v7c/full/train.jsonl`)

- Định dạng giống `retrain_v7/full/train.jsonl`: `id`, `source`, `doc`, `group`, `quality`, `input`, `output`, `prompt`, `completion`.
- `source` ∈ {`real`, `real_aug:<kind>`, `synth`}.
- `group` của synth là một giá trị riêng, không trùng group thật.

## Summary (`data/retrain_v7c/full/summary.json` và `data/synth_v7c/summary.json`)

- Số dòng theo nguồn và tỷ lệ synth.
- Phân bố theo nhóm và theo bố cục.
- Số giá trị bị loại.
- sha256 của đầu vào, dev, test và `retrain_v7/`.
- seed.
