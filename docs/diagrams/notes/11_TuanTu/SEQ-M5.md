# SEQ-M5 — Biểu đồ tuần tự: Nhà tuyển dụng đăng tin tuyển dụng

**Bước 1.** Xác định 7 lifeline từ trái sang phải (gồm tác nhân và các lớp có stereotype `boundary` / `control` / `entity`):
- `Nhà tuyển dụng` (`actor`)
- `:RecruiterJobEditorPage.tsx` (`boundary`)
- `:jobsApi` (`control`, thuộc `client.ts`)
- `:JobsController` (`control`)
- `:JobServiceImpl` (`control`)
- `:Job` (`entity`, đại diện cho thực thể `Job` và thao tác lưu qua `JobRepository`)
- `:CvMatchSync` (`control`, đại diện cho đồng bộ sau commit sang `cvmatch-ai`)

**Bước 2. Kịch bản V3:**
1–4. Nhà tuyển dụng nhập thông tin và bấm Đăng tin; `RecruiterJobEditorPage.tsx` chạy `submit("PUBLISHED")` rồi gọi `jobsApi.create(payload)`.
5–8. `jobsApi` gửi `POST /api/jobs` tới `JobsController.create(request)` → `JobServiceImpl.create()` kiểm tra `ensureCompanyActiveForPublish()`.
9–15. `JobServiceImpl` khởi tạo và lưu `Job` qua `jobRepository.save(job)`, trả `JobResponse` ngược về `JobsController` → `jobsApi` → `RecruiterJobEditorPage.tsx` hiển thị thông báo thành công cho nhà tuyển dụng.
16–18. Sau khi giao dịch commit, sự kiện `CvMatchEvents.JobChanged(jobId)` kích hoạt `CvMatchSync.syncJob(jobId)` gửi JD sang `cvmatch-ai` (`postJd()`) và cập nhật trạng thái `SYNCED`.

Ta được biểu đồ tuần tự đăng tin tuyển dụng:

## Bảng truy vết

| Phần tử | Nguồn (`file:dòng`) |
|---|---|
| `:RecruiterJobEditorPage.tsx` | `frontend/src/pages/recruiter/RecruiterJobEditorPage.tsx:38, 146-199` |
| `:jobsApi` | `frontend/src/api/client.ts:302, 317-318` |
| `:JobsController` | `backend/recruitment-service/src/main/java/recruit/demo/controller/JobsController.java:19, 83-85` |
| `:JobServiceImpl` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:34, 129-169, 390` |
| `:Job` | `backend/recruitment-service/src/main/java/recruit/demo/entity/Job.java:19` |
| `:CvMatchSync` | `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchSync.java:33, 176-217` |

### Câu hỏi mở
- `[cần xác nhận]` Có cần tách riêng lifeline `:JobRepository` và `:cvmatch-ai` thành biểu đồ phụ khi vượt giới hạn 7 lifeline trên một trang A4 không?
