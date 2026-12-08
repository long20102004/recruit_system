"""Build the BASE model GGUF (no fine-tuning) that pairs with the fine-tuned GGUF.

    python -m eval.build_base_gguf --safetensors <unsloth/Qwen3-1.7B>/model.safetensors \
        --template merged_model/model-v4-q4_k_m.gguf --out merged_model/model-base-q4_k_m.gguf

Metadata and tokenizer come from the fine-tuned GGUF, weights from the base checkpoint, and the
quantization is the same (Q4_K_M, no imatrix), so the two files differ only by the LoRA update.
Check: every tensor that LoRA does not touch must be byte-identical in both files; any mismatch
means another base or another quantizer, and the script refuses the output.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import struct
from pathlib import Path

import gguf
import numpy as np

LORA_PARTS = ("attn_q.", "attn_k.", "attn_v.", "attn_output.", "ffn_gate.", "ffn_up.", "ffn_down.")
HF_NAMES = {
    "attn_q": "self_attn.q_proj", "attn_k": "self_attn.k_proj", "attn_v": "self_attn.v_proj",
    "attn_output": "self_attn.o_proj", "attn_q_norm": "self_attn.q_norm", "attn_k_norm": "self_attn.k_norm",
    "ffn_gate": "mlp.gate_proj", "ffn_up": "mlp.up_proj", "ffn_down": "mlp.down_proj",
    "attn_norm": "input_layernorm", "ffn_norm": "post_attention_layernorm",
}


def hf_name(name: str) -> str:
    if name == "token_embd.weight":
        return "model.embed_tokens.weight"
    if name == "output_norm.weight":
        return "model.norm.weight"
    _, block, part, suffix = name.split(".")
    return f"model.layers.{block}.{HF_NAMES[part]}.{suffix}"


class SafeTensors:
    def __init__(self, path: str):
        self.map = np.memmap(path, dtype=np.uint8, mode="r")
        size = struct.unpack("<Q", self.map[:8].tobytes())[0]
        self.header = json.loads(self.map[8 : 8 + size].tobytes())
        self.start = 8 + size

    def get(self, name: str) -> np.ndarray:
        info = self.header[name]
        a, b = info["data_offsets"]
        raw = self.map[self.start + a : self.start + b]
        if info["dtype"] == "BF16":
            return (raw.view(np.uint16).astype(np.uint32) << 16).view(np.float32).reshape(info["shape"])
        dtype = {"F16": np.float16, "F32": np.float32}[info["dtype"]]
        return raw.view(dtype).astype(np.float32).reshape(info["shape"])


def write_f16(template: gguf.GGUFReader, weights: SafeTensors, path: str) -> None:
    writer = gguf.GGUFWriter(path, "qwen3")
    for key, field in template.fields.items():
        if key.startswith("GGUF.") or key in ("general.architecture", "general.file_type", "general.quantization_version"):
            continue
        kind = field.types[0]
        sub = field.types[-1] if kind == gguf.GGUFValueType.ARRAY else None
        writer.add_key_value(key, field.contents(), kind, sub_type=sub)
    writer.add_file_type(gguf.LlamaFileType.MOSTLY_F16)
    for tensor in template.tensors:
        data = weights.get(hf_name(tensor.name))
        writer.add_tensor(tensor.name, data if data.ndim == 1 else data.astype(np.float16))
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()


def quantize(src: str, dst: str) -> None:
    import llama_cpp

    params = llama_cpp.llama_model_quantize_default_params()
    params.ftype = llama_cpp.LLAMA_FTYPE_MOSTLY_Q4_K_M
    params.nthread = os.cpu_count() or 4
    if llama_cpp.llama_model_quantize(src.encode(), dst.encode(), ctypes.byref(params)) != 0:
        raise RuntimeError("quantize failed")


def verify(base_path: str, tuned_path: str) -> dict[str, int]:
    base = {t.name: t for t in gguf.GGUFReader(base_path).tensors}
    tuned = {t.name: t for t in gguf.GGUFReader(tuned_path).tensors}
    if base.keys() != tuned.keys():
        raise RuntimeError("tensor names differ")
    stats = {"untouched_identical": 0, "untouched_different": 0, "lora_changed": 0, "lora_unchanged": 0, "type_mismatch": 0}
    for name, t in tuned.items():
        if base[name].tensor_type != t.tensor_type:
            stats["type_mismatch"] += 1
            continue
        same = np.array_equal(base[name].data, t.data)
        touched = any(part in name for part in LORA_PARTS)
        stats[("lora_unchanged" if same else "lora_changed") if touched else
              ("untouched_identical" if same else "untouched_different")] += 1
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--safetensors", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    f16 = args.out + ".f16.tmp"
    try:
        write_f16(gguf.GGUFReader(args.template), SafeTensors(args.safetensors), f16)
        quantize(f16, args.out)
    finally:
        Path(f16).unlink(missing_ok=True)
    stats = verify(args.out, args.template)
    print(json.dumps(stats))
    if stats["untouched_different"] or stats["type_mismatch"] or not stats["lora_changed"]:
        Path(args.out).unlink(missing_ok=True)
        raise SystemExit("Base GGUF does not match the fine-tuned one outside LoRA tensors; output removed.")


if __name__ == "__main__":
    main()
