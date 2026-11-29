# AN-ALL — Sơ đồ lớp hệ thống – pha phân tích

## Bước 1. Xác định các lớp thực thể cốt lõi và lớp liên kết toàn hệ thống

Tổng hợp từ các chức năng của toàn hệ thống (không vẽ lớp biên/điều khiển và không dùng icon boundary/control), chọn 25 lớp thực thể/liên kết chia theo 4 miền nghiệp vụ và 7 kiểu liệt kê (`<<enumeration>>`):

- **Định danh & phân quyền (`identity-service`):** `User`, `AppRole`, `AppPermission`, lớp liên kết `RolePermission` (ánh xạ từ `@JoinTable(name = "role_permissions")` trong `AppRole.java:27`).
- **Hồ sơ & CV (`recruitment-service`):** `CandidateProfile`, `CvDocument`, `CvData`, `CvTemplate`.
- **Công ty, tin tuyển dụng & ứng tuyển (`recruitment-service`):** `Company`, `RecruiterProfile`, `CompanyFollower`, `Job`, `Skill`, `JobSkill`, `JobApplication`, `ApplicationStatusHistory`, `SavedJob`, `MatchingResult`.
- **Phỏng vấn & chấm điểm (`interview-service`):** `InterviewSession`, `InterviewSessionQuestion`, `InterviewQuestion`, `EvaluationRubric`, `InterviewResponse`, `EvaluationResult`.
- **Thông báo (`notification-service`):** `Notification` (cài đặt bằng `NotificationEntity.java:19`).
- **Kiểu liệt kê (`<<enumeration>>`):** `Role`, `UserStatus`, `CompanyStatus`, `JobStatus`, `ApplicationStatus`, `SessionStatus`, `CvTemplateType`.

## Bước 2. Bổ sung thuộc tính chính và phương thức nghiệp vụ

Mỗi lớp liệt kê các thuộc tính nghiệp vụ chính (không ghi kiểu dữ liệu ở pha phân tích) theo mục 2.3.1 và mã nguồn JPA, kèm các phương thức nghiệp vụ chính được đối chiếu trực tiếp từ tầng `service` và `entity` (ví dụ `User.register()`, `User.login()`, `User.invalidateSessions()`, `CvDocument.uploadNew()`, `CvDocument.confirm()`, `Job.create()`, `Job.isOpenForApplications()`, `JobApplication.apply()`, `JobApplication.updateStatus()`, `InterviewSession.submitAndEvaluate()`, `Notification.markRead()`).

## Bước 3. Xác định quan hệ hợp thành, lớp liên kết, liên kết thường và enum

- **Hợp thành (`composition`):** `CandidateProfile` ◆— `CvDocument` (tối đa 5 CV, bội số chuẩn hóa `1 – n`), `CvDocument` ◆— `CvData` (`1 – n`), `Company` ◆— `Job` (`1 – n`), `Job` ◆— `JobSkill` (`1 – n`), `JobApplication` ◆— `ApplicationStatusHistory` (`1 – n`), `InterviewSession` ◆— `InterviewSessionQuestion` (`1 – n`), `InterviewSessionQuestion` ◆— `InterviewResponse` (`1 – 1`), `InterviewResponse` ◆— `EvaluationResult` (`1 – 1`), `InterviewQuestion` ◆— `EvaluationRubric` (`1 – n`).
- **Lớp liên kết (`association class`):** `JobApplication` (giữa `CandidateProfile` và `Job`, kèm liên kết `cvId` tới `CvDocument`), `MatchingResult` (giữa `CvDocument` và `Job`), `SavedJob` (giữa `CandidateProfile` và `Job`), `CompanyFollower` (giữa `User` và `Company` theo `CompanyFollower.java:27`), `RecruiterProfile` (giữa `User` và `Company`), `RolePermission` (giữa `AppRole` và `AppPermission`). Do khung JSON spec hiện hành chưa có loại connector nét đứt gắn lên đường association, các lớp liên kết được nối bằng hai nhánh association `1 – n` tới hai đầu quan hệ.
- **Liên kết thường & liên kết logic liên dịch vụ:** `User 1 – 1 CandidateProfile`, `Skill 1 – n JobSkill`, `InterviewQuestion 1 – n InterviewSessionQuestion`, `CvTemplate 1 – n CvDocument`, `User 1 – n Notification`, `User n – 1 AppRole`, `InterviewSession n – 1 CandidateProfile`, `InterviewSession n – 1 Job`. Các liên kết xuyên dịch vụ là liên kết logic qua ID, không có khóa ngoại CSDL.
- **Kiểu liệt kê (`<<enumeration>>`):** nối association `n – 1` tới các lớp sử dụng (`User` → `Role`, `UserStatus`; `Company` → `CompanyStatus`; `Job` → `JobStatus`; `JobApplication` → `ApplicationStatus`; `InterviewSession` → `SessionStatus`; `CvTemplate` → `CvTemplateType`).

**Điểm lệch giữa tài liệu và mã nguồn hiện hành:**
1. `UserStatus.java:3` định nghĩa `ACTIVE, INACTIVE, BANNED` (khác với bảng mục 2.3.1 trong `content_ch2.py:317` ghi `ACTIVE, LOCKED`).
2. `CompanyFollower.java:27` dùng `userId` tham chiếu `User` (khác với `M-AN-ALL` mô tả nối `CandidateProfile – Company`).
3. `User.invalidateSessions()` (`User.java:101`) tương ứng với tên `revokeSessions()` trong `content_ch2.py:324`.

Ta được sơ đồ lớp hệ thống pha phân tích:

## Bảng truy vết phần tử

| Phần tử | Loại | Nguồn (`file:dòng`) |
|---|---|---|
| `User` | `class` | `backend/identity-service/src/main/java/recruit/demo/entity/User.java:21` |
| `AppRole` | `class` | `backend/identity-service/src/main/java/recruit/demo/entity/AppRole.java:16` |
| `AppPermission` | `class` | `backend/identity-service/src/main/java/recruit/demo/entity/AppPermission.java:13` |
| `RolePermission` | `class` | `backend/identity-service/src/main/java/recruit/demo/entity/AppRole.java:27` |
| `CandidateProfile` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/CandidateProfile.java:19` |
| `RecruiterProfile` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/RecruiterProfile.java:16` |
| `CvDocument` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/CvDocument.java:18` |
| `CvData` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/CvData.java:13` |
| `CvTemplate` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/cvtemplate/CvTemplate.java:19` |
| `Company` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/Company.java:18` |
| `CompanyFollower` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/CompanyFollower.java:16` |
| `Job` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/Job.java:19` |
| `Skill` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/Skill.java:13` |
| `JobSkill` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/JobSkill.java:15` |
| `JobApplication` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/JobApplication.java:18` |
| `ApplicationStatusHistory` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/ApplicationStatusHistory.java:16` |
| `SavedJob` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/SavedJob.java:16` |
| `MatchingResult` | `class` | `backend/recruitment-service/src/main/java/recruit/demo/entity/MatchingResult.java:19` |
| `InterviewSession` | `class` | `backend/interview-service/src/main/java/recruit/demo/entity/InterviewSession.java:17` |
| `InterviewQuestion` | `class` | `backend/interview-service/src/main/java/recruit/demo/entity/InterviewQuestion.java:17` |
| `InterviewSessionQuestion` | `class` | `backend/interview-service/src/main/java/recruit/demo/entity/InterviewSessionQuestion.java:15` |
| `InterviewResponse` | `class` | `backend/interview-service/src/main/java/recruit/demo/entity/InterviewResponse.java:16` |
| `EvaluationRubric` | `class` | `backend/interview-service/src/main/java/recruit/demo/entity/EvaluationRubric.java:20` |
| `EvaluationResult` | `class` | `backend/interview-service/src/main/java/recruit/demo/entity/EvaluationResult.java:20` |
| `Notification` | `class` | `backend/notification-service/src/main/java/recruit/demo/entity/NotificationEntity.java:19` |
| `Role` | `enumeration` | `backend/common/src/main/java/recruit/demo/enums/Role.java:3` |
| `UserStatus` | `enumeration` | `backend/common/src/main/java/recruit/demo/enums/UserStatus.java:3` |
| `CompanyStatus` | `enumeration` | `backend/recruitment-service/src/main/java/recruit/demo/enums/CompanyStatus.java:3` |
| `JobStatus` | `enumeration` | `backend/recruitment-service/src/main/java/recruit/demo/enums/JobStatus.java:3` |
| `ApplicationStatus` | `enumeration` | `backend/recruitment-service/src/main/java/recruit/demo/enums/ApplicationStatus.java:3` |
| `SessionStatus` | `enumeration` | `backend/interview-service/src/main/java/recruit/demo/enums/SessionStatus.java:3` |
| `CvTemplateType` | `enumeration` | `backend/recruitment-service/src/main/java/recruit/demo/cvtemplate/CvTemplateType.java:3` |

### open_questions

- [cần xác nhận] `UserStatus` trong mã nguồn (`UserStatus.java:3`) gồm `ACTIVE, INACTIVE, BANNED`; trong khi báo cáo mục 2.3.1 (`content_ch2.py:317`) ghi `ACTIVE, LOCKED`. Cần thống nhất cập nhật báo cáo theo mã nguồn hay giữ theo mô tả cũ.
- [cần xác nhận] `CompanyFollower` trong mã nguồn (`CompanyFollower.java:27`) lưu `userId` tham chiếu `User` thay vì `candidate_id` tham chiếu `CandidateProfile` như mô tả trong `content_missing.py` (`M-AN-ALL`) và `content_ch2.py:523`.
- [cần xác nhận] Kết quả dựng Visual Paradigm cho association class: giữ hai đường association tới lớp liên kết như `TT.json` hay chuyển thủ công thành connector nét đứt nối vào đường quan hệ `n–n` trên VP?
