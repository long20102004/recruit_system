import type { UserDto } from "../api/client";
import { hasPermission } from "./permissions";

/** Màn hình của từng khu theo thứ tự menu; trang đầu là màn đầu tiên được xem. */
const HOME_SCREENS: Record<UserDto["accountType"], [string, string][]> = {
  CANDIDATE: [["CAN_HOME", "/candidate"], ["CAN_MATCHING", "/candidate/matching"], ["CAN_CV", "/candidate/cvs"],
    ["CAN_APPLICATIONS", "/candidate/applications"], ["CAN_INTERVIEW", "/candidate/interview"]],
  COMPANY: [["COM_HOME", "/recruiter"], ["COM_JOBS", "/recruiter/jobs"], ["COM_APPLICATIONS", "/recruiter/candidates"],
    ["COM_MATCHING", "/recruiter/matching"], ["COM_INTERVIEW_RESULTS", "/recruiter/interview-results"],
    ["COM_QUESTIONS", "/recruiter/interviews"], ["COM_CV_SEARCH", "/recruiter/cv-search"],
    ["COM_COMPANY", "/recruiter/company"], ["COM_MEMBERS", "/recruiter/team"], ["COM_ROLES", "/recruiter/roles"]],
  SYSTEM: [["SYS_HOME", "/admin"], ["SYS_COMPANIES", "/admin/companies"], ["SYS_JOBS", "/admin/jobs"],
    ["SYS_USERS", "/admin/users"], ["SYS_QUESTIONS", "/admin/questions"], ["SYS_CV_TEMPLATES", "/admin/cv-templates"]],
};

const INVITATIONS = "/invitations";

/** Trang đầu tiên sau đăng nhập, theo khu và quyền của user (specs/012). */
export function accountPath(user: UserDto): string {
  if (user.roleChosen === false) return "/choose-role";
  const screens = HOME_SCREENS[user.accountType];
  const first = screens.find(([code]) => hasPermission(user, `${code}:VIEW`));
  if (first) return first[1];
  // Tài khoản công ty không thuộc công ty nào (đã rời hoặc bị gỡ).
  return user.accountType === "COMPANY" && user.companyId == null ? INVITATIONS : screens[0][1];
}

/** Chỉ nhận đường dẫn nội bộ ("/..."), chặn "//host" và "/\host" để không bị chuyển hướng ra trang ngoài. */
function safeRedirect(raw: string | null | undefined): string | null {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return null;
  return raw;
}

/** Trang đăng nhập kèm đường dẫn cần quay lại sau khi đăng nhập. */
export function loginPath(redirect: string): string {
  return `/login?redirect=${encodeURIComponent(redirect)}`;
}

/** Sau đăng nhập: chưa chọn vai trò thì chọn trước, có ?redirect hợp lệ thì quay lại đó, không thì về trang theo quyền. */
export function afterLoginPath(user: UserDto, redirect: string | null | undefined): string {
  // Trả lời lời mời thay cho bước chọn loại tài khoản.
  if (redirect === INVITATIONS) return INVITATIONS;
  if (user.roleChosen === false) return "/choose-role";
  return safeRedirect(redirect) ?? accountPath(user);
}
