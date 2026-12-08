import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

# Auto-load ai-service/.env before any os.getenv() call below is executed.
# The path is anchored to BASE_DIR so startup works from any cwd;
# override=False keeps real OS environment variables taking precedence.
load_dotenv(BASE_DIR / ".env", override=False)

GGUF_MODEL_PATH = os.getenv("GGUF_MODEL_PATH", "./merged_model/model-finetune-q4_k_m.gguf")
MODEL_AUTO_DOWNLOAD: bool = (
    os.getenv("MODEL_AUTO_DOWNLOAD", "true").strip().lower() not in {"0", "false", "no", "off"}
)
HF_MODEL_REPO = os.getenv("HF_MODEL_REPO", "hocnguyen1102/hirelens-cv-extraction")
HF_READ_TOKEN = os.getenv("HF_READ_TOKEN", "")
GGUF_SHA256 = os.getenv("GGUF_SHA256") or None
HF_BASE_URL = os.getenv("HF_BASE_URL", "https://huggingface.co")

MAX_NEW_TOKENS = int(os.getenv("MAX_NEW_TOKENS", "4096"))
LOOP_MAX_STRING_CHARS = int(os.getenv("LOOP_MAX_STRING_CHARS", "2000"))
LOOP_MAX_REPEATS = int(os.getenv("LOOP_MAX_REPEATS", "3"))
CONTINUATION_ENABLED: bool = (
    os.getenv("CONTINUATION_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"}
)

MAX_INPUT_TOKENS = int(os.getenv("MAX_INPUT_TOKENS", "12288"))

CONTEXT_TOKENS: int = int(
    os.getenv("CONTEXT_TOKENS") or os.getenv("MAX_INPUT_TOKENS") or "12288"
)

# llama.cpp: số layer offload lên GPU (99 = toàn bộ; 0 = chỉ CPU). Không có bản CUDA thì bị bỏ qua.
N_GPU_LAYERS: int = int(os.getenv("N_GPU_LAYERS", "99"))

# llama.cpp: flash attention (nhanh hơn ~5% trên GPU, output không đổi).
LLAMA_FLASH_ATTN: bool = os.getenv("LLAMA_FLASH_ATTN", "0").lower() in ("1", "true", "yes")
# llama.cpp: prompt-lookup decoding, đoán trước N token bằng n-gram trong chính CV (0 = tắt).
# Greedy nên output giống hệt; nhanh hơn ~15% trên GPU nhưng cần logits_all
# (thêm ~CONTEXT_TOKENS x vocab x 4 byte RAM, ~5GB với 8192 ctx). Khuyên 4.
PROMPT_LOOKUP_TOKENS: int = int(os.getenv("PROMPT_LOOKUP_TOKENS", "0"))

QUEUE_WAIT_SECONDS: float = float(os.getenv("QUEUE_WAIT_SECONDS", "30"))

LOG_CV_CONTENT: bool = (
    os.getenv("LOG_CV_CONTENT", "").strip().lower() in {"1", "true", "yes", "on"}
)


def _resolve(p: str) -> str:
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(BASE_DIR, p))

POSTPROCESS_ENABLED: bool = (
    os.getenv("POSTPROCESS_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"}
)

# KB/KG enrichment runs by default (KG_ENABLED=true) but its extra fields are hidden by default;
# see include=kg query param on POST /api/v1/extract-cv.
KG_ENABLED: bool = (
    os.getenv("KG_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"}
)

KB_DSN: str | None = os.getenv("KB_DSN") or None

KB_SEED_DIR: str = _resolve(os.getenv("KB_SEED_DIR", "./kb/seed"))

NEO4J_URI: str | None = os.getenv("NEO4J_URI") or None
NEO4J_USER: str = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD: str | None = os.getenv("NEO4J_PASSWORD") or None
