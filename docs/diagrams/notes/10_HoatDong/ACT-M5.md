> **Lỗi thời (2026-12-03):** biểu đồ đã vẽ lại theo làn tác nhân (Candidate/HR/System) theo mẫu `template.pdf`; bảng đối chiếu dưới đây mô tả bản cũ theo lớp code. Spec hiện hành: `specs/10_HoatDong/ACT-M5.json` (trường `src` của từng node).

# ACT-M5 — Biểu đồ hoạt động: Đăng tin tuyển dụng

**Bước 1.** Xác định 4 làn (swimlane) cho chức năng đăng tin tuyển dụng: `Nhà tuyển dụng`, `RecruiterJobEditorPage.tsx`, `JobsController / JobServiceImpl`, và `cvmatch-ai`.

**Bước 2.** Xác định các hoạt động trong từng làn:
- **Nhà tuyển dụng:** bắt đầu, mở biểu mẫu nhập thông tin tin tuyển dụng, chọn Lưu nháp hoặc Đăng tin.
- **RecruiterJobEditorPage.tsx:** `submit(status)` kiểm tra trường bắt buộc (tiêu đề; khi đăng cần mô tả, yêu cầu, ít nhất 1 kỹ năng bắt buộc); nếu thiếu thì `toast()` báo lỗi và quay lại form; nếu hợp lệ thì gọi `jobsApi.create()` / `updateStatus()`, nhận kết quả thì `toast()` và chuyển hướng `/recruiter/jobs`.
- **JobsController / JobServiceImpl:** tiếp nhận `create()` / `updateStatus()`, kiểm tra `ensureCompanyActiveForPublish()` nếu `status == PUBLISHED`; nếu công ty chưa ở trạng thái `ACTIVE` thì ném `ApiException(BAD_REQUEST)`; ngược lại gọi `jobRepository.save(job)`, `attachSkills()`, phát sự kiện `CvMatchEvents.JobChanged` và tách luồng sau commit.
- **cvmatch-ai:** sau khi giao dịch commit, `CvMatchSyncListener.onJobChanged()` chạy bất đồng bộ gọi `CvMatchSync.syncJob()` gửi JD sang `cvmatch-ai` (`postJd()` / `patchJdStatus()`).

Ta được biểu đồ hoạt động đăng tin tuyển dụng:

## Bảng truy vết

| Phần tử | Nguồn (`file:dòng`) |
|---|---|
| `RecruiterJobEditorPage.tsx` (`submit`) | `frontend/src/pages/recruiter/RecruiterJobEditorPage.tsx:146-199` |
| `jobsApi.create()` / `updateStatus()` | `frontend/src/api/client.ts:317-332` |
| `JobsController.create()` / `updateStatus()` | `backend/recruitment-service/src/main/java/recruit/demo/controller/JobsController.java:83-106` |
| `JobServiceImpl.create()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:129-169` |
| `JobServiceImpl.updateStatus()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:249-270` |
| `ensureCompanyActiveForPublish()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:390-395` |
| `CvMatchSyncListener.onJobChanged()` | `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchSyncListener.java:34-41` |
| `CvMatchSync.syncJob()` | `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchSync.java:176-217` |

### Câu hỏi mở
- `[cần xác nhận]` Đích điều hướng khi token hết hạn hoặc thiếu quyền `job:create`/`job:update` (`RequireAuth` chuyển về `/login` hoặc trang chủ theo vai trò).
