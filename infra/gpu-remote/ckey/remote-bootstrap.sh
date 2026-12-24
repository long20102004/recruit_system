#!/bin/bash
# Chay TREN may GPU ckey.vn (container, khong Docker/systemd). Do ckey-setup.sh goi, chay nen.
# Cai song song moi thu co the, bat tung service ngay khi venv cua no xong:
#   apt (libgomp1)   ─┐
#   uv + Python 3.11 ─┼─> venv matching ─> venv interview ─> start interview, matching (libgomp lay tu torch/lib)
#   tai GGUF + wheel ─┤   (torch cu130)
#   Caddy            ─┘─> venv extraction: cai wheel llama-cpp-python build san (sm_86/89/120a) tu HF
#                         + thu vien CUDA tu pip; tai wheel loi -> apt nvcc 12.8 + build tai cho (~10 phut)
# Tien do: /root/logs/bootstrap.log (moi dong "OK <buoc> <giay>" hoac "FAIL <buoc>").
set -u
export DEBIAN_FRONTEND=noninteractive PATH=/root/.local/bin:/usr/local/cuda-12.8/bin:$PATH
export UV_LINK_MODE=hardlink CUDA_HOME=/usr/local/cuda-12.8
A=/root/recruit_system/ai-service
L=/root/logs; mkdir -p $L
B=$L/bootstrap.log
CUDA_ARCH=${CUDA_ARCH:-120}
GGUF=model-v9-q4_k_m.gguf
GGUF_SHA=c6d411119f061e6878c9b380f0d0e8d1c6b4a543fe91af28056886f2a494b980
HF_REPO=hocnguyen1102/hirelens-cv-extraction
# Wheel build san bang build-wheel.sh (xem CKEY-SETUP.md muc 6). Dat LLAMA_WHEEL= de bo qua, build tai cho.
LLAMA_WHEEL=${LLAMA_WHEEL-llama_cpp_python-0.3.38-py3-none-linux_x86_64.whl}
LLAMA_WHEEL_SHA=6bb9c9e487202f83083383eba0b78197bfd1ce18f38313fa000e5250a84f1d09
CUDA_PIP=("nvidia-cuda-runtime-cu12==12.8.*" "nvidia-cublas-cu12==12.8.*")
TORCH="torch==2.14.0"; IDX=https://download.pytorch.org/whl/cu130
T0=$(date +%s)
log() { echo "$1 $2 $(( $(date +%s) - T0 ))s" >> $B; }
# step <ten> <lenh...>: chay, ghi log rieng, danh dau OK/FAIL
step() { local n=$1; shift; if "$@" > $L/step-$n.log 2>&1; then log OK $n; else log FAIL $n; return 1; fi; }
waitfor() { until grep -qE "^(OK|FAIL) $1 " $B 2>/dev/null; do sleep 3; done; grep -q "^OK $1 " $B; }

# Khong service nao cho buoc nay (mirror apt co may rat cham). gcc + libc6-dev: interview can khi cham cau dau tien
# (triton bien dich kernel), thieu thi /health van ok nhung cham diem bao loi 500.
do_apt() {
  apt-get update -qq && apt-get install -y -qq --no-install-recommends libgomp1 gcc libc6-dev postgresql-client iproute2 && apt-get clean
}
# Chi khi phai build llama.cpp tai cho.
do_apt_cuda() {
  apt-get install -y -qq --no-install-recommends build-essential cmake \
    cuda-nvcc-12-8 libcublas-dev-12-8 cuda-cudart-dev-12-8 cuda-nvml-dev-12-8 && apt-get clean
}
do_uv() {
  mkdir -p /root/.local/bin && cd /tmp &&
  curl -fsSL -o uv.tgz https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz &&
  tar xzf uv.tgz && cp uv-x86_64-unknown-linux-gnu/uv uv-x86_64-unknown-linux-gnu/uvx /root/.local/bin/ &&
  rm -rf uv.tgz uv-x86_64-unknown-linux-gnu && uv python install 3.11
}
do_gguf() {
  local d=$A/models/cv-extraction; mkdir -p $d; cd $d
  echo "$GGUF_SHA  $GGUF" | sha256sum -c --status 2>/dev/null && return 0
  curl -fL --retry 3 -sS -H "Authorization: Bearer $(cat /root/.hf-token)" -o $GGUF.part \
    https://huggingface.co/$HF_REPO/resolve/main/$GGUF &&
  echo "$GGUF_SHA  $GGUF.part" | sha256sum -c --status && mv -f $GGUF.part $GGUF
}
hf_get() { # hf_get <ten file tren HF> <thu muc> <sha256>
  local n=$1 d=$2 sha=$3; mkdir -p $d; cd $d
  echo "$sha  $n" | sha256sum -c --status 2>/dev/null && return 0
  curl -fL --retry 3 -sS -H "Authorization: Bearer $(cat /root/.hf-token)" -o $n.part \
    https://huggingface.co/$HF_REPO/resolve/main/$4$n &&
  echo "$sha  $n.part" | sha256sum -c --status && mv -f $n.part $n
}
do_wheel() { [ -n "$LLAMA_WHEEL" ] && hf_get $LLAMA_WHEEL /root/wheels $LLAMA_WHEEL_SHA wheels/; }
do_caddy() {
  command -v caddy >/dev/null && return 0
  cd /tmp && curl -fsSL -o caddy.tgz https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz &&
  tar xzf caddy.tgz caddy && mv caddy /usr/local/bin/ && rm caddy.tgz
}
venv_matching() {
  cd $A/matching/service && uv venv -q --allow-existing -p 3.11 .venv &&
  uv pip install -p .venv/bin/python "$TORCH" --index-url $IDX &&
  uv pip install -p .venv/bin/python -r docker/requirements.lock.txt &&
  uv pip install -p .venv/bin/python --no-deps -e .
}
venv_interview() {
  cd $A/interview/service && uv venv -q --allow-existing -p 3.11 .venv &&
  uv pip install -p .venv/bin/python "$TORCH" --index-url $IDX &&
  uv pip install -p .venv/bin/python -r requirements-interview.txt
}
venv_extraction_wheel() {
  cd $A/extraction && uv venv -q --allow-existing -p 3.11 .venv &&
  uv pip install -p .venv/bin/python /root/wheels/$LLAMA_WHEEL "${CUDA_PIP[@]}" &&
  uv pip install -p .venv/bin/python -r requirements.txt
}
venv_extraction() {
  cd $A/extraction && uv venv -q --allow-existing -p 3.11 .venv &&
  CMAKE_ARGS="-DGGML_CUDA=on -DCMAKE_CUDA_ARCHITECTURES=$CUDA_ARCH -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc" \
    uv pip install -p .venv/bin/python --no-cache llama-cpp-python &&
  uv pip install -p .venv/bin/python -r requirements.txt
}
# Lan dau co the thieu build-essential (apt chua xong): cho apt roi thu lai 1 lan.
retry_after_apt() { local n=$1; shift; step $n "$@" || { waitfor apt && step $n "$@"; }; }

: > $B; log START all
step apt do_apt &
step caddy do_caddy && /root/ai-services.sh start-one caddy >/dev/null && log OK caddy-up &
( step gguf do_gguf & step wheel do_wheel & wait; rm -f /root/.hf-token ) &
step uv do_uv || exit 1
# libgomp.so.1 (llama.cpp CPU backend, lightgbm): chep ban torch kem san vao /root/lib, khoi cho apt.
gomp_from_torch() { mkdir -p /root/lib && cp -f $A/matching/service/.venv/lib/python3.11/site-packages/torch/lib/libgomp.so.1 /root/lib/; }
( retry_after_apt venv-matching venv_matching; M=$?
  { [ $M -eq 0 ] && step libgomp gomp_from_torch; } || { waitfor apt && log OK libgomp; }
  retry_after_apt venv-interview venv_interview && /root/ai-services.sh start-one interview >/dev/null && log OK interview-up
  [ $M -eq 0 ] && /root/ai-services.sh start-one matching >/dev/null && log OK matching-up ) &
( if waitfor wheel && step venv-extraction venv_extraction_wheel; then :; else
    waitfor apt && step apt-cuda do_apt_cuda && step venv-extraction-build venv_extraction; fi &&
  waitfor gguf && waitfor libgomp &&
  /root/ai-services.sh start-one extraction >/dev/null && log OK extraction-up ) &
wait
uv cache clean >/dev/null 2>&1; rm -rf /root/.cache/pip
log DONE all
df -h / | tail -1 >> $B
