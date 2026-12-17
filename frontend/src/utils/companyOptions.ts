/** Lựa chọn dùng chung cho form đăng ký và hồ sơ công ty. */
export const INDUSTRIES = ["Fintech", "Thương mại điện tử", "Outsourcing", "Phần mềm doanh nghiệp", "Ngân hàng số"];
export const COMPANY_SIZES = ["Dưới 50", "50 – 100", "100 – 300", "300 – 500 nhân viên", "Trên 500 nhân viên"];
export const COMPANY_TYPES = ["Product", "Outsourcing", "Agency"];

/** Danh sách lựa chọn kèm giá trị đang lưu nếu nó nằm ngoài danh sách cố định (dữ liệu cũ/seed), để ô chọn không hiện trống. */
export function withCurrent(options: readonly string[], current: string | null | undefined): string[] {
  const v = (current ?? "").trim();
  return v && !options.includes(v) ? [v, ...options] : [...options];
}

export const EMPTY_COMPANY_INFO = {
  companyName: "", phone: "", businessModel: "IN_HOUSE" as const, companySize: "", industry: "", website: "", description: "", termsAccepted: false,
};

export type BusinessModel = "IN_HOUSE" | "AGENCY";
export const BUSINESS_MODELS: { value: BusinessModel; title: string; hint: string }[] = [
  { value: "IN_HOUSE", title: "Doanh nghiệp tuyển dụng nội bộ", hint: "HR hoặc phòng tuyển dụng tuyển người cho chính công ty." },
  { value: "AGENCY", title: "Công ty headhunt / dịch vụ tuyển dụng", hint: "Cung cấp, giới thiệu ứng viên cho công ty khách hàng." },
];
