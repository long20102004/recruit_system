/**
 * Trạng thái đang chờ API dùng chung: vòng xoay + nhãn.
 * - inline: trong luồng nội dung (mặc định)
 * - block: khung giống EmptyNote, dùng chỗ danh sách/bảng chưa có dữ liệu
 * - page: giữa màn hình, dùng khi cả trang đang chờ (xác thực, chuyển hướng)
 */
export function Loading({ label = "Đang tải…", variant = "inline" }: { label?: string; variant?: "inline" | "block" | "page" }) {
  return (
    <div className={`loading loading-${variant}`} role="status" aria-live="polite">
      <span className="loading-spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
