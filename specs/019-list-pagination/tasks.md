# Tasks · 019 Phân trang các màn danh sách

Quy ước chung
- Trang mặc định 10 bản ghi (`size=10`), `page` bắt đầu từ 0. Backend dùng `Paging.of(page, size)` (backend/common, size kẹp 1..100) và trả `PageResponse<T>` (`content, pageNumber, pageSize, totalElements, totalPages, last`).
- Tham số mới đều tuỳ chọn; thiếu thì hành vi như cũ. Giá trị `ALL`/rỗng = không lọc.
- Endpoint `/counts` trả `Map<String, Long>` (JSON object), khóa là giá trị tab; luôn có khóa `ALL`. Counts áp cùng bộ lọc từ khoá/công ty như danh sách, KHÔNG áp bộ lọc tab.
- Kiểm tra backend (máy dev là JDK 25, Lombok lỗi; phải chạy trong container JDK 17):
  `cd backend && docker run --rm -v "$PWD":/src -v "$HOME/.m2":/root/.m2 -w /src maven:3.9-eclipse-temurin-17 mvn -q -pl <module> -am test -Dsurefire.failIfNoSpecifiedTests=false -Dtest='<Test>'`
  rồi `docker run --rm -v "$PWD":/src -v "$HOME/.m2":/m2 alpine chown -R $(id -u):$(id -g) /src /m2`.
- Kiểm tra frontend: `cd frontend && npm run build && npx oxlint src`.

## Đợt 1 (song song)

- [x] T1 · FE dùng chung: Pager, hook tải theo trang, API client
  - File được sửa: `frontend/src/components/common/Pager.tsx`, `frontend/src/components/common/index.ts`, `frontend/src/hooks/usePagedQuery.ts` (mới), `frontend/src/api/client.ts`, `frontend/src/styles/hl.css` (chỉ thêm khối cuối file).
  - `Pager`: props `{ data: PageDto<unknown> | null; onPage(page): void; loading?: boolean; scrollTo?: RefObject<HTMLElement | null> }`. Hiện số trang dạng `‹ 1 … 4 5 6 … 12 ›` (tối đa 7 nút), trang hiện tại nổi bật, có "Trang x/y · N mục". `loading` thì khoá mọi nút. Bấm trang: gọi `onPage` rồi cuộn `scrollTo.current` vào đầu khung nhìn (`scrollIntoView({block:"start", behavior:"smooth"})`, trừ khi `prefers-reduced-motion`), không có `scrollTo` thì `window.scrollTo({top:0})`. Ẩn khi `totalPages <= 1`. Giữ tương thích chỗ đang dùng (`onPage`, `data`).
  - `usePagedQuery<T>(fetcher: (page: number) => Promise<PageDto<T>>, deps: unknown[])` → `{ data, loading, page, setPage, reload }`: đổi `deps` thì về trang 0; bỏ kết quả cũ khi có yêu cầu mới hơn (đếm request id); lỗi thì gọi toast của `useToast` và giữ `data` cũ; `loading` true trong lúc gọi, `data` cũ vẫn giữ để hiển thị mờ.
  - CSS: lớp `.list-loading` (opacity .55, pointer-events none, transition) để bọc danh sách khi đang đổi trang.
  - `client.ts` thêm theo hợp đồng ở T2–T3 (chỉ khai báo hàm/kiểu, không sửa màn hình):
    - `adminCompaniesApi.list({ status, q, page, size }) → PageDto<CompanyDto>` gọi `GET /admin/companies`; `adminCompaniesApi.counts({ q }) → Record<string, number>` gọi `GET /admin/companies/counts`.
    - `adminJobsApi.list({ status, companyId, keyword, page, size }) → PageDto<JobDto>` (`GET /admin/jobs`), `.counts({ companyId, keyword })` (`GET /admin/jobs/counts`), `.companyOptions() → {id:number;name:string}[]` (`GET /admin/jobs/company-options`).
    - `jobsApi.mine` nhận thêm `status`, `keyword`; thêm `jobsApi.mineCounts({ keyword })` (`GET /jobs/mine/counts`).
    - `applicationsApi.mine` nhận thêm `status`, `sort: "new" | "old"`; thêm `applicationsApi.mineCounts()` (`GET /applications/mine/counts`).
    - `interviewsApi.questions` nhận thêm `q`, `topic`, `level`; thêm `interviewsApi.questionTopics()` (`GET /interviews/questions/topics`).
  - Nghiệm thu: build + oxlint sạch lỗi; các màn đang dùng `Pager` (DiscoverableCvSearch, RecruiterCandidatesPage, RecruiterInterviewResultsPage, CandidateInterviewPage, CompanyListPage, AdminUsersPage) vẫn biên dịch.

- [x] T2 · BE recruitment-service: admin công ty, admin tin, tin của tôi, đơn của tôi
  - File được sửa: trong `backend/recruitment-service/src/main/java/recruit/demo/` các controller/service/repository liên quan (`AdminCompanyController`, `CompanyService(Impl)`, `CompanyRepository`, `AdminJobController`, `JobService(Impl)`, `JobRepository`, `JobsController`, `ApplicationsController`, `ApplicationService(Impl)`, `JobApplicationRepository`) và test trong `src/test`.
  - `GET /api/admin/companies?status&q&city&industry&page=0&size=10` → `PageResponse<CompanyDto>` (đổi từ List; frontend duy nhất là AdminCompaniesPage, sửa ở T6). Giữ nguyên ý nghĩa `status` hiện tại (kể cả `ALL`) và thứ tự sắp xếp. Truy vấn dùng `Page` + countQuery.
  - `GET /api/admin/companies/counts?q` → `{ALL, PENDING, ACTIVE, REJECTED, LOCKED}` (đếm bằng GROUP BY status, cùng điều kiện `q`; ALL = tổng các trạng thái trên, cùng tập với `status=ALL`).
  - `GET /api/admin/jobs` (đã có page/size): đổi size mặc định về 10; lọc `status` phải khớp cách frontend đang xác định tin "Bị khoá" (đọc `/admin/jobs/locks` và `AdminJobsPage.tsx`: nếu khoá lưu riêng chứ không qua `status=LOCKED` thì lọc server phải dùng cùng nguồn đó). Thêm `GET /api/admin/jobs/counts?companyId&keyword` → `{ALL, PUBLISHED, LOCKED, EXPIRED}` theo cùng định nghĩa. Thêm `GET /api/admin/jobs/company-options` → `[{id, name}]` các công ty có tin, sắp theo tên.
  - `GET /api/jobs/mine?status&keyword&page&size` (keyword khớp title, không phân biệt hoa thường); `GET /api/jobs/mine/counts?keyword` → `{ALL, PUBLISHED, DRAFT, CLOSED, EXPIRED, LOCKED}`.
  - `GET /api/applications/mine?status&sort=new|old&page&size` (sort theo appliedAt, mặc định new); `GET /api/applications/mine/counts` → `{ALL, SUBMITTED, REVIEWING, INTERVIEW, HIRED, REJECTED, WITHDRAWN}`. Đọc `CandidateApplicationsPage.tsx` để tab khớp (nếu một tab gộp nhiều trạng thái, nhận `status` dạng danh sách phân tách dấu phẩy).
  - Bảo mật: giữ nguyên quyền/role hiện có của từng controller; endpoint mới dùng cùng quyền với endpoint danh sách tương ứng.
  - Nghiệm thu: `mvn -pl recruitment-service -am test` (các test hiện có, trừ `ApplicationWorkflowAndSavedJobsTest` vốn đã fail 2 test từ trước) qua; thêm test service cho counts công ty và lọc status của jobs/mine.

- [x] T3 · BE interview-service: lọc ngân hàng câu hỏi
  - File được sửa: trong `backend/interview-service/src/main/java/recruit/demo/` `QuestionBankController`, `QuestionBankService`, `InterviewController`, `InterviewService(Impl)`, `InterviewQuestionRepository` và test.
  - `GET /api/interviews/admin/questions?q&topic&level&review=approved|pending&page=0&size=10` (q khớp nội dung câu hỏi, không phân biệt hoa thường; giữ bỏ câu đã archive, sắp id DESC). `GET /api/interviews/admin/questions/topics` → danh sách topic (distinct, sắp xếp, của câu chưa archive).
  - `GET /api/interviews/questions?q&topic&level&page&size` (endpoint nhà tuyển dụng dùng; `level` so với trường độ khó mà frontend đang so `difficulty === level`, xem `RecruiterInterviewsPage.tsx`); `GET /api/interviews/questions/topics`.
  - Nghiệm thu: `mvn -pl interview-service -am test` qua; thêm test cho lọc.

## Đợt 2 (sau T1; song song, mỗi task một nhóm file)

- [x] T6 · FE AdminCompaniesPage: dùng `adminCompaniesApi.list/counts` + `usePagedQuery`, tab đếm từ `/counts`, tìm kiếm gửi `q` (debounce 300 ms), khung chi tiết chọn từ trang hiện tại, sau duyệt/từ chối/khoá thì `reload` cả danh sách lẫn counts, Pager có `loading` và `scrollTo` về đầu danh sách. File: `pages/admin/AdminCompaniesPage.tsx`, `api/mock/companyMock.ts` (chỉ khi cần).
- [x] T7 · FE AdminJobsPage: `adminJobsApi.list/counts/companyOptions`; tab, công ty, từ khoá lọc ở server; trạng thái khoá vẫn hiển thị như cũ. File: `pages/admin/AdminJobsPage.tsx`, `api/mock/adminMock.ts` (chỉ khi cần).
- [x] T8 · FE ngân hàng câu hỏi: `questionBankApi.list(params)` trả `PageDto` một trang (bỏ vòng lặp tải hết), thêm `topics()`; AdminQuestionBankPage và RecruiterInterviewsPage lọc ở server + Pager. File: `api/questionBank.ts`, `pages/admin/AdminQuestionBankPage.tsx`, `pages/recruiter/RecruiterInterviewsPage.tsx`.
- [x] T9 · FE RBAC (client): AdminMenusPage (phân trang theo nhóm cha trong `topRows`, con đi cùng cha), AdminScreensPage, AdminActionsPage, AdminRolesPage: 10 mục/trang trên danh sách đã lọc, đổi bộ lọc về trang 1, Pager cuộn về đầu. Dùng `PageDto` dựng tại chỗ (helper `paginate` trong `pages/admin/listFilter.ts`). File: 4 trang đó + `listFilter.ts`.
- [x] T10 · FE NotificationsPage: bỏ "Xem thêm", dùng `usePagedQuery` + Pager (size 10); thông báo SSE mới chỉ chèn vào khi đang ở trang 1 (trang khác: hiện nhãn "Có thông báo mới" bấm về trang 1); "Đánh dấu đã đọc tất cả" thì `reload`. File: `pages/NotificationsPage.tsx`.
- [x] T11 · FE RecruiterJobsPage + CandidateApplicationsPage: phân trang server, tab đếm từ `/counts`, keyword/sort ở server. RecruiterJobsPage bỏ gọi `applicationsApi.recruiter({size: MAX})`, dùng `applicantsCount` có sẵn trong JobDto. File: `pages/recruiter/RecruiterJobsPage.tsx`, `pages/candidate/CandidateApplicationsPage.tsx`.

## Review của orchestrator (mỗi task)
- Đọc diff, đúng file được phép; build/lint/test như trên; kiểm tra tay hợp đồng JSON khớp `client.ts`.
- Đạt thì đánh dấu `[x]`; chưa đạt giao lại đúng phiên agent đó kèm lỗi cụ thể.
