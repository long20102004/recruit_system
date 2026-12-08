#!/usr/bin/env bash
# Train v7 (LoRA Qwen3-1.7B) tren may GPU thue, chay tu may local.
# Chi gui len may GPU: code extraction (app, eval, training, kb), requirements,
# dataset data/retrain_v7 va nhan fixed_test/gold_reviewed_unseen.jsonl.
# Khong tai checkpoint/adapter ve may local; chi tai log, eval, GGUF va checksum.
#
#   ./infra/gpu-remote/train-v7.sh <host> <ssh-port> [tuy chon]
#
# Tuy chon:
#   --user U          tai khoan SSH (mac dinh: root)
#   --runs "..."      danh sach split:variant, mac dinh "full:train full:train_aug"
#                     split: full | fold0..fold4; variant: train | train_aug | train_aug2
#   --select-by M     loss | f1 (mac dinh: loss)
#   --smoke           chay thu (out co hau to _smoke, train_v7 nhan --smoke)
#   --fetch-only      tai ket qua ve; xoa dataset/output tren may GPU neu tat ca
#                     run da chon DONE va tai du (tru khi --keep)
#   --status          in trang thai, 3 dong log cuoi moi run va nvidia-smi
#   --keep            khong xoa dataset/ket qua tren may GPU
#
# Script KHONG cho doi train xong: gui job nen roi thoat. Theo doi bang
# --status, tai ket qua bang --fetch-only. Chay lai lenh launch khi job dang
# chay se chi bao trang thai, khong dong bo/cai lai. Run da co DONE duoc bo qua;
# run dang do resume tu checkpoint trong thu muc out. --fetch-only khong truyen
# --runs se dung lai lua chon da ghi trong job.runs tren may GPU.
#
# Dong bo dung flock tren job.lock: upload giu lock doc quyen, worker giu lock
# doc quyen suot thoi gian chay, nen khong the ghi de code/data khi worker
# dang doc. Cleanup cung chi chay khi khong co worker/upload nao giu lock.
set -euo pipefail
umask 077

usage() { awk 'NR>1 && /^#/ {sub(/^# ?/, ""); print; next} NR>1 {exit}' "$0"; exit 1; }
[[ $# -ge 2 ]] || usage
HOST=$1; SSH_PORT=$2; shift 2

USER_NAME=root
RUNS_IN="full:train full:train_aug"
SMOKE=0; FETCH_ONLY=0; STATUS=0; KEEP=0
RUNS_SET=0; SMOKE_SET=0
SELECT_BY=loss
while [[ $# -gt 0 ]]; do
  case $1 in
    --user) [[ $# -ge 2 ]] || usage; USER_NAME=$2; shift 2 ;;
    --runs) [[ $# -ge 2 ]] || usage; RUNS_IN=$2; RUNS_SET=1; shift 2 ;;
    --select-by) [[ $# -ge 2 ]] || usage; SELECT_BY=$2; shift 2 ;;
    --smoke) SMOKE=1; SMOKE_SET=1; shift ;;
    --fetch-only) FETCH_ONLY=1; shift ;;
    --status) STATUS=1; shift ;;
    --keep) KEEP=1; shift ;;
    *) echo "Tuy chon khong hop le: $1"; usage ;;
  esac
done
[[ $SSH_PORT =~ ^[0-9]+$ && ${#SSH_PORT} -le 5 ]] || usage
(( 10#$SSH_PORT >= 1 && 10#$SSH_PORT <= 65535 )) || usage
[[ $HOST =~ ^[a-zA-Z0-9_.:-]+$ && $USER_NAME =~ ^[a-zA-Z0-9_][a-zA-Z0-9_-]*$ ]] || usage
[[ $STATUS -eq 0 || $FETCH_ONLY -eq 0 ]] || usage
[[ $SELECT_BY == loss || $SELECT_BY == f1 ]] || usage

validate_runs() {
  local token split variant
  [[ -n ${1// /} ]] || die "--runs rong"
  for token in $1; do
    [[ $token =~ ^(full|fold[0-4]):(train|train_aug|train_aug2)$ ]] ||
      die "Run khong hop le (can split:variant)"
    split=${token%%:*}; variant=${token##*:}
    [[ $split == full || $split =~ ^fold[0-4]$ ]] || die "Split khong hop le: $split"
    [[ $variant == train || $variant == train_aug || $variant == train_aug2 ]] || die "Variant khong hop le: $variant"
  done
}

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
EXT="$REPO/ai-service/extraction"
DATA="$EXT/data/retrain_v7"
FIXED_GOLD="$EXT/data/ft_compare/gold_reviewed_unseen.jsonl"
LOCAL_RUNS="$EXT/data/retrain_v7_runs"

TARGET="$USER_NAME@$HOST"
SSH_OPTS=(-p "$SSH_PORT" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30)
rssh() { ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$TARGET" "$@"; }
RSYNC_SSH="ssh -p $SSH_PORT -o StrictHostKeyChecking=accept-new -o BatchMode=yes"
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
die() { printf '\033[1;31mLOI: %s\033[0m\n' "$*" >&2; exit 1; }

run_name() {
  local split=${1%%:*} variant=${1##*:} name
  name="v7_${split}_${variant}"
  [[ $SMOKE -eq 1 ]] && name="${name}_smoke"
  printf '%s' "$name"
}

validate_runs "$RUNS_IN"

# ---------- 1. Ket noi ----------
step "Ket noi $TARGET:$SSH_PORT"
if ! rssh true; then
  echo "Chua dang nhap duoc bang key. Cai key cua ban (nhap mat khau tren trang quan ly):"
  ssh-copy-id "${SSH_OPTS[@]}" "$TARGET"
  rssh true || die "Van khong SSH duoc bang key."
fi
REMOTE_HOME=$(rssh 'printf %s "$HOME"') || die "Khong doc duoc HOME tren may GPU."
[[ -n $REMOTE_HOME ]] || die "HOME tren may GPU rong."
[[ $REMOTE_HOME =~ ^/[a-zA-Z0-9_./-]+$ ]] || die "HOME tren may GPU khong duoc ho tro."
REMOTE="$REMOTE_HOME/hirelens-train-v7"

job_active() {
  rssh "cd '$REMOTE' && ! flock -n job.lock true" >/dev/null 2>&1
}

if [[ $STATUS -eq 1 ]] && ! rssh "test -d '$REMOTE'"; then
  echo "Chua co $REMOTE tren may GPU (chua chay lan nao)."
  exit 0
fi

if [[ $STATUS -eq 1 ]]; then
  rssh "command -v flock >/dev/null" || die "May GPU thieu flock."
elif [[ $FETCH_ONLY -eq 1 ]]; then
  rssh "test -d '$REMOTE'" || die "Chua co $REMOTE tren may GPU."
else
  rssh "command -v rsync >/dev/null && command -v flock >/dev/null || { apt-get update -qq && apt-get install -y -qq rsync util-linux >/dev/null 2>&1; }; command -v rsync >/dev/null && command -v flock >/dev/null" ||
    die "May GPU thieu rsync hoac flock (can cai them)."
fi

# ---------- 2. Script phu tren may GPU ----------
install_remote_scripts() {
  local suffix="$$.$RANDOM"
  rssh "umask 077; mkdir -p -m 700 '$REMOTE/runs'"
  rssh "cat > '$REMOTE/setup.sh.$suffix.tmp'" <<'SETUP'
#!/usr/bin/env bash
# Cai venv + goi can cho train v7; log ra setup.log, stamp setup.done/setup.failed.
set -uo pipefail
umask 077
cd "$(dirname "$0")"
exec 8>setup.lock
if ! flock -n 8; then echo "Setup khac dang chay (setup.lock)."; exit 3; fi
echo $$ > setup.pid
trap 'rm -f setup.pid' EXIT
rm -f setup.failed
if ! command -v gcc >/dev/null 2>&1 || ! python3 -c "import sysconfig,os,sys; sys.exit(0 if os.path.exists(os.path.join(sysconfig.get_paths()['include'],'Python.h')) else 1)"; then
  apt-get update -qq && apt-get install -y -qq python3-venv python3-dev build-essential >/dev/null 2>&1 || {
    echo "Khong cai duoc goi build can thiet."
    touch setup.failed
    exit 1
  }
fi
if [ ! -x venv/bin/python ]; then
  python3 -m venv venv || {
    rm -rf venv
    apt-get update -qq && apt-get install -y -qq python3-venv >/dev/null 2>&1 && python3 -m venv venv
  } || { echo "Khong tao duoc venv."; touch setup.failed; exit 1; }
fi
venv/bin/pip install -q -U pip || { echo "Nang cap pip loi."; touch setup.failed; exit 1; }
# unsloth keo torch/transformers/trl/datasets; cac goi con lai la import thuc te
# cua eval/training (rapidfuzz, json-repair, gguf, numpy, tokenizers).
venv/bin/pip install -q unsloth rapidfuzz json-repair gguf numpy tokenizers ||
  { echo "Cai goi loi."; touch setup.failed; exit 1; }
if venv/bin/python -c "import importlib.metadata as m; [m.version(p) for p in ('unsloth','rapidfuzz','json-repair','gguf','numpy','tokenizers')]" >/dev/null 2>&1; then
  touch setup.done
  echo "Cai dat xong $(date -Is)"
else
  echo "Thieu goi sau khi cai dat."
  touch setup.failed
  exit 1
fi
SETUP

  rssh "cat > '$REMOTE/worker.sh.$suffix.tmp'" <<'WORKER'
#!/usr/bin/env bash
# Worker chay nen: giu lock doc quyen suot thoi gian chay, cai dat neu can,
# train tuan tu tung run. Moi run co runs/<name>/{job.pid,job.log,DONE,FAILED};
# run da co DONE thi bo qua. train_v7 loi thi chi ghi loai exception da lam sach.
set -uo pipefail
umask 077
cd "$(dirname "$0")"
if [[ ${1:-} == --locked ]]; then
  # FD 9 duoc upload guard truyen sang, giu nguyen lock khong co khoang ho.
  shift
else
  exec 9>job.lock
  if ! flock -n 9; then echo "Da co job khac giu job.lock."; exit 3; fi
fi
echo $$ > job.pid
trap 'rm -f job.pid' EXIT

SMOKE=${1:-0}
[ $# -gt 0 ] && shift
SELECT_BY=${1:-loss}
[ $# -gt 0 ] && shift
RUNS="$*"
[ -n "$RUNS" ] || { echo "Danh sach run rong."; exit 2; }
printf '%s\n' "$SMOKE" > job.smoke
printf '%s\n' "$SELECT_BY" > job.select_by
printf '%s\n' $RUNS > job.runs
rm -f job.DONE

need_setup=1
if [ -f setup.done ] &&
   venv/bin/python -c "import importlib.metadata as m; [m.version(p) for p in ('unsloth','rapidfuzz','json-repair','gguf','numpy','tokenizers')]" >/dev/null 2>&1; then
  need_setup=0
fi
if [ "$need_setup" = 1 ]; then
  echo "Cai dat moi truong $(date -Is), log: setup.log"
  rm -f setup.done setup.failed
  bash setup.sh > setup.log 2>&1
  if [ ! -f setup.done ]; then
    echo "Cai dat loi, xem setup.log."
    tail -n 20 setup.log 2>/dev/null
    exit 1
  fi
fi

for token in $RUNS; do
  split=${token%%:*}
  variant=${token##*:}
  name="v7_${split}_${variant}"
  [ "$SMOKE" = 1 ] && name="${name}_smoke"
  dir="runs/$name"
  mkdir -p "$dir"
  if [ -f "$dir/DONE" ]; then
    echo "[$name] da co DONE, bo qua."
    continue
  fi
  rm -f "$dir/FAILED"
  echo "[$name] bat dau $(date -Is)" | tee -a "$dir/job.log"
  args=(--data data/retrain_v7 --split "$split" --variant "$variant" --out "$dir" --select-by "$SELECT_BY")
  [ "$SMOKE" = 1 ] && args+=(--smoke)
  venv/bin/python -u -m training.train_v7 "${args[@]}" >> "$dir/job.log" 2>&1 &
  pid=$!
  echo "$pid" > "$dir/job.pid"
  if wait "$pid"; then
    rm -f "$dir/job.pid"
    touch "$dir/DONE"
    echo "[$name] xong $(date -Is)" >> "$dir/job.log"
  else
    rm -f "$dir/job.pid"
    touch "$dir/FAILED"
    echo "[$name] LOI $(date -Is)" >> "$dir/job.log"
    exit 1
  fi
done
touch job.DONE
echo "Tat ca run da xong $(date -Is)"
WORKER

  rssh "cat > '$REMOTE/status.sh.$suffix.tmp'" <<'STATUS'
#!/usr/bin/env bash
# In trang thai job/run; --brief chi in mot dong moi muc.
set -uo pipefail
cd "$(dirname "$0")"
BRIEF=0
if [ "${1:-}" = "--brief" ]; then BRIEF=1; shift; fi
RUNS="$*"
[ -n "$RUNS" ] || RUNS=$(cat job.runs 2>/dev/null || true)
SMOKE=$(cat job.smoke 2>/dev/null || echo 0)

job_state() {
  if [ -f job.DONE ]; then echo DONE
  elif [ -f job.pid ] && kill -0 "$(cat job.pid)" 2>/dev/null; then echo RUNNING
  else echo DEAD; fi
}
setup_state() {
  if [ -f setup.done ]; then echo DONE
  elif [ -f setup.failed ]; then echo FAILED
  elif [ -f setup.pid ] && kill -0 "$(cat setup.pid)" 2>/dev/null; then echo RUNNING
  else echo IDLE; fi
}
run_state() {
  if [ -f "$1/DONE" ]; then echo DONE
  elif [ -f "$1/FAILED" ]; then echo FAILED
  elif [ -f "$1/job.pid" ] && kill -0 "$(cat "$1/job.pid")" 2>/dev/null; then echo RUNNING
  else echo PENDING; fi
}

if [ "$BRIEF" = 1 ]; then
  echo "job $(job_state)"
  echo "setup $(setup_state)"
  for token in $RUNS; do
    split=${token%%:*}; variant=${token##*:}
    name="v7_${split}_${variant}"
    [ "$SMOKE" = 1 ] && name="${name}_smoke"
    echo "$name $(run_state "runs/$name")"
  done
  exit 0
fi

echo "REMOTE=$PWD"
if flock -n job.lock true 2>/dev/null; then echo "lock: ranh"; else echo "lock: dang bi giu"; fi
echo "job: $(job_state)"
echo "setup: $(setup_state)"
for token in $RUNS; do
  split=${token%%:*}; variant=${token##*:}
  name="v7_${split}_${variant}"
  [ "$SMOKE" = 1 ] && name="${name}_smoke"
  dir="runs/$name"
  echo "[$name] $(run_state "$dir")"
  [ -f "$dir/job.log" ] && tail -n 3 -- "$dir/job.log" 2>/dev/null | sed 's/^/    /'
done
if [ -f setup.failed ]; then
  echo "setup.log (cuoi):"
  tail -n 5 -- setup.log 2>/dev/null | sed 's/^/    /'
fi
echo "GPU:"
nvidia-smi --query-gpu=index,name,utilization.gpu,memory.used,memory.total --format=csv,noheader 2>/dev/null ||
  echo "    (khong co nvidia-smi)"
STATUS
  # Chi thay script khi khong co worker/upload giu lock; mv la atomic nen ban
  # dang chay (neu co) van doc inode cu an toan.
  rssh "cd '$REMOTE' && flock -n job.lock bash -c 'chmod +x setup.sh.$suffix.tmp worker.sh.$suffix.tmp status.sh.$suffix.tmp && mv -f setup.sh.$suffix.tmp setup.sh && mv -f worker.sh.$suffix.tmp worker.sh && mv -f status.sh.$suffix.tmp status.sh'" ||
    die "Khong thay script khi job dang chay; thu lai sau."
}

# ---------- 3. Trang thai ----------
if [[ $STATUS -eq 1 ]]; then
  if job_active; then
    if rssh "test -f '$REMOTE/status.sh'"; then
      if [[ $RUNS_SET -eq 1 ]]; then
        rssh "cd '$REMOTE' && bash status.sh $RUNS_IN"
      else
        rssh "cd '$REMOTE' && bash status.sh"
      fi
    else
      echo "Job dang chay nhung thieu status.sh tren may GPU."
      rssh "nvidia-smi --query-gpu=index,name,utilization.gpu,memory.used,memory.total --format=csv,noheader" || true
    fi
  else
    install_remote_scripts
    if [[ $RUNS_SET -eq 1 ]]; then
      rssh "cd '$REMOTE' && bash status.sh $RUNS_IN"
    else
      rssh "cd '$REMOTE' && bash status.sh"
    fi
  fi
  exit 0
fi

# ---------- 4. Tai ket qua (+ don neu du dieu kien) ----------
FETCH_INCLUDES=(
  --exclude='ckpt/'
  --exclude='lora_adapter/'
  --include='*/'
  --include='DONE'
  --include='train_log.json'
  --include='step0_eval.json'
  --include='env.json'
  --include='checkpoint_selection.json'
  --include='eval_*/**'
  --include='gguf/*.gguf'
  --include='gguf_gguf/*.gguf'
  --include='*sha256*'
  --include='SHA256SUMS*'
  --include='checksums*'
  --include='*.sha256'
  --include='*.log'
  --exclude='*'
)
fetch_all() {
  local token name dest manifest failed=0
  mkdir -p "$LOCAL_RUNS"
  for token in $RUNS_IN; do
    name=$(run_name "$token")
    dest="$LOCAL_RUNS/$name"
    mkdir -p "$dest"
    step "Tai $name ve $dest"
    if ! rsync -az --prune-empty-dirs -e "$RSYNC_SSH" "${FETCH_INCLUDES[@]}" \
      "$TARGET:$REMOTE/runs/$name/" "$dest/"; then
      echo "Tai $name loi."
      failed=1
      continue
    fi
    if [[ ! -f $dest/DONE ]]; then
      echo "Thieu DONE cua $name (run chua xong?)."
      failed=1
    fi
    # Khong tin checksum artifact cu: tinh truc tiep tren GPU qua SSH.
    if ! manifest=$(rssh "cd '$REMOTE/runs/$name' && bash -s" <<'CHECKSUM'
set -euo pipefail
shopt -s nullglob
files=(gguf/*.gguf gguf_gguf/*.gguf)
((${#files[@]} > 0)) || { echo "Thieu GGUF tren may GPU." >&2; exit 1; }
sha256sum -- "${files[@]}"
CHECKSUM
    ); then
      echo "Thieu GGUF hoac khong tinh duoc SHA256 tren GPU: $name" >&2
      failed=1
      continue
    fi
    if [[ -z $manifest ]] || ! (cd "$dest" && sha256sum --check --strict <<< "$manifest"); then
      echo "GGUF thieu hoac SHA256 khong khop: $name; khong xoa du lieu GPU." >&2
      failed=1
      continue
    fi
    printf '%s\n' "$manifest" > "$dest/GPU_SHA256SUMS"
    if rssh "test -f '$REMOTE/setup.log'"; then
      rsync -az -e "$RSYNC_SSH" "$TARGET:$REMOTE/setup.log" "$dest/setup.log" || failed=1
    fi
  done
  return "$failed"
}

remote_job_runs() {
  rssh "cat '$REMOTE/job.runs' 2>/dev/null" 2>/dev/null | tr '\n' ' ' | sed 's/ *$//' || true
}

all_done() {
  local token name
  for token in $RUNS_IN; do
    name=$(run_name "$token")
    rssh "test -f '$REMOTE/runs/$name/DONE'" || return 1
  done
  return 0
}

cleanup_remote() {
  local token names=""
  for token in $RUNS_IN; do
    names+=" $(run_name "$token")"
  done
  # Kiem tra lai DONE va run ngoai lua chon ben trong cung mot lock voi lenh xoa.
  if ! rssh "cd '$REMOTE' && flock -n job.lock bash -s -- $names" <<'CLEANUP'
set -euo pipefail
for name in "$@"; do
  [[ $name =~ ^v7_(full|fold[0-4])_(train|train_aug|train_aug2)(_smoke)?$ ]] || exit 1
  [[ -f runs/$name/DONE ]] || exit 1
done
extra=0
for directory in runs/*/; do
  [[ -d $directory ]] || continue
  name=${directory#runs/}; name=${name%/}
  found=0
  for selected in "$@"; do
    [[ $name == "$selected" ]] && found=1
  done
  [[ $found -eq 1 ]] || extra=1
done
for name in "$@"; do rm -rf -- "runs/$name"; done
if [[ $extra -eq 0 ]]; then
  rm -rf -- data/retrain_v7
  echo "Da xoa dataset va output da fetch tren may GPU."
else
  echo "Da xoa output da fetch; giu dataset vi con run khac."
fi
CLEANUP
  then
    echo "Giu du lieu tren may GPU (dang co worker/upload giu lock hoac loi SSH)."
  fi
}

if [[ $FETCH_ONLY -eq 1 ]]; then
  if [[ $RUNS_SET -eq 0 ]]; then
    ADOPTED=$(remote_job_runs)
    if [[ -n $ADOPTED ]]; then
      RUNS_IN=$ADOPTED
      validate_runs "$RUNS_IN"
    fi
  fi
  if [[ $SMOKE_SET -eq 0 ]]; then
    REMOTE_SMOKE=$(rssh "cat '$REMOTE/job.smoke' 2>/dev/null" || true)
    [[ $REMOTE_SMOKE == 1 ]] && SMOKE=1
  fi
  # DONE phai ton tai TRUOC khi rsync lap danh sach file, tranh xoa artifact chua tai.
  FETCH_COMPLETE=0
  if all_done; then FETCH_COMPLETE=1; fi
  fetch_all || die "Tai ket qua chua du; giu nguyen du lieu tren may GPU."
  [[ $FETCH_COMPLETE -eq 1 ]] ||
    die "Run chua DONE truoc khi fetch; chay lai --fetch-only de tai du artifact."
  step "Da tai du: $LOCAL_RUNS"
  if [[ $KEEP -eq 0 ]]; then cleanup_remote; else step "Giu du lieu tren may GPU (--keep)"; fi
  exit 0
fi

# ---------- 5. Launch (khong cho train xong) ----------
if job_active; then
  step "Job dang chay tren may GPU; khong dong bo/cai lai"
  echo "Theo doi: $0 $HOST $SSH_PORT --status"
  echo "Tai ket qua: $0 $HOST $SSH_PORT --fetch-only"
  exit 0
fi

install_remote_scripts

if all_done; then
  step "Tat ca run da chon deu DONE tren may GPU; khong chay lai"
  echo "Tai ket qua: $0 $HOST $SSH_PORT --fetch-only"
  exit 0
fi

step "Dong bo code, requirements, dataset va nhan fixed_test len $REMOTE"
[[ -d $DATA ]] || die "Thieu dataset $DATA"
[[ -f $DATA/summary.json ]] || die "Thieu $DATA/summary.json"
[[ -f $FIXED_GOLD ]] || die "Thieu $FIXED_GOLD"
# Giu MOT lock qua tat ca lan rsync, roi truyen FD 9 cho worker nen.
# Guard doi lenh tren stdin; local loi/mat ket noi thi EOF tu giai phong lock.
coproc UPLOAD_GUARD {
  rssh "cd '$REMOTE' && exec 9>job.lock && flock -n 9 || exit 3
    printf 'READY\n'
    IFS= read -r action || exit 1
    [ \"\$action\" = LAUNCH ] || exit 1
    nohup bash worker.sh --locked $SMOKE $SELECT_BY $RUNS_IN 9>&9 >> job.log 2>&1 < /dev/null &
    printf 'LAUNCHED\n'"
}
GUARD_PID=$UPLOAD_GUARD_PID
exec {GUARD_IN}>&"${UPLOAD_GUARD[1]}"
exec {GUARD_OUT}<&"${UPLOAD_GUARD[0]}"
GUARD_ORIGINAL_IN=${UPLOAD_GUARD[1]}
GUARD_ORIGINAL_OUT=${UPLOAD_GUARD[0]}
exec {GUARD_ORIGINAL_IN}>&-
exec {GUARD_ORIGINAL_OUT}<&-
release_guard() {
  exec {GUARD_IN}>&- || true
  exec {GUARD_OUT}<&- || true
  wait "$GUARD_PID" 2>/dev/null || true
}
trap release_guard EXIT
IFS= read -r GUARD_REPLY <&"$GUARD_OUT" || die "Khong lay duoc upload lock."
[[ $GUARD_REPLY == READY ]] || die "Upload guard khong san sang."
sync_rsync() {
  rsync -az -e "$RSYNC_SSH" "$@" ||
    die "Dong bo loi (co the job khac vua chay). Kiem tra --status roi thu lai."
}
sync_rsync --delete --exclude '__pycache__' --exclude '*.pyc' --exclude 'kb/.cache/' \
  "$EXT/app" "$EXT/eval" "$EXT/training" "$EXT/kb" "$TARGET:$REMOTE/"
sync_rsync "$EXT"/requirements*.txt "$TARGET:$REMOTE/"
rssh "mkdir -p '$REMOTE/data/retrain_v7/fixed_test'"
sync_rsync "$DATA/" "$TARGET:$REMOTE/data/retrain_v7/"
sync_rsync "$FIXED_GOLD" "$TARGET:$REMOTE/data/retrain_v7/fixed_test/"

step "Gui job nen (mat SSH van tiep tuc): $RUNS_IN"
printf 'LAUNCH\n' >&"$GUARD_IN"
IFS= read -r GUARD_REPLY <&"$GUARD_OUT" || die "Khong nhan duoc xac nhan launch."
[[ $GUARD_REPLY == LAUNCHED ]] || die "Launch khong thanh cong."
release_guard
trap - EXIT
echo "Da gui. Theo doi: $0 $HOST $SSH_PORT --status"
echo "Tai ket qua:  $0 $HOST $SSH_PORT --fetch-only"
