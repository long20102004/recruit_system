#!/usr/bin/env bash
# So sanh Qwen3-1.7B base, v7aug va v7aug2 tren bo all_pdf, chay tren may GPU thue.
# Chay tu may local. Gui code, cases.jsonl (KHONG co nhan) va GGUF v7aug/v7aug2; base do GPU tu tai.
# Cham diem o may local. Xong thi xoa van ban CV va ket qua tren may GPU (tru khi --keep).
#
#   ./infra/gpu-remote/ft-compare.sh <host> <ssh-port> [tuy chon]
#
# Tuy chon:
#   --user U          tai khoan SSH (mac dinh: root)
#   --cuda-arch N     compute capability GPU (mac dinh: 86 = RTX 3090/A4000/A10; 40xx = 89)
#   --mode M          docker | venv (mac dinh: auto, docker neu may co Docker + NVIDIA runtime)
#   --limit N         chi chay N CV de thu
#   --n-ctx N         context (mac dinh: 12288)
#   --max-new-tokens N output (mac dinh: bien MAX_NEW_TOKENS hoac 4096)
#   --v7aug-gguf P    GGUF local (mac dinh: extraction/merged_model/model-v7aug-q4_k_m.gguf)
#   --v7aug2-gguf P   GGUF local (mac dinh: extraction/merged_model/model-v7aug2-q4_k_m.gguf)
#   --fetch-only      chi tai ket qua ve va cham (khi mat ket noi giua chung)
#   --keep            khong xoa du lieu tren may GPU
#
# Chay lai cung lenh se tiep tuc tu CV chua xong. Xoa ai-service/extraction/data/ft_compare/run de chay moi.
set -euo pipefail

usage() { awk 'NR>1 && /^#/ {sub(/^# ?/, ""); print; next} NR>1 {exit}' "$0"; exit 1; }
[[ $# -ge 2 ]] || usage
HOST=$1; SSH_PORT=$2; shift 2
USER_NAME=root; CUDA_ARCH=86; MODE=auto; LIMIT=0; FETCH_ONLY=0; KEEP=0
MAX_NEW_TOKENS=${MAX_NEW_TOKENS:-4096}; N_CTX=12288
V7AUG_GGUF=${V7AUG_GGUF:-}; V7AUG2_GGUF=${V7AUG2_GGUF:-}
while [[ $# -gt 0 ]]; do
  case $1 in
    --user) USER_NAME=$2; shift 2 ;;
    --cuda-arch) CUDA_ARCH=$2; shift 2 ;;
    --mode) MODE=$2; shift 2 ;;
    --limit) LIMIT=$2; shift 2 ;;
    --n-ctx) N_CTX=$2; shift 2 ;;
    --max-new-tokens) MAX_NEW_TOKENS=$2; shift 2 ;;
    --v7aug-gguf) V7AUG_GGUF=$2; shift 2 ;;
    --v7aug2-gguf) V7AUG2_GGUF=$2; shift 2 ;;
    --fetch-only) FETCH_ONLY=1; shift ;;
    --keep) KEEP=1; shift ;;
    *) echo "Tuy chon khong hop le: $1"; usage ;;
  esac
done
[[ $CUDA_ARCH =~ ^[0-9]+$ && $LIMIT =~ ^[0-9]+$ ]] || usage
[[ $MODE == auto || $MODE == docker || $MODE == venv ]] || usage
[[ $N_CTX =~ ^[1-9][0-9]*$ && $MAX_NEW_TOKENS =~ ^[1-9][0-9]*$ ]] || usage
(( N_CTX > MAX_NEW_TOKENS )) || usage

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
EXT="$REPO/ai-service/extraction"
PY="$EXT/.venv/bin/python"
DATA="$EXT/data/ft_compare"
RUN=${RUN_DIR:-"$DATA/run"}
# CASES_FILE: tep JSONL dau vao (ten tep phai la cases.jsonl), mac dinh toan bo all_pdf.
CASES=${CASES_FILE:-"$DATA/cases.jsonl"}
[[ $(basename "$CASES") == cases.jsonl ]] || { echo "CASES_FILE phai ten cases.jsonl" >&2; exit 1; }
REMOTE=/root/hirelens-ft-compare
V7AUG_GGUF=${V7AUG_GGUF:-"$EXT/merged_model/model-v7aug-q4_k_m.gguf"}
V7AUG2_GGUF=${V7AUG2_GGUF:-"$EXT/merged_model/model-v7aug2-q4_k_m.gguf"}
# Ban goc ghim tren Hugging Face; hai adapter GGUF do nguoi chay cung cap.
BASE_URL='https://huggingface.co/unsloth/Qwen3-1.7B/resolve/6262b50d6c1f8ee5e4ac750d710c33603bfc2a0c/model.safetensors'
BASE_SHA=9819664322b0979f9fbea3a70873cf4ae09769c2b483280c772b5a7b275b5234
TARGET="$USER_NAME@$HOST"
SSH_OPTS=(-p "$SSH_PORT" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30)
rssh() { ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$TARGET" "$@"; }
RSYNC_SSH="ssh -p $SSH_PORT -o StrictHostKeyChecking=accept-new -o BatchMode=yes"
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mLOI: %s\033[0m\n' "$*" >&2; exit 1; }
source "$REPO/infra/gpu-remote/hf-model.sh"

# ---------- 1. Chuan bi o may local ----------
step "Chuan bi du lieu va mo hinh o may local"
[[ -x $PY ]] || die "Thieu $PY"
if [[ $FETCH_ONLY -eq 0 ]]; then
  (cd "$EXT" && "$PY" -m eval.allpdf_dataset)
fi

# ---------- 2. Ket noi ----------
step "Ket noi $TARGET:$SSH_PORT"
if ! rssh true; then
  echo "Chua dang nhap duoc bang key. Cai key cua ban (nhap mat khau tren trang quan ly):"
  ssh-copy-id "${SSH_OPTS[@]}" "$TARGET"
  rssh true || die "Van khong SSH duoc bang key."
fi

fetch() {
  mkdir -p "$RUN"
  rsync -az -e "$RSYNC_SSH" "$TARGET:$REMOTE/run/" "$RUN/"
}

if [[ $FETCH_ONLY -eq 0 ]]; then
  # ---------- 3. Dong bo ----------
  step "Dong bo code, mo hinh, van ban CV len $REMOTE"
  rssh "command -v rsync >/dev/null || { apt-get update -qq && apt-get install -y -qq rsync >/dev/null; }
        mkdir -p -m 700 $REMOTE/run $REMOTE/merged_model && nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader"
  rsync -az --delete --exclude __pycache__ -e "$RSYNC_SSH" "$EXT/app" "$EXT/eval" "$EXT/kb" "$TARGET:$REMOTE/"
  rsync -az -e "$RSYNC_SSH" "$EXT/main.py" "$EXT/requirements.txt" "$EXT/Dockerfile.gpu" "$CASES" "$TARGET:$REMOTE/"
  # Base tu tai; hai GGUF fine-tune duoc gui tu may local va kiem SHA256 tren GPU.
  # Tai ban goc tu kho private; hai GGUF fine-tune da export o lan train truoc.
  step "May GPU tu tai mo hinh"
  hf_pull_model "$REMOTE/merged_model" model-base-q4_k_m.gguf "$BASE_SHA" || true
  for m in v7aug v7aug2; do
    if [[ $m == v7aug ]]; then model=$V7AUG_GGUF; else model=$V7AUG2_GGUF; fi
    [[ -s $model ]] || die "Thieu GGUF $m: $model (dung --${m}-gguf)."
    sha=$(sha256sum -- "$model"); sha=${sha%% *}
    rsync -az --checksum -e "$RSYNC_SSH" "$model" "$TARGET:$REMOTE/merged_model/model-$m-q4_k_m.gguf"
    remote_model_ok "$REMOTE/merged_model" "model-$m-q4_k_m.gguf" "$sha" ||
      die "SHA256 GGUF $m khong khop tren GPU."
  done
  # Ket qua da co o local thi day len de chay tiep
  [[ -d $RUN ]] && rsync -az --include='*/' --include='predictions.jsonl' --exclude='*' -e "$RSYNC_SSH" "$RUN/" "$TARGET:$REMOTE/run/"

  # ---------- 4. Moi truong chay ----------
  if [[ $MODE == auto ]]; then
    if rssh 'docker info 2>/dev/null | grep -q "Runtimes:.*nvidia"'; then MODE=docker; else MODE=venv; fi
  fi
  step "Cai moi truong ($MODE), lan dau khoang 10-15 phut (log: $REMOTE/build.log)"
  if [[ $MODE == docker ]]; then
    rssh "cd $REMOTE && docker build -f Dockerfile.gpu --build-arg CUDA_ARCH=$CUDA_ARCH -t hirelens-ft-compare . > build.log 2>&1 || { tail -30 build.log; exit 1; }"
    RUNPY="docker run --rm --gpus all --env MAX_NEW_TOKENS=$MAX_NEW_TOKENS -v $REMOTE:/work -w /work hirelens-ft-compare python3"
  else
    rssh "cd $REMOTE && [ -x venv/bin/python ] && venv/bin/python -c 'import llama_cpp' 2>/dev/null || {
      export PATH=/usr/local/cuda/bin:\$PATH
      command -v nvcc >/dev/null || { echo 'May khong co nvcc (CUDA toolkit). Dung image co CUDA devel hoac may co Docker.'; exit 1; }
      { (command -v cmake >/dev/null && command -v g++ >/dev/null && python3 -c 'import ensurepip') ||
          { apt-get update -qq && apt-get install -y -qq python3-venv python3-dev build-essential cmake git; }
        python3 -m venv venv && venv/bin/pip install -q -U pip &&
        CMAKE_ARGS='-DGGML_CUDA=on -DCMAKE_CUDA_ARCHITECTURES=$CUDA_ARCH' venv/bin/pip install --no-cache-dir llama-cpp-python &&
        venv/bin/pip install -q -r requirements.txt; } > build.log 2>&1 || { tail -30 build.log; exit 1; }
    }"
    RUNPY="env MAX_NEW_TOKENS=$MAX_NEW_TOKENS venv/bin/python"
  fi
  rssh "cd $REMOTE && $RUNPY -c 'import llama_cpp; assert llama_cpp.llama_supports_gpu_offload(), \"llama.cpp khong co CUDA\"; print(\"llama-cpp-python\", llama_cpp.__version__, \"co GPU\")'"

  # Ban goc: tai trong so tu Hugging Face roi tao GGUF ngay tren may GPU; script tu kiem tensor ngoai LoRA.
  if ! rssh "cd $REMOTE/merged_model && echo '$BASE_SHA  model-base-q4_k_m.gguf' | sha256sum -c --status 2>/dev/null"; then
    step "May GPU tu tai va tao ban goc"
    if [[ $MODE == docker ]]; then
      BUILD="docker run --rm -v $REMOTE:/work -w /work hirelens-ft-compare sh -c 'python3 -m pip install -q gguf && python3 -m eval.build_base_gguf"; END="'"
    else
      BUILD="venv/bin/pip install -q gguf && venv/bin/python -m eval.build_base_gguf"; END=""
    fi
    rssh "cd $REMOTE && rm -f merged_model/model-base-q4_k_m.gguf && curl -fL --retry 3 -sS -o base.safetensors '$BASE_URL' &&
      $BUILD --safetensors base.safetensors --template merged_model/model-v7aug-q4_k_m.gguf --out merged_model/model-base-q4_k_m.gguf$END 2>&1 | tail -1;
      rm -f base.safetensors; test -f merged_model/model-base-q4_k_m.gguf" || die "Khong tao duoc ban goc."
  fi

  # ---------- 5. Ghi moi truong ----------
  rssh "cd $REMOTE && GPU=\$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1) DRV=\$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1) &&
    LCP=\$($RUNPY -c 'import llama_cpp; print(llama_cpp.__version__)' | tail -1) &&
    B=\$(sha256sum merged_model/model-base-q4_k_m.gguf | cut -c1-64) && V=\$(sha256sum merged_model/model-v7aug-q4_k_m.gguf | cut -c1-64) &&
    V2=\$(sha256sum merged_model/model-v7aug2-q4_k_m.gguf | cut -c1-64) &&
    C=\$(sha256sum cases.jsonl | cut -c1-64) &&
    printf '{\"gpu\":\"%s\",\"driver\":\"%s\",\"llama_cpp_python\":\"%s\",\"mode\":\"$MODE\",\"date\":\"%s\",\"base_sha256\":\"%s\",\"v7aug_sha256\":\"%s\",\"v7aug2_sha256\":\"%s\",\"cases_sha256\":\"%s\",\"max_new_tokens\":$MAX_NEW_TOKENS,\"n_ctx\":$N_CTX}\n' \
      \"\$GPU\" \"\$DRV\" \"\$LCP\" \"\$(date +%F)\" \"\$B\" \"\$V\" \"\$V2\" \"\$C\" > run/env.json && cat run/env.json"

  # ---------- 6. Chay nen, lan luot tung mo hinh de do tre khong anh huong nhau ----------
  step "Chay suy luan (nen; mat ket noi van chay tiep)"
  CMDS=""
  for m in base v7aug v7aug2; do
    PROMPT=v7; [[ $m == base ]] && PROMPT=v4
    CMDS+="$RUNPY -m eval.run_models --gguf merged_model/model-$m-q4_k_m.gguf --prompt-version $PROMPT --split all_pdf=cases.jsonl --out run/$m --n-gpu-layers 99 --n-ctx $N_CTX --limit $LIMIT && "
  done
  rssh "cd $REMOTE && if [ -f run/job.pid ] && kill -0 \$(cat run/job.pid) 2>/dev/null; then echo 'Dang co lan chay truoc, theo doi tiep.'; else
    rm -f run/DONE run/FAILED; printf '%s' 'cd $REMOTE && { ${CMDS}touch run/DONE; } || touch run/FAILED' > job.sh
    nohup bash job.sh > run/job.log 2>&1 < /dev/null & echo \$! > run/job.pid; fi"
  while true; do
    sleep 20
    state=$(rssh "cd $REMOTE/run && echo base=\$(cat base/all_pdf/predictions.jsonl 2>/dev/null | wc -l) v7aug=\$(cat v7aug/all_pdf/predictions.jsonl 2>/dev/null | wc -l) v7aug2=\$(cat v7aug2/all_pdf/predictions.jsonl 2>/dev/null | wc -l) \$(ls DONE FAILED 2>/dev/null)") || { echo "Mat ket noi, thu lai..."; continue; }
    echo "$(date +%T) $state"
    [[ $state == *FAILED* ]] && { rssh "tail -20 $REMOTE/run/job.log"; die "Lan chay loi. Chay lai lenh de tiep tuc."; }
    [[ $state == *DONE* ]] && break
  done
fi

# ---------- 7. Tai ve va cham ----------
step "Tai ket qua ve $RUN va cham diem"
fetch
# compare_v7 cho phep cau hinh models/pairs; khong sua module/report dang duoc nguoi dung lam.
# Ban smoke chi tai ket qua, khong cham tren tap reviewed_unseen chua du.
if [[ $LIMIT -eq 0 ]]; then
  (cd "$EXT" && "$PY" -c 'import eval.compare_v7 as c; c.MODELS = ("base", "v7aug", "v7aug2"); c.PAIRS = ("v7aug-base", "v7aug2-base", "v7aug2-v7aug"); c.main()' --run "$RUN")
else
  step "Smoke: bo qua bao cao reviewed_unseen khi chua du du doan"
fi

# ---------- 8. Don du lieu ca nhan tren may GPU ----------
if [[ $KEEP -eq 0 ]]; then
  step "Xoa van ban CV va ket qua tren may GPU (giu moi truong va mo hinh)"
  rssh "rm -rf $REMOTE/run $REMOTE/cases.jsonl"
fi
step "Xong: $RUN/report.md"
