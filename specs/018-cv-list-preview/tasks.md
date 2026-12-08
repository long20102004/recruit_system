# Tasks: 018-cv-list-preview

## Hợp đồng API (backend và frontend dùng chung)

- `GET /cvs/documents/{id}/preview`, quyền `CAN_CV:VIEW`. Trả `BaseResponse<CvPreviewDto>`, với `CvPreviewDto = { url: string, expiresAt: string, pageCount: number }`. `url` là link ký tạm PNG, inline.
  - Trả 404 khi CV không có PDF nguồn: DOCX, form chưa sinh PDF, hoặc file cũ chưa lên R2.
- `GET /cvs/documents/{id}/file?inline=true`: như cũ nhưng link mở inline. Mặc định `inline=false`, không đổi hành vi cũ.

## Backend (`backend/recruitment-service`)

- [x] T001 Migration `V23__cv_document_preview.sql`: thêm vào `cv_documents` các cột `preview_key VARCHAR(512) NULL`, `preview_source_key VARCHAR(512) NULL`, `preview_page_count INT NULL`. Thêm field tương ứng trong entity `CvDocument`.
- [x] T002 `ObjectKeys.cvPreviewPng(candidateId, cvId)` → `cvs/{c}/{cv}/preview-{uuid}.png`. `HtmlPdfRenderer`: thêm hàm render trang 1 với DPI tùy chọn (thumbnail dùng 60 DPI) và hàm đếm trang; hàm cũ giữ nguyên hành vi.
- [x] T003 `CvServiceImpl.preview(cvId)`:
  1. Nguồn = `FILE_URL` nếu là object key và đuôi `.pdf`; không thì `generatedPdfKey` (object key); không có nguồn thì 404.
  2. Nếu `preview_source_key` bằng nguồn và đã có `preview_key` thì presign và trả luôn.
  3. Nếu chưa: tải PDF, render PNG, `putPrivate`, cập nhật 3 cột, xóa PNG cũ (quietly), rồi presign (inline, tên `cv-preview.png`).
  4. PDF hỏng: 404 với thông báo tiếng Việt, ghi log warn.
  5. `delete(cvId)` xóa thêm `preview_key`.
  6. Endpoint mới trong `CvController`. `file(id, inline)` nhận thêm tham số `inline`.
- [x] T004 Test đơn vị cho `preview`: tạo mới; dùng lại khi nguồn không đổi; tạo lại khi nguồn đổi; 404 khi không có nguồn hoặc nguồn là DOCX; xóa CV xóa ảnh. Chạy `mvn -q -pl recruitment-service test` (hoặc chỉ các test liên quan).

## Frontend (`frontend`)

- [x] T005 `api/client.ts`:
  - `CvPreviewDto`;
  - `cvsApi.preview(id)` (`apiData`);
  - `cvsApi.fileLink(id, inline)` trả `FileLinkDto`.
- [x] T006 Component mới `components/CvPreviewThumb.tsx` cho 5 trạng thái trong spec:
  - ảnh `object-fit: cover; object-position: top`, cao 210px, đặt trong khung giấy có bóng nhẹ như canvas;
  - ảnh là `<button>` có `aria-label`;
  - lỗi `img onError` (link hết hạn) → gọi lại preview 1 lần.
- [x] T007 Modal xem toàn bộ (trong `CandidateCvListPage.tsx` hoặc component riêng):
  - `<iframe>` src = link inline;
  - đầu modal có "Tải file" (`cvsApi.download`), "Mở trong tab mới" (`<a target=_blank rel=noopener>`) và "Đóng";
  - Esc hoặc bấm nền thì đóng;
  - dùng class `scrim` và `modal` sẵn có.
- [x] T008 `CandidateCvListPage.tsx`:
  - thay khối xám bằng `CvPreviewThumb`;
  - "Tạo PDF từ mẫu" gọi `cvsApi.generatePdf`, rồi tải lại danh sách và ảnh.
  - Chạy `npm run build` (gồm tsc) và lint nếu có.
