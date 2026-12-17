import account from "./auth-account.jpg";
import candidate from "./auth-candidate.jpg";
import login from "./auth-login.jpg";
import recruiter from "./auth-recruiter.jpg";

/**
 * Ảnh minh hoạ cột trái các màn đăng nhập / đăng ký. Tất cả theo giấy phép CC0 (dùng miễn phí,
 * kể cả thương mại, không bắt buộc ghi nguồn) nên không hiển thị chú thích trên giao diện;
 * tác giả và link gốc giữ ở đây để tra lại. Nguồn tìm qua Openverse.
 */
export type AuthImageKey = "login" | "candidate" | "recruiter" | "account";

export const AUTH_IMAGES: Record<AuthImageKey, { src: string; alt: string; credit: string; source: string }> = {
  login: {
    src: login,
    alt: "Hai lập trình viên cùng xem mã nguồn trên laptop",
    credit: "Christina Morillo · StockSnap (CC0)",
    source: "https://stocksnap.io/photo/developer-discuss-OEIJJX36TI",
  },
  candidate: {
    src: candidate,
    alt: "Ba bạn trẻ làm việc với laptop trên ghế sofa",
    credit: "Christina Morillo · StockSnap (CC0)",
    source: "https://stocksnap.io/photo/woman-developers-FVWLQXWZ1P",
  },
  recruiter: {
    src: recruiter,
    alt: "Nhóm đồng nghiệp họp quanh bàn trong phòng họp",
    credit: "Christina Morillo · StockSnap (CC0)",
    source: "https://stocksnap.io/photo/conferenceroom-meeting-GVUWVKUHZE",
  },
  account: {
    src: account,
    alt: "Laptop đang mở trình soạn mã trên bàn làm việc",
    credit: "rawpixel (CC0)",
    source: "https://www.rawpixel.com/image/5916945/image-background-public-domain-minimal",
  },
};
