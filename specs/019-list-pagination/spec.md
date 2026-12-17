# 019 · Phân trang các màn danh sách

## Bối cảnh
Nhiều màn tải toàn bộ dữ liệu (`size=100`, gọi lần lượt hết các trang, hoặc API trả `List`) rồi lọc/đếm ở frontend.
Khi dữ liệu lớn dần, trang chậm và số liệu sai (chỉ tính trên 100 bản ghi đầu).

## Yêu cầu
1. Các màn danh sách tải theo trang, mặc định **10 bản ghi/trang**; lọc, tìm kiếm, đếm theo tab làm ở backend.
2. Frontend: có trạng thái đang tải (lần đầu: khung "Đang tải…"; đổi trang: giữ dữ liệu cũ, làm mờ, khoá nút phân trang).
3. Bấm sang trang khác thì cuộn về đầu danh sách.
4. Đổi bộ lọc/tab/từ khoá thì quay về trang 1; gõ từ khoá chờ 300 ms mới gọi API.
5. Không phá API cũ đang dùng ở nơi khác: tham số mới đều tuỳ chọn; endpoint đổi kiểu trả về chỉ khi frontend duy nhất dùng nó được sửa cùng.

## Phạm vi
| Màn | Cách làm |
|---|---|
| /admin/companies | Server: `GET /api/admin/companies` phân trang + `/counts` |
| /admin/jobs | Server: đã có page/size; thêm `/counts`, `/company-options` |
| /admin/questions | Server: thêm lọc q/topic/level/review + `/topics` |
| /recruiter/interviews | Server: thêm lọc q/topic/level + `/topics` |
| /recruiter/jobs | Server: `GET /api/jobs/mine` thêm status/keyword + `/counts` |
| /candidate/applications | Server: `GET /api/applications/mine` thêm status/sort + `/counts` |
| /notifications | Server đã phân trang; đổi "Xem thêm" sang Pager |
| /admin/rbac/menus, screens, actions, roles | Client: phân trang trên danh sách đã lọc (dữ liệu cấu hình nhỏ; menu là cây, phân trang theo nhóm cha) |

Ngoài phạm vi: lịch sử nhập CV (ít lô/công ty), mẫu CV, dashboard tổng hợp, trang /jobs công khai.
