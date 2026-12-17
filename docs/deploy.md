# Deploy HireLens (backend AWS + frontend Vercel)

Quy trình đã dùng thật ngày 2026-12-17. Làm theo đúng thứ tự: backend trước, frontend sau, vì frontend mới thường gọi endpoint mới của backend.

## 1. Kiến trúc đang chạy

| Phần | Ở đâu | Lấy mã từ |
|---|---|---|
| Frontend | Vercel, dự án `hirelens` (tài khoản `hocnguyen1102work-4736s-projects`). Tên miền `https://hirelens.dpdns.org`, `www.hirelens.dpdns.org`, dự phòng `https://hirelens-roan.vercel.app` | Fork `Hocnv0204/recruit_system`, nhánh `develop`, thư mục gốc `frontend`, lệnh `npm run build`, đầu ra `dist` |
| Backend | VPS AWS `ubuntu@16.179.253.32`, thư mục `~/recruit_system`, docker compose (`docker-compose.yml` + `docker-compose.override.yml`) | Kho gốc `long20102004/recruit_system`, nhánh `develop` |
| API công khai | `https://api.hirelens.dpdns.org` → Caddy trên VPS → `api-gateway:8080` | |
| DNS | DigitalPlat: bản ghi gốc/`www` trỏ Vercel, bản ghi `api` trỏ `16.179.253.32` | |

- Frontend gọi API qua biến môi trường Vercel `VITE_API_URL=https://api.hirelens.dpdns.org/api` (kèm client ID đăng nhập Google). Biến này đặt trong Vercel, không nằm trong repo.
- `frontend/vercel.json` rewrite mọi đường dẫn về `index.html` để tải lại trang con không bị 404. **Không được làm mất file này** khi merge.
- Vercel chỉ nối được với fork (anh là contributor ở kho gốc), nên frontend phải qua bước đồng bộ fork.

## 2. Chuẩn bị

- SSH vào VPS bằng key: `ssh ubuntu@16.179.253.32` phải vào được không hỏi mật khẩu.
- Quyền push nhánh `develop` ở kho gốc và ở fork.
- Kiểm tra trước ở máy local:
  - Frontend: `cd frontend && npm run build && npx oxlint src` (không có lỗi).
  - Backend: máy dev là JDK 25 nên Lombok lỗi; chạy test trong container JDK 17, rồi trả quyền thư mục:
    ```bash
    cd backend
    docker run --rm -v "$PWD":/src -v "$HOME/.m2":/root/.m2 -w /src maven:3.9-eclipse-temurin-17 \
      mvn -q -pl <module> -am test
    docker run --rm -v "$PWD":/src -v "$HOME/.m2":/m2 alpine chown -R $(id -u):$(id -g) /src /m2
    ```
- Xem có migration Flyway mới không (`backend/*/src/main/resources/db/migration/`). Có thì **sao lưu DB trước** (mục 5).

## 3. Backend (AWS)

### 3.1 Đưa mã lên nhánh `develop` của kho gốc

Code thường nằm ở nhánh cá nhân (vd `dev_hocnv`). Nếu nhánh đó chứa đủ mọi commit của `develop` thì đẩy fast-forward, không cần commit merge:

```bash
git fetch origin
git merge-base --is-ancestor origin/develop origin/dev_hocnv && echo "fast-forward OK"
git push origin origin/dev_hocnv:refs/heads/develop
```

Không in ra "fast-forward OK" nghĩa là `develop` có commit mới: merge `develop` vào nhánh cá nhân trước (hoặc mở PR), không force push.

### 3.2 Kéo mã và build lại trên VPS

Chỉ build lại service có thay đổi (xem `git diff --stat <commit cũ> <commit mới> -- backend`). Tên service trong compose: `identity-service`, `recruitment-service`, `interview-service`, `notification-service`, `api-gateway`.

```bash
ssh ubuntu@16.179.253.32
cd ~/recruit_system
git pull --ff-only origin develop          # dừng lại nếu báo không fast-forward được
git log --oneline -1
(echo "=== deploy $(date -Is) $(git rev-parse --short HEAD) <service>"; \
 docker compose up -d --build recruitment-service interview-service 2>&1) | tee -a ~/deploy.log
```

- Thư mục trên VPS có file chưa theo dõi (`ai_url_webhook.py`, `update-ai-url.sh`, `docker-compose.override.yml.bak`): **không xoá**, không `git clean`.
- Sửa `backend/common` thì build lại mọi service Java dùng nó.
- Build mất vài phút; service đang chạy chỉ ngừng lúc container được thay.

### 3.3 Kiểm tra

```bash
# chờ tới khi hết "health: starting"
ssh ubuntu@16.179.253.32 'docker ps --format "{{.Names}} {{.Status}}" | grep -E "service|gateway"'
curl -s https://api.hirelens.dpdns.org/health          # {"service":"api-gateway","status":"ok"}
curl -s -o /dev/null -w "%{http_code}\n" "https://api.hirelens.dpdns.org/api/jobs?size=10"
```

Khoảng 1 phút đầu sau khi restart, API có thể trả 500/503 do service chưa sẵn sàng. Chỉ coi là lỗi nếu vẫn còn sau khi container báo `healthy`; khi đó xem log: `docker compose logs --tail=100 recruitment-service`.

## 4. Frontend (Vercel)

Vercel tự build khi nhánh `develop` của fork có commit mới. Fork có commit riêng (infra, `vercel.json`) không có ở kho gốc, nên **merge** kho gốc vào fork, không push đè.

Cách đã dùng (làm trong worktree tạm để không đụng thư mục làm việc đang có thay đổi):

```bash
REPO=$(pwd)                                   # gốc repo local
W=/tmp/fork-wt
git fetch origin
git fetch https://github.com/Hocnv0204/recruit_system.git develop:refs/remotes/fork/develop
git worktree add -b fork-develop-merge "$W" fork/develop
cd "$W"
git merge --no-edit origin/develop            # có xung đột thì giải quyết, giữ frontend/vercel.json
test -f frontend/vercel.json && echo "vercel.json OK"
ln -s "$REPO/frontend/node_modules" frontend/node_modules
(cd frontend && npm run build)                # phải "✓ built"
rm frontend/node_modules
git push https://Hocnv0204@github.com/Hocnv0204/recruit_system.git fork-develop-merge:develop
cd "$REPO"
git worktree remove --force "$W"; git branch -D fork-develop-merge; git update-ref -d refs/remotes/fork/develop
```

Cách thay thế: trên GitHub, mở fork → **Sync fork** (chỉ dùng được khi không xung đột).

### Kiểm tra bản mới đã lên

Mỗi bản build có tên file JS khác. So tên file trước/sau, rồi tìm một chuỗi chỉ có ở bản mới:

```bash
curl -s https://hirelens.dpdns.org/ | grep -oE '/assets/index-[^"]+\.js' | head -1
curl -s "https://hirelens.dpdns.org/assets/index-XXXX.js" | grep -c "<chuỗi mới>"
for p in /login /jobs/1 /admin/companies; do curl -s -o /dev/null -w "$p %{http_code}\n" "https://hirelens.dpdns.org$p"; done
```

Vercel thường xong sau 1–3 phút. Không thấy bản mới thì xem tab Deployments trong dự án `hirelens` trên Vercel.

## 5. Sao lưu và khôi phục

Sao lưu bảng/CSDL trước khi chạy migration hay sửa dữ liệu (thay `recruitment-db` bằng DB cần):

```bash
ssh ubuntu@16.179.253.32 'mkdir -p ~/backups && f=~/backups/recruitment-$(date +%Y%m%d-%H%M%S).sql && \
  docker exec recruit_system-recruitment-db-1 sh -c '"'"'mysqldump -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" \
  --single-transaction --no-tablespaces --default-character-set=utf8mb4 "$MYSQL_DATABASE" 2>/dev/null'"'"' > $f && ls -la $f'
```

Khôi phục: `docker exec -i recruit_system-recruitment-db-1 sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE"' < <file.sql>`.

Quay lui backend về bản trước:

```bash
cd ~/recruit_system
git log --oneline -5                          # tìm commit đang chạy ổn trước đó
git checkout <commit>                         # tạm thời; xong thì quay về develop
docker compose up -d --build <service>
```

Quay lui frontend: Vercel → Deployments → chọn bản trước → **Promote to Production**.

## 6. Lưu ý

- Đổi kiểu trả về của API (vd danh sách → phân trang) thì deploy backend và frontend cùng đợt, backend trước.
- URL module AI trên máy GPU thuê thay đổi mỗi lần thuê: cập nhật bằng `~/update-ai-url.sh` trên VPS (xem `docs/GPU_REMOTE_HOSTING.md`, `infra/gpu-remote/CKEY-SETUP.md`).
- Bảo mật: cổng 22 (SSH), 5433 (DB matching), 8080 (gateway) và 9001 (webhook AI) đang mở cho mọi địa chỉ. Khi dùng lâu dài nên chỉ mở 80/443 và giới hạn các cổng còn lại theo IP.
- Không đưa token, mật khẩu, `.env` vào tài liệu hay commit.
