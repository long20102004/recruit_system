"""Run one GGUF through the serving code against a llama-server (CUDA) instead of llama-cpp-python.

    python -m eval.run_models_server --server http://127.0.0.1:8090 --prompt-version v7 \
        --split test50=data/retrain_v8/test50/cases.jsonl --out /root/v8/gguf_eval/v8

Same path as eval.run_models (selected prompt, greedy, stop tokens, LoopGuard, continuation,
JSON parse with fragment merge); only the llama.cpp binding is replaced by a thin HTTP shim that
mimics ``llama_cpp.Llama.__call__(stream=True)`` and ``tokenize``. Writes
<out>/<split>/predictions.jsonl in the eval.predict format; resumable. stdout: counts only.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path


class ServerLlm:
    """Minimal stand-in for llama_cpp.Llama backed by llama-server's /completion endpoint."""

    def __init__(self, url: str, timeout: float = 600.0) -> None:
        self.url = url.rstrip("/")
        self.timeout = timeout

    def _post(self, path: str, payload: dict):
        req = urllib.request.Request(self.url + path, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=self.timeout)

    def tokenize(self, text: bytes, add_bos: bool = False, special: bool = True) -> list[int]:
        with self._post("/tokenize", {"content": text.decode("utf-8"), "add_special": add_bos,
                                      "parse_special": special}) as resp:
            return json.load(resp)["tokens"]

    def __call__(self, prompt: str, max_tokens: int, temperature: float = 0.0,
                 repeat_penalty: float = 1.0, stop=None, stream: bool = True):
        payload = {"prompt": prompt, "n_predict": max_tokens, "temperature": temperature,
                   "top_k": 1, "repeat_penalty": repeat_penalty, "stop": stop or [],
                   "stream": True, "cache_prompt": False}
        return self._stream(payload)

    def _stream(self, payload: dict):
        with self._post("/completion", payload) as resp:
            for raw in resp:
                line = raw.decode("utf-8").strip()
                if not line.startswith("data:"):
                    continue
                event = json.loads(line[5:].strip())
                finish = None
                if event.get("stop"):
                    finish = "length" if event.get("stop_type") == "limit" else "stop"
                yield {"choices": [{"text": event.get("content", ""), "finish_reason": finish}]}
                if event.get("stop"):
                    return


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--server", required=True)
    ap.add_argument("--prompt-version", default="v4", choices=["v4", "v7"])
    ap.add_argument("--split", action="append", required=True, help="name=path.jsonl (repeatable)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-ctx", type=int, default=12288)
    args = ap.parse_args(argv)

    from app.services import model_loader
    from app.services import generator, prompt
    from training import legacy_prompt_v3
    from unittest.mock import patch
    from app.utils.json_parse import extract_json
    from app.utils.text import clean_cv_text

    state = model_loader.state
    state.llm = ServerLlm(args.server)
    state.engine, state.context_tokens = "llama_cpp", args.n_ctx
    for spec in args.split:
        name, path = spec.split("=", 1)
        rows = [json.loads(line) for line in Path(path).open(encoding="utf-8") if line.strip()]
        out_dir = Path(args.out) / name
        out_dir.mkdir(parents=True, exist_ok=True)
        pred_path = out_dir / "predictions.jsonl"
        done = set()
        if pred_path.exists():
            done = {json.loads(line)["id"] for line in pred_path.open(encoding="utf-8") if line.strip()}
        todo = [r for r in rows if r["id"] not in done]
        print(f"[{name}] {len(rows)} rows, {len(done)} done, {len(todo)} to run", flush=True)
        with pred_path.open("a", encoding="utf-8") as f:
            for i, row in enumerate(todo, 1):
                t0 = time.time()
                status, data, tokens, reason = 200, None, None, None
                try:
                    renderer = legacy_prompt_v3 if args.prompt_version == "v4" else prompt
                    with patch.object(generator, "build_prompt", renderer.render_prompt):
                        gen = generator.generate_cv_result(clean_cv_text(row["input"]))
                    tokens, reason = gen.output_tokens, gen.reason
                    data = extract_json(gen.text)
                    if not isinstance(data, dict):
                        status, data = 502, None
                except Exception as e:  # noqa: BLE001 — record the failure type only
                    status, data, reason = 500, None, type(e).__name__
                dt = round(time.time() - t0, 2)
                f.write(json.dumps({"id": row["id"], "status": status, "latency_s": dt, "output_tokens": tokens,
                                    "truncated": reason, "data": data}, ensure_ascii=False) + "\n")
                f.flush()
                if i % 10 == 0 or i == len(todo):
                    print(f"[{name}] {i}/{len(todo)} last={dt}s status={status}", flush=True)
    sys.exit(0)


if __name__ == "__main__":
    main()
