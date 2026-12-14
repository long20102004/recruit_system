"""Remote: run ONE base model (HF safetensors -> GGUF Q4_K_M -> llama-server) over inputs.jsonl.
usage: run_model.py KEY [--limit N]   (root = /root/bc; needs /root/llama.cpp built, /root/venv)
Writes /root/bc/out/KEY/raw.jsonl (+ meta.json). Resumable by id. Deletes weights afterwards."""
import json, os, shutil, subprocess, sys, threading, time
import requests

ROOT = "/root/bc"; LL = "/root/llama.cpp"; PY = "/root/venv/bin/python"
key = sys.argv[1]; limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 0
spec = next(m for m in json.load(open(f"{ROOT}/models.json")) if m["key"] == key)
work = f"{ROOT}/work/{key}"; out = f"{ROOT}/out/{key}"; os.makedirs(work, exist_ok=True); os.makedirs(out, exist_ok=True)
gguf = f"{work}/model-q4_k_m.gguf"
env = dict(os.environ, HF_HUB_ENABLE_HF_TRANSFER="1")

def sh(cmd):
    subprocess.run(cmd, shell=True, check=True, env=env)

if not os.path.exists(gguf):
    if spec.get("prebuilt_gguf"):
        sh(f"{PY} -c \"from huggingface_hub import hf_hub_download as d;d('{spec['repo']}','{spec['prebuilt_gguf']}',local_dir='{work}')\"")
        os.rename(f"{work}/{spec['prebuilt_gguf']}", gguf)
    else:
        sh(f"{PY} -c \"from huggingface_hub import snapshot_download as d;d('{spec['repo']}',local_dir='{work}/hf',allow_patterns=['*.json','*.safetensors','*.model','*.txt','*.jinja','*.tiktoken'])\"")
        sh(f"{PY} {LL}/convert_hf_to_gguf.py {work}/hf --outtype bf16 --outfile {work}/model-bf16.gguf")
        shutil.rmtree(f"{work}/hf")
        sh(f"{LL}/build/bin/llama-quantize {work}/model-bf16.gguf {gguf} Q4_K_M")
        os.remove(f"{work}/model-bf16.gguf")
size = os.path.getsize(gguf)

port = 8089
srv = subprocess.Popen([f"{LL}/build/bin/llama-server", "-m", gguf, "-ngl", "99", "-c", "12288", "-np", "1",
                        "--jinja", "--port", str(port), "--no-webui", "-fa", "on"],
                       stdout=open(f"{out}/server.log", "w"), stderr=subprocess.STDOUT)
base = f"http://127.0.0.1:{port}"
for _ in range(300):
    try:
        if requests.get(base + "/health", timeout=2).status_code == 200: break
    except Exception: pass
    time.sleep(1)
else:
    srv.kill(); sys.exit("server did not start")

peak = [0]; stop = [False]
def sample():
    while not stop[0]:
        v = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True).stdout.strip()
        if v: peak[0] = max(peak[0], int(v.split()[0]))
        time.sleep(1)
threading.Thread(target=sample, daemon=True).start()

rows = [json.loads(l) for l in open(f"{ROOT}/inputs.jsonl", encoding="utf-8") if l.strip()]
if limit: rows = rows[:limit]
raw = f"{out}/raw.jsonl"
done = {json.loads(l)["id"] for l in open(raw)} if os.path.exists(raw) else set()
with open(raw, "a", encoding="utf-8") as f:
    for i, r in enumerate([r for r in rows if r["id"] not in done], 1):
        body = {"messages": [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]}],
                "temperature": 0, "max_tokens": 4096, "stream": False}
        if spec.get("no_think"): body["chat_template_kwargs"] = {"enable_thinking": False}
        t0 = time.time(); rec = {"id": r["id"]}
        try:
            j = requests.post(base + "/v1/chat/completions", json=body, timeout=900).json()
            ch = j["choices"][0]
            rec.update(text=ch["message"].get("content") or "", finish=ch.get("finish_reason"),
                       prompt_tokens=j["usage"]["prompt_tokens"], output_tokens=j["usage"]["completion_tokens"],
                       timings=j.get("timings"))
        except Exception as e:
            rec.update(text="", error=type(e).__name__, finish="error")
        rec["latency_s"] = round(time.time() - t0, 2)
        f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
        if i % 10 == 0: print(key, i, flush=True)
stop[0] = True; srv.terminate(); srv.wait()
json.dump({"key": key, "repo": spec["repo"], "gguf_bytes": size, "vram_peak_mib": peak[0], "n_ctx": 12288},
          open(f"{out}/meta.json", "w"))
shutil.rmtree(work, ignore_errors=True)
print("done", key, size, peak[0])
