#!/bin/bash
# Chay TREN may GPU (sau remote-bootstrap.sh: can uv + nvcc 12.8). Build mot wheel llama-cpp-python
# dung chung cho RTX 30xx (sm_86), 40xx (sm_89), 50xx (sm_120) + PTX compute_120 cho GPU moi hon.
# GGML_NATIVE=OFF: khong toi uu theo CPU cua may build, de wheel chay tren CPU may thue khac.
# Ket qua: /root/wheels/llama_cpp_python-<ver>-*.whl va file .sha256 ; log: /root/logs/build-wheel.log
#   LLAMA_VER=0.3.38 ARCHS="86-real;89-real;120-real;120-virtual" /root/build-wheel.sh
set -euo pipefail
LLAMA_VER=${LLAMA_VER:-0.3.38}
ARCHS=${ARCHS:-86-real;89-real;120-real;120-virtual}
export PATH=/root/.local/bin:/usr/local/cuda-12.8/bin:$PATH CUDA_HOME=/usr/local/cuda-12.8
# nproc bao ca may (vd 64) nhung container ckey bi gioi han CPU (cpu.max, vd 7,68 CPU):
# lay so CPU theo quota, chay nice 19 de khong lam cham service dang phuc vu.
Q=$(cut -d" " -f1 /sys/fs/cgroup/cpu.max 2>/dev/null); PER=$(cut -d" " -f2 /sys/fs/cgroup/cpu.max 2>/dev/null)
if [[ ${Q:-max} =~ ^[0-9]+$ ]]; then CPUS=$(( (Q + PER - 1) / PER )); else CPUS=$(nproc); fi
# nice khong du: quota CFS ap cho ca container, build dung het quota thi service cung bi throttle.
# Chi dung mot nua so CPU cho build.
CPUS=$(( CPUS / 2 > 0 ? CPUS / 2 : 1 ))
export CMAKE_BUILD_PARALLEL_LEVEL=$CPUS
renice -n 19 -p $$ >/dev/null
W=/root/wheel-build; OUT=/root/wheels
mkdir -p $W $OUT
cd $W
uv venv -q --allow-existing --seed -p 3.11 .venv
T0=$(date +%s)
CMAKE_ARGS="-DGGML_CUDA=on -DGGML_NATIVE=OFF -DCMAKE_CUDA_ARCHITECTURES=$ARCHS -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc" \
  .venv/bin/pip wheel --no-deps --no-binary llama-cpp-python --no-cache-dir -w $OUT "llama-cpp-python==$LLAMA_VER"
cd $OUT
for f in llama_cpp_python-$LLAMA_VER-*.whl; do sha256sum "$f" > "$f.sha256"; done
ls -la $OUT
echo "WHEEL_OK $(( $(date +%s) - T0 ))s"
