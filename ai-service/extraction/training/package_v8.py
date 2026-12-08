"""Copy the v7 notebook, select checkpoints on dev F1, package Colab inputs."""
import ast
import json
from pathlib import Path
import zipfile

from training.build_dataset_v7 import ROOT


def notebook():
    nb = json.loads((ROOT / "training/retrain_v7_colab.ipynb").read_text())
    for cell in nb["cells"]:
        source = "".join(cell["source"]).replace("extraction_v7.zip", "extraction_v8.zip")
        source = source.replace("retrain_v7", "retrain_v8").replace('f"v7_', 'f"v8_')
        source = source.replace("model-v7-q4_k_m", "model-v8-q4_k_m")
        if cell["cell_type"] == "code":
            cell["outputs"] = []
            cell["execution_count"] = None
        cell["source"] = source.splitlines(keepends=True)
    nb["cells"][0]["source"] = [
        "# Train v8 — Qwen3-1.7B + LoRA trên Colab\n",
        "Đọc README đi kèm upload_v8. Chỉ dùng full/train.jsonl và full/dev.jsonl.\n",
        "Không dùng test50 (chưa rà/khóa), kể cả để chọn checkpoint.\n",
        "Cấu hình train giữ như v7; SELECT_BY=f1 chấm toàn bộ dev ở mỗi checkpoint.\n",
        "Checkpoint/adapter/log lưu Drive. Cùng RUN_NAME chỉ dùng đúng một phiên bản dữ liệu.\n",
    ]
    config = "".join(nb["cells"][1]["source"]) + '\nSELECT_BY = "f1"\nassert SELECT_BY == "f1" and SPLIT == "full" and VARIANT == "train"\n'
    nb["cells"][1]["source"] = config.splitlines(keepends=True)
    source = "".join(nb["cells"][3]["source"])
    start = source.index("fixed_path =")
    end = source.index('with open(Path(DATA_DIR)', start)
    source = source[:start] + (
        '# v8: dev is the only evaluation/selection set on Colab.\n'
        'fixed = dev\n'
        'test = dev\n'
        'assert len(dev) == 15\n'
    ) + source[end:]
    nb["cells"][3]["source"] = source.splitlines(keepends=True)
    prediction = "".join(nb["cells"][9]["source"])
    start = prediction.index('groups = ')
    end = prediction.index('if SMOKE:', start)
    prediction = prediction[:start] + 'groups = [("dev", dev)]\n' + prediction[end:]
    # Smoke uses all 15 dev cases for F1 selection; only train steps are shortened.
    prediction = prediction.replace(
        'if SMOKE:\n    groups = [(name, rows[:2]) for name, rows in groups]\n', '')
    nb["cells"][9]["source"] = prediction.splitlines(keepends=True)
    selection = '''# Chọn checkpoint bằng macro F1 biến thể A trên 15 dev, không đọc test50.
import gc
from eval.report import build_report
from eval.compare_models import F1_FIELDS
checkpoints = sorted(Path(f"{OUT_DIR}/ckpt").glob("checkpoint-*"),
                     key=lambda p: int(p.name.split("-")[-1]))
assert checkpoints, "Chưa có checkpoint; chạy train/resume trước"
if "trainer" in globals():
    del trainer
if "model" in globals():
    del model
gc.collect()
torch.cuda.empty_cache()
selection_root = OUT_DIR
candidates = []
for checkpoint in checkpoints:
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(checkpoint), max_seq_length=MAX_LEN, dtype=None, load_in_4bit=True)
    OUT_DIR = str(Path(selection_root) / "selection_dev" / checkpoint.name)
'''
    selection += "\n".join("    " + line for line in prediction.splitlines()[1:]) + "\n"
    selection += '''    run_dir = Path(OUT_DIR) / "eval_dev"
    gold_path = run_dir / "dev.jsonl"
    gold_path.write_text("".join(json.dumps(r, ensure_ascii=False)+"\\n" for r in dev), encoding="utf-8")
    report = build_report(run_dir, [gold_path], variants=("A",))
    result = report["splits"]["dev"]["A"]
    assert result["n"] == len(dev) and result["missing"] == 0
    fields = result["metrics"]["fields"]
    names = [f for f in F1_FIELDS if f != "skills_canonical"]
    f1 = sum(fields.get(f, {}).get("f1") or 0.0 for f in names) / len(names)
    candidates.append({"checkpoint": str(checkpoint), "step": int(checkpoint.name.split("-")[-1]),
                       "dev_macro_f1_A": f1})
    del model
    gc.collect()
    torch.cuda.empty_cache()
OUT_DIR = selection_root
best = max(candidates, key=lambda c: (c["dev_macro_f1_A"], -c["step"]))
Path(f"{OUT_DIR}/checkpoint_selection.json").write_text(
    json.dumps({"select_by": SELECT_BY, "split": "dev", "n": len(dev),
                "tie_break": "earlier step", "candidates": candidates, "selected": best},
               ensure_ascii=False, indent=2), encoding="utf-8")
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=best["checkpoint"], max_seq_length=MAX_LEN, dtype=None, load_in_4bit=True)
model.save_pretrained(f"{OUT_DIR}/lora_adapter")
tokenizer.save_pretrained(f"{OUT_DIR}/lora_adapter")
print("Selected on dev:", best)
'''
    nb["cells"].insert(9, dict(cell_type="code", metadata={}, execution_count=None,
                               outputs=[], source=selection.splitlines(keepends=True)))
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))
    path = ROOT / "training/retrain_v8_colab.ipynb"
    path.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


def run():
    notebook_path = notebook()
    data = ROOT / "data"
    out = data / "upload_v8"
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out / "retrain_v8.zip", "w", zipfile.ZIP_DEFLATED) as z:
        # Deliberately do NOT upload test50/labels for training or checkpoint selection.
        for rel in ("summary.json", "full/train.jsonl", "full/dev.jsonl", "full/summary.json"):
            path = data / "retrain_v8" / rel
            z.write(path, "retrain_v8/" + rel)
    with zipfile.ZipFile(out / "extraction_v8.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for directory in ("app", "eval", "training"):
            for path in sorted((ROOT / directory).rglob("*.py")):
                z.write(path, str(path.relative_to(ROOT)))
        z.write(notebook_path, str(notebook_path.relative_to(ROOT)))
        for name in ("pyproject.toml", "requirements.txt"):
            if (ROOT / name).exists():
                z.write(ROOT / name, name)
    (out / "README.md").write_text(README, encoding="utf-8")
    return {p.name: p.stat().st_size for p in out.glob("*.zip")}


README = """# Upload và train v8 trên Google Colab

1. Giữ bộ dữ liệu này riêng tư. Không đưa CV/ZIP vào Git hoặc chia sẻ công khai.
2. Trong Google Drive, tạo `MyDrive/cv-analysis-service/`.
3. Upload `retrain_v8.zip` vào Drive rồi giải nén **một lần** sao cho có:
   `MyDrive/cv-analysis-service/retrain_v8/full/train.jsonl`,
   `full/dev.jsonl`, `full/summary.json` và `retrain_v8/summary.json`.
   Drive không tự giải nén: có thể giải nén trên máy rồi upload thư mục,
   hoặc dùng một cell Colab sau khi mount Drive:
   ```python
   import zipfile
   with zipfile.ZipFile('/content/drive/MyDrive/cv-analysis-service/retrain_v8.zip') as z:
       z.extractall('/content/drive/MyDrive/cv-analysis-service')
   ```
4. Tạo thư mục `code/` dưới `cv-analysis-service/`, upload `extraction_v8.zip`
   vào đó. **Không giải nén ZIP code**: notebook tự giải nén vào `/content/`.
5. Mở `training/retrain_v8_colab.ipynb` bằng Colab (File → Upload notebook).
   Runtime → Change runtime type → GPU T4. Kết nối Drive bằng tài khoản cá nhân.
6. Cell [1]: giữ `SPLIT="full"`, `VARIANT="train"`, `CODE_SOURCE="drive"`,
   `SELECT_BY="f1"`. `train.jsonl` đã gộp real+aug+synth, không có train_aug/aug2.
   Dùng `SMOKE=True` để thử 10 bước; sau đó `False` để train thật.
   Hai lần có thư mục run riêng do hậu tố `_smoke`.
7. Chạy lần lượt mọi cell. Không đổi hyperparameter LoRA so với v7.
   Cell chọn checkpoint sinh dự đoán trên **toàn bộ 15 dev** cho từng checkpoint,
   lấy macro F1 biến thể A (8 trường F1 của harness, không tính skills_canonical).
   Hòa điểm chọn bước sớm hơn. Bước này có thể lâu hơn train.
8. Nếu Colab ngắt khi train: chạy từ đầu, trainer tiếp tục checkpoint cuối trên Drive.
   Nếu train xong: chạy [1]–[3], rồi cell nạp adapter và các cell sau đó.
   Bước chọn F1 tiếp tục dự đoán theo id trong thư mục từng checkpoint.
   Không đổi dữ liệu dưới cùng RUN_NAME; nếu đổi dữ liệu, đặt RUN_NAME mới.
9. Tải về `finetune_output_v8_full_train/gguf/model-v8-q4_k_m.gguf`,
   `SHA256SUMS`, `checkpoint_selection.json`, `train_log.json`, `env.json`.
   Giữ checkpoint trên Drive để tiếp tục khi cần.
10. Chưa chạy đánh giá test50: người dùng phải rà
    `data/retrain_v8/test50/review/README.md` và nhãn trước khi khóa.
    ZIP train cố ý **không chứa test50**. Base/v8 sẽ chấm CPU local ở Phase 5.

Chưa train/kiểm thử GPU trong lần chuẩn bị local này; đã kiểm JSON và cú pháp Python notebook.
"""


if __name__ == "__main__":
    print(json.dumps(run()))
