#!/usr/bin/env bash
# Dung 3 service AI tren may GPU thue o ckey.vn va tro backend AWS sang. Chay tu laptop.
# Xem infra/gpu-remote/CKEY-SETUP.md.
#
#   ./infra/gpu-remote/ckey-setup.sh <ip> <ssh-port> <public-port>
#
#   <public-port>  cong ckey hien o muc "vLLM API" (map vao cong 8000 trong container)
# Bien moi truong tuy chon:
#   CKEY_PASS=...        mat khau root (chi can lan dau, de cai SSH key; can sshpass)
#   AWS=ubuntu@16.179.253.32   may backend (lay secret trong .env va cap nhat URL AI)
#   NO_AWS_UPDATE=1      khong chay update-ai-url.sh tren AWS
set -euo pipefail
[[ $# -ge 3 ]] || { sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
IP=$1; SSH_PORT=$2; PUB_PORT=$3
AWS=${AWS:-ubuntu@16.179.253.32}
AWS_DIR=recruit_system
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
HERE="$REPO/infra/gpu-remote/ckey"
G="root@$IP"
SSH_OPTS=(-p "$SSH_PORT" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30 -o ConnectTimeout=15)
rssh() { ssh "${SSH_OPTS[@]}" -o BatchMode=yes "$G" "$@"; }
aws() { ssh -o BatchMode=yes -o ConnectTimeout=15 "$AWS" "$@"; }
T0=$(date +%s)
step() { printf '\n\033[1;36m[%3ss] %s\033[0m\n' "$(( $(date +%s) - T0 ))" "$*"; }
die() { printf '\033[1;31mLOI: %s\033[0m\n' "$*" >&2; exit 1; }

step "SSH $G:$SSH_PORT"
ssh-keygen -R "[$IP]:$SSH_PORT" >/dev/null 2>&1 || true
if ! rssh true 2>/dev/null; then
  [[ -n ${CKEY_PASS:-} ]] || die "Chua vao duoc bang key. Chay lai voi CKEY_PASS='<mat khau root>'."
  command -v sshpass >/dev/null || die "Can sshpass (dnf install sshpass) hoac tu chay ssh-copy-id."
  SSHPASS=$CKEY_PASS sshpass -e ssh-copy-id -i ~/.ssh/id_ed25519.pub "${SSH_OPTS[@]}" "$G" >/dev/null 2>&1
  rssh true || die "Van khong SSH duoc bang key."
fi
CAP=$(rssh "nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader" | head -1)
echo "GPU: $CAP"
CUDA_ARCH=$(echo "$CAP" | awk -F', ' '{gsub(/\./,"",$3); print $3}')
[[ $CUDA_ARCH =~ ^[0-9]+$ ]] || die "Khong doc duoc compute_cap."

step "Lay secret tu $AWS:$AWS_DIR/.env va HF token"
AWS_ENV=$(aws "grep -E '^(SERVICE_TOKEN|CVMATCH_HMAC_KEY|CVMATCH_DB_PASSWORD|INTERVIEW_[A-Z_]+|HF_READ_TOKEN)=' $AWS_DIR/.env")
HF=$(sed -n 's/^HF_READ_TOKEN=//p' <<<"$AWS_ENV" | tail -1)
[[ -n $HF ]] || HF=$(sed -n 's/^HF_READ_TOKEN=//p' ~/.config/hirelens/hf-read.env 2>/dev/null | tail -1)
[[ -n $HF ]] || die "Khong co HF_READ_TOKEN (AWS .env hoac ~/.config/hirelens/hf-read.env)."
grep -q '^CVMATCH_DB_PASSWORD=.' <<<"$AWS_ENV" || die "AWS .env thieu CVMATCH_DB_PASSWORD."
AWS_HOST=${AWS#*@}

step "Day code ai-service + script (tar qua SSH, khong can rsync)"
rssh "mkdir -p /root/recruit_system /root/logs"
tar -C "$REPO" -czf - --exclude=.venv --exclude=__pycache__ --exclude=.pytest_cache --exclude='checkpoint-*' \
  --exclude=ai-service/extraction/data --exclude=ai-service/extraction/training \
  --exclude=ai-service/extraction/merged_model --exclude='*.docx' --exclude=notebooks \
  --exclude=ai-service/models/cv-extraction --exclude=ai-service/matching/service/research \
  ai-service | rssh "cd /root/recruit_system && tar xzf - && du -sh ai-service | cut -f1"
tar -C "$HERE" -czf - remote-bootstrap.sh ai-services.sh Caddyfile | rssh "cd /root && tar xzf - && chmod +x remote-bootstrap.sh ai-services.sh"
{ grep -v '^HF_READ_TOKEN=' <<<"$AWS_ENV"; echo "CVMATCH_DB_HOST=$AWS_HOST"; echo "CVMATCH_DB_PORT=5433"; } \
  | rssh "umask 077; cat > /root/recruit_system/.env"
printf '%s' "$HF" | rssh "umask 077; cat > /root/.hf-token"

step "Chay bootstrap nen tren may GPU (CUDA_ARCH=$CUDA_ARCH)"
rssh "CUDA_ARCH=$CUDA_ARCH nohup /root/remote-bootstrap.sh >/root/logs/bootstrap.out 2>&1 </dev/null & echo started"

step "Cho cac buoc (tien do: /root/logs/bootstrap.log)"
seen=0
while :; do
  out=$(rssh "cat /root/logs/bootstrap.log 2>/dev/null" || true)
  n=$(wc -l <<<"$out")
  (( n > seen )) && { tail -n +$((seen + 1)) <<<"$out"; seen=$n; }
  grep -q '^DONE all' <<<"$out" && break
  grep -q '^FAIL uv' <<<"$out" && die "Cai uv loi, xem /root/logs/step-uv.log"
  sleep 10
done
grep -q '^FAIL' <<<"$out" && echo "Co buoc loi: xem /root/logs/step-<buoc>.log tren may GPU."

BASE="http://$IP:$PUB_PORT"
step "Cho /health qua $BASE (lan dau tai BERT/bge-m3)"
for s in interview extraction cvmatch; do
  printf '%-11s ' $s; ok=0
  for _ in $(seq 1 60); do
    curl -fsS -m 10 "$BASE/$s/health" >/dev/null 2>&1 && { ok=1; break; }
    printf '.'; sleep 10
  done
  [[ $ok -eq 1 ]] && echo " OK" || echo " CHUA LEN (ssh -p $SSH_PORT $G tail -50 /root/logs/<service>.log)"
done

if [[ -z ${NO_AWS_UPDATE:-} ]]; then
  step "Cap nhat URL AI tren AWS va khoi dong lai backend"
  aws "cd $AWS_DIR && ./update-ai-url.sh $BASE/interview $BASE/extraction $BASE/cvmatch >/dev/null && grep -E '^(AI_URL|CV_EXTRACTION_URL|CVMATCH_URL)=' .env"
  aws "for s in interview extraction cvmatch; do printf '%s tu AWS: ' \$s; curl -s -m 10 -o /dev/null -w '%{http_code}\n' $BASE/\$s/health; done"
fi

step "Xong"
cat <<EOF
AI_URL=$BASE/interview
CV_EXTRACTION_URL=$BASE/extraction
CVMATCH_URL=$BASE/cvmatch
Trang thai: ssh -p $SSH_PORT $G /root/ai-services.sh status
EOF
