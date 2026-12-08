import os

from app.core.config import (
    CONTEXT_TOKENS,
    _resolve,
)
from app.core.logging import logger
from app.services.model_fetch import ensure_gguf


class ModelState:
    def __init__(self):
        self.engine = None
        self.llm = None
        self.gguf_path_used = None
        self.context_tokens = None
        self.fallback_reason = None


state = ModelState()


def resolve_gguf_path(configured: str) -> tuple[str | None, str | None]:
    """Xác định đường dẫn file GGUF.

    - Nếu configured là file tồn tại -> trả về configured.
    - Ngược lại tìm các file *.gguf trong os.path.dirname(configured):
      + đúng 1 file -> trả về đường dẫn đó và log info.
      + 0 file -> (None, "Không tìm thấy file GGUF").
      + >1 file -> (None, "Có nhiều file GGUF, hãy đặt GGUF_MODEL_PATH").
    """
    if os.path.isfile(configured):
        return configured, None

    parent_dir = os.path.dirname(configured)
    if not os.path.isdir(parent_dir):
        return None, "Không tìm thấy file GGUF"

    try:
        entries = os.listdir(parent_dir)
    except OSError:
        return None, "Không tìm thấy file GGUF"

    candidates = [
        os.path.join(parent_dir, f)
        for f in entries
        if f.lower().endswith(".gguf") and os.path.isfile(os.path.join(parent_dir, f))
    ]
    candidates.sort()

    if len(candidates) == 1:
        chosen = candidates[0]
        logger.info(f"Tự động chọn file GGUF: {chosen}")
        return chosen, None
    if len(candidates) == 0:
        return None, "Không tìm thấy file GGUF"
    return None, "Có nhiều file GGUF, hãy đặt GGUF_MODEL_PATH"


def _preload_cuda_libs():
    try:
        import ctypes
        import glob
        _cuda_dirs = [
            "/usr/local/cuda/lib64",
            "/usr/local/cuda-12/lib64",
            "/usr/local/cuda-12.4/lib64",
            "/usr/local/cuda-12.2/lib64",
            "/usr/local/cuda-12.1/lib64",
            "/usr/local/cuda-12.0/lib64",
            "/usr/lib/x86_64-linux-gnu",
        ]
        try:
            import site
            for _sp in site.getsitepackages():
                _cuda_dirs.extend(glob.glob(os.path.join(_sp, "nvidia", "*", "lib")))
        except Exception:
            pass
        for _d in _cuda_dirs:
            if os.path.isdir(_d):
                for _lib in ["libcudart.so.12", "libcudart.so", "libcublas.so.12", "libcublas.so"]:
                    _p = os.path.join(_d, _lib)
                    if os.path.exists(_p):
                        try:
                            ctypes.CDLL(_p, mode=ctypes.RTLD_GLOBAL)
                        except Exception:
                            pass
    except Exception as _ce:
        logger.debug(f"Preload CUDA libs note: {_ce}")


def _load_llama_cpp():
    from app.core import config as _cfg

    configured = _resolve(_cfg.GGUF_MODEL_PATH)
    try:
        ensure_gguf(configured)
    except Exception as error:
        raise RuntimeError(
            f"Không tìm thấy file GGUF được chỉ định hoặc không thể tải ({configured}): {error}"
        ) from error
    if not os.path.isfile(configured):
        raise RuntimeError(f"Không tìm thấy file GGUF được chỉ định: {configured}")
    gguf_path = configured

    try:
        _preload_cuda_libs()

        from llama_cpp import Llama

        logger.info(f"GGUF found: {gguf_path}")
        logger.info("Loading GGUF (merged finetune, LoRA adapter KHÔNG cần thiết)...")
        extra = {}
        if _cfg.LLAMA_FLASH_ATTN:
            extra["flash_attn"] = True
        if _cfg.PROMPT_LOOKUP_TOKENS > 0:
            from llama_cpp.llama_speculative import LlamaPromptLookupDecoding

            extra["logits_all"] = True
            extra["draft_model"] = LlamaPromptLookupDecoding(num_pred_tokens=_cfg.PROMPT_LOOKUP_TOKENS)
        if extra:
            logger.info(f"llama.cpp tối ưu: flash_attn={_cfg.LLAMA_FLASH_ATTN} prompt_lookup={_cfg.PROMPT_LOOKUP_TOKENS}")
        llm = Llama(
            model_path=gguf_path,
            n_ctx=CONTEXT_TOKENS,
            n_threads=6,
            n_gpu_layers=_cfg.N_GPU_LAYERS,  # mặc định 99 = offload toàn bộ lên GPU
            verbose=True,
            **extra,
        )
        state.llm = llm
        state.engine = "llama_cpp"
        state.gguf_path_used = gguf_path
        state.context_tokens = CONTEXT_TOKENS
        state.fallback_reason = None
        logger.info("=" * 70)
        logger.info("MODEL LOADED SUCCESSFULLY (llama.cpp GGUF)")
        logger.info("=" * 70)
    except Exception as e:
        raise RuntimeError(f"Nạp GGUF thất bại ({gguf_path}): {type(e).__name__}: {e}") from e


def load_model():
    logger.info("=" * 70)
    logger.info("Loading CV Extraction Model")
    logger.info("=" * 70)

    # Clear the previous model before attempting a new load.
    state.__init__()
    _load_llama_cpp()
