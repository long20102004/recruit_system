#!/bin/bash
# Bat/tat 3 service AI + Caddy tren may GPU ckey.vn (khong Docker).
#   Service chi nghe 127.0.0.1: interview 8100, extraction 8101, cvmatch 8103.
#   Caddy nghe :8000 (cong ckey public ra ngoai, vd 10042) va chia theo duong dan
#   /interview /extraction /cvmatch. Khong kiem tra token (cvmatch tu kiem SERVICE_TOKEN).
#   cvmatch noi thang Postgres tren AWS: $CVMATCH_DB_HOST:$CVMATCH_DB_PORT (ghi trong .env).
#   ./ai-services.sh start|stop|status|start-one <interview|extraction|matching|caddy>|restart-one <...>
A=/root/recruit_system/ai-service
LOG=/root/logs; mkdir -p $LOG /root/data/interview-output
set -a; . /root/recruit_system/.env; set +a
export PATH=/root/.local/bin:/usr/local/bin:$PATH TOKENIZERS_PARALLELISM=false

start_interview() {
  cd $A/interview/service
  # bootstrap.py gan cung cong 8000 (Caddy dang giu) -> goi prepare() roi tu chay uvicorn.
  PATH=$PWD/.venv/bin:$PATH \
  HIRELENS_MODE=${INTERVIEW_SCORING_MODE:-bertscore} HIRELENS_DEVICE=cuda HIRELENS_THREADS=8 \
  HIRELENS_BATCH_SIZE=4 HIRELENS_BERT_MODEL=${INTERVIEW_BERT_MODEL:-bert-base-multilingual-cased} \
  HIRELENS_CRITERION_THRESHOLD=${INTERVIEW_CRITERION_THRESHOLD:-0.85} \
  HIRELENS_OUTPUT=/root/data/interview-output \
  HIRELENS_FINETUNE_DIR=$A/interview/service/output/bert_finetuned_self/model OMP_NUM_THREADS=8 \
    nohup sh -c 'python -c "from src.bootstrap import prepare; prepare()" &&
      exec uvicorn src.api:app --host 127.0.0.1 --port 8100 --workers 1' > $LOG/interview.log 2>&1 &
  echo $! > $LOG/interview.pid
}

start_extraction() {
  cd $A/extraction
  # Thu vien CUDA: tu goi pip nvidia-* (wheel build san) hoac CUDA 12.8 cai bang apt (build tai cho).
  local nv=$PWD/.venv/lib/python3.11/site-packages/nvidia
  # libllama can libgomp.so.1: /root/lib (bootstrap chep tu torch), khoi cho apt libgomp1.
  LD_LIBRARY_PATH=$nv/cuda_runtime/lib:$nv/cublas/lib:/usr/local/cuda-12.8/lib64:/root/lib:${LD_LIBRARY_PATH:-} N_GPU_LAYERS=99 \
  GGUF_MODEL_PATH=$A/models/cv-extraction/model-v9-q4_k_m.gguf KG_ENABLED=true \
  LLAMA_FLASH_ATTN=1 PROMPT_LOOKUP_TOKENS=${PLT:-4} \
    nohup .venv/bin/uvicorn main:app --host 127.0.0.1 --port 8101 > $LOG/extraction.log 2>&1 &
  echo $! > $LOG/extraction.pid
}

start_matching() {
  cd $A/matching/service
  # CVMATCH_TOKEN_CACHE: giu token JD/CV trong RAM, vi DB o AWS Sydney qua xa (~160 ms, ~0,1 MB/s moi ket noi).
  # lightgbm can libgomp.so.1: /root/lib (bootstrap chep tu torch) hoac torch/lib cua venv.
  LD_LIBRARY_PATH=/root/lib:$PWD/.venv/lib/python3.11/site-packages/torch/lib:${LD_LIBRARY_PATH:-} \
  CVMATCH_ENV=prod CVMATCH_DEVICE=cuda CVMATCH_KB_DIR=$A/matching/kb-builder/out/snapshot \
  CVMATCH_HOST=127.0.0.1 CVMATCH_PORT=8103 CVMATCH_SERVICE_TOKEN=$SERVICE_TOKEN \
  CVMATCH_DB_URL=postgresql://cvmatch:${CVMATCH_DB_PASSWORD}@${CVMATCH_DB_HOST}:${CVMATCH_DB_PORT:-5433}/cvmatch \
  OMP_NUM_THREADS=4 CVMATCH_TOKEN_CACHE=${CVMATCH_TOKEN_CACHE:-600} \
    nohup .venv/bin/cvmatch api prod > $LOG/matching.log 2>&1 &
  echo $! > $LOG/matching.pid
}

start_caddy() {
  nohup caddy run --config /root/Caddyfile --adapter caddyfile > $LOG/caddy.log 2>&1 &
  echo $! > $LOG/caddy.pid
}

stop_one() {
  [ -f $LOG/$1.pid ] || return 0
  pkill -P "$(cat $LOG/$1.pid)" 2>/dev/null; kill "$(cat $LOG/$1.pid)" 2>/dev/null; rm -f $LOG/$1.pid
}

running() { [ -f $LOG/$1.pid ] && kill -0 "$(cat $LOG/$1.pid)" 2>/dev/null; }

case ${1:-status} in
  start-one) if running $2; then echo "$2 dang chay"; else start_$2; echo started $2; fi ;;
  restart-one) stop_one $2; sleep 2; start_$2; echo restarted $2 ;;
  start) start_caddy; start_interview; start_extraction; start_matching; echo started ;;
  stop) for s in interview extraction matching caddy; do stop_one $s; done; echo stopped ;;
  status) for s in interview extraction cvmatch; do
            printf '%-11s ' $s; curl -s -m 5 http://127.0.0.1:8000/$s/health | head -c 150 || printf 'down'; echo
          done ;;
esac
