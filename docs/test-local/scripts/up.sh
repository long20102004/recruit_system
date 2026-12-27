#!/usr/bin/env bash
# Dựng hệ thống test cô lập (project docker "hltest") từ code ĐANG CÓ trong repo, kể cả phần chưa commit.
# Không dùng .env thật, không đụng volume recruit_system_*; kho file R2 là bản giả lập (s3.py).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); WORK=${WORK:-$HOME/.cache/hirelens-test}
MODELS=${MODELS:-$REPO/ai-service/extraction/merged_model}   # thư mục chứa model-v9-q4_k_m.gguf (không nằm trong git)
[ -f "$MODELS/model-v9-q4_k_m.gguf" ] || { echo "Thiếu $MODELS/model-v9-q4_k_m.gguf"; exit 1; }
mkdir -p "$WORK"/{src,be-test,fe,img1,img2,ui/shot}; cp "$HERE"/*.py "$HERE/cv.pdf" "$WORK/"; cp "$HERE"/ui/* "$WORK/ui/" 2>/dev/null || true
rsync -a --delete --exclude target "$REPO/backend/" "$WORK/be-test/"
rsync -a --delete --exclude node_modules --exclude dist "$REPO/frontend/" "$WORK/fe/"
mkdir -p "$WORK/src/ai-service/extraction" "$WORK/src/ai-service/interview" "$WORK/src/ai-service/matching/kb-builder/out"
cp "$REPO/docker-compose.yml" "$WORK/src/"
rsync -a "$REPO"/ai-service/extraction/{app,kb,main.py} "$WORK/src/ai-service/extraction/"
rsync -a --exclude output "$REPO/ai-service/interview/service" "$WORK/src/ai-service/interview/"
rsync -a "$REPO/ai-service/matching/service" "$WORK/src/ai-service/matching/"
rsync -a "$REPO/ai-service/matching/kb-builder/out/snapshot" "$WORK/src/ai-service/matching/kb-builder/out/"
sed "s#@WORK@#$WORK#g; s#@REPO@#$REPO#g; s#@MODELS@#$MODELS#g" "$HERE/override.yml" > "$WORK/src/override.yml"
cat > "$WORK/src/.env" <<'V'
DB_PASSWORD=hltest
MYSQL_ROOT_PASSWORD=hltestroot
CVMATCH_HMAC_KEY=hltest-hmac-key
R2_ACCOUNT_ID=local
R2_ACCESS_KEY_ID=hltestkey
R2_SECRET_ACCESS_KEY=hltestsecret
R2_PRIVATE_BUCKET=priv
R2_PUBLIC_BUCKET=pub
R2_PUBLIC_BASE_URL=http://minio:9000/pub
COMPOSE_PROJECT_NAME=hltest
MODEL_AUTO_DOWNLOAD=false
V
printf '#!/bin/bash\ncd "%s/src" && exec docker compose -f docker-compose.yml -f override.yml --profile match "$@"\n' "$WORK" > "$WORK/dc.sh"; chmod +x "$WORK/dc.sh"
echo "== đóng gói backend (JDK 17)"
docker run --rm -v "$WORK/be-test":/src -v "$HOME/.m2":/root/.m2 -w /src maven:3.9-eclipse-temurin-17 mvn -o -q -B package -DskipTests
docker run --rm -v "$WORK/be-test":/src -v "$HOME/.m2":/m2 alpine chown -R "$(id -u):$(id -g)" /src /m2
echo "== build frontend"; ln -sfn "$REPO/frontend/node_modules" "$WORK/fe/node_modules"; (cd "$WORK/fe" && npx tsc -b && npx vite build | tail -1)
echo "== image AI"; cp "$HERE/Dockerfile.cvmatch" "$WORK/img1/Dockerfile"; cp "$HERE/Dockerfile.interview" "$WORK/img2/Dockerfile"
docker build -q -t hltest-cvmatch "$WORK/img1"; docker build -q -t hltest-interview "$WORK/img2"
[ -d "$WORK/ui/node_modules/playwright-core" ] || (cd "$WORK/ui" && npm init -y >/dev/null && npm i --silent playwright-core)
"$WORK/dc.sh" up -d --wait --wait-timeout 420 2>&1 | tail -3
for p in 8000 8001 8003; do until curl -sf -m 3 "localhost:$p/health" >/dev/null; do sleep 2; done; done
echo "XONG: http://localhost:5173 · thư mục làm việc $WORK"
