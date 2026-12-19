import { ApiError } from "../../api/client";

export interface CvUploadError {
  title: string;
  /** Chuyện gì xảy ra, bằng lời người dùng hiểu được. */
  message: string;
  /** Lỗi tạm thời phía hệ thống: gửi lại đúng file này có thể thành công. */
  retry: boolean;
  /** Gợi ý tự nhập CV thay cho trích xuất tự động. */
  manual: boolean;
}

export const CV_UNREADABLE: CvUploadError = {
  title: "Không đọc được chữ trong file",
  message: "File có thể là ảnh scan hoặc bị đặt mật khẩu. Hãy tải bản PDF xuất trực tiếp từ Word, Canva… hoặc file DOCX.",
  retry: false,
  manual: true,
};

/** Đổi lỗi API tải CV thành thông báo cho người dùng; không hiện thông báo kỹ thuật tiếng Anh của máy chủ. */
export function describeCvUploadError(error: unknown): CvUploadError {
  // fetch ném TypeError khi mất mạng hoặc không tới được máy chủ.
  if (error instanceof TypeError) {
    return {
      title: "Không kết nối được máy chủ",
      message: "File chưa được xử lý. Hãy kiểm tra kết nối mạng rồi thử lại.",
      retry: true,
      manual: false,
    };
  }
  // Thông báo nghiệp vụ của máy chủ viết bằng tiếng Việt có dấu; còn lại là thông báo kỹ thuật.
  const status = error instanceof ApiError ? error.status : 0;
  const serverText = error instanceof ApiError && /[À-ỹ]/.test(error.message) ? error.message : null;
  switch (status) {
    case 503:
    case 504:
      return {
        title: "Chưa trích xuất được CV",
        message: "Dịch vụ AI trích xuất không khả dụng, vui lòng thử lại sau.",
        retry: true,
        manual: true,
      };
    case 502:
      return {
        title: serverText ? "Không lưu được file" : "AI chưa đọc được CV này",
        message: serverText ?? "Hãy thử lại. Nếu vẫn lỗi, bạn có thể tải file khác hoặc tự nhập CV.",
        retry: true,
        manual: true,
      };
    case 422:
      return CV_UNREADABLE;
    case 413:
      return {
        title: "CV quá dài",
        message: "Nội dung CV vượt mức hệ thống đọc được. Hãy rút gọn CV rồi tải lại, hoặc tự nhập CV.",
        retry: false,
        manual: true,
      };
    case 400:
      return {
        title: serverText ? "Chưa tải được CV" : "File không dùng được",
        message: serverText ?? "File PDF bị hỏng, bị đặt mật khẩu hoặc dài quá 10 trang. Hãy kiểm tra và tải file khác.",
        retry: false,
        manual: false,
      };
    case 401:
      return {
        title: "Phiên đăng nhập đã hết hạn",
        message: "Hãy đăng nhập lại rồi tải CV lên.",
        retry: false,
        manual: false,
      };
    default:
      return {
        title: "Chưa tải được CV",
        message: serverText ?? "Hệ thống gặp lỗi khi xử lý file. Hãy thử lại sau ít phút.",
        retry: status >= 500,
        manual: false,
      };
  }
}
