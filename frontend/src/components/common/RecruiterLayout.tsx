import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { notificationsApi, type MenuDto } from "../../api/client";
import { useMenus } from "../../hooks/useMenus";
import { useNotificationStream } from "../../hooks/useNotificationStream";
import { Brand } from "./Brand";
import { NavIcon } from "./NavIcon";
import { useAuth } from "../../context/AuthContext";
import { initials } from "../../utils/format";
import type { PermissionRequirement } from "../../utils/permissions";

/** Khung trang nhà tuyển dụng (design canvas: SideNav + app-main). */
export type RecruiterNavKey =
  | "home" | "jobs" | "candidates" | "matching" | "cvImport" | "interviews" | "users" | "notifications"
  // Màn dùng dữ liệu mẫu (src/api/mock), chờ nối API.
  | "interviewResults" | "cvSearch" | "company" | "team" | "companyRoles"
  | "adminHome" | "companies" | "adminJobs" | "templates" | "questions" | "roles" | "menus" | "screens" | "actions";

type Entry = { group: string } | { key: RecruiterNavKey; label: string; to: string; perm: PermissionRequirement };

/** Mục menu kèm quyền cần có; mục không đủ quyền bị ẩn (specs/012). */
const ENTRIES: Entry[] = [
  { key: "home", label: "Tổng quan", to: "/recruiter", perm: "COM_HOME:VIEW" },
  { group: "Tuyển dụng" },
  { key: "jobs", label: "Tin tuyển dụng", to: "/recruiter/jobs", perm: "COM_JOBS:VIEW" },
  { key: "candidates", label: "Đơn ứng tuyển", to: "/recruiter/candidates", perm: "COM_APPLICATIONS:VIEW" },
  { key: "matching", label: "Xếp hạng matching", to: "/recruiter/matching", perm: "COM_MATCHING:VIEW" },
  { key: "cvImport", label: "Nhập CV hàng loạt", to: "/recruiter/cv-imports", perm: "COM_CV_IMPORT:VIEW" },
  { key: "interviewResults", label: "Kết quả phỏng vấn", to: "/recruiter/interview-results", perm: "COM_INTERVIEW_RESULTS:VIEW" },
  { key: "interviews", label: "Ngân hàng câu hỏi", to: "/recruiter/interviews", perm: "COM_QUESTIONS:VIEW" },
  { key: "cvSearch", label: "Tìm & lưu CV", to: "/recruiter/cv-search", perm: "COM_CV_SEARCH:VIEW" },
  { group: "Công ty" },
  { key: "company", label: "Hồ sơ công ty", to: "/recruiter/company", perm: "COM_COMPANY:VIEW" },
  { key: "team", label: "Thành viên", to: "/recruiter/team", perm: "COM_MEMBERS:VIEW" },
  { key: "companyRoles", label: "Vai trò & phân quyền", to: "/recruiter/roles", perm: "COM_ROLES:VIEW" },
];

/** Menu khu quản trị (design canvas SideNav area="admin"). */
const ADMIN_ENTRIES: Entry[] = [
  { key: "adminHome", label: "Tổng quan", to: "/admin", perm: "SYS_HOME:VIEW" },
  { key: "companies", label: "Duyệt công ty", to: "/admin/companies", perm: "SYS_COMPANIES:VIEW" },
  { key: "adminJobs", label: "Tin tuyển dụng", to: "/admin/jobs", perm: "SYS_JOBS:VIEW" },
  { key: "questions", label: "Ngân hàng câu hỏi", to: "/admin/questions", perm: "SYS_QUESTIONS:VIEW" },
  { key: "templates", label: "Mẫu CV", to: "/admin/cv-templates", perm: "SYS_CV_TEMPLATES:VIEW" },
  { group: "Phân quyền" },
  { key: "users", label: "Người dùng", to: "/admin/users", perm: "SYS_USERS:VIEW" },
  { key: "roles", label: "Vai trò & ma trận", to: "/admin/roles", perm: "SYS_ROLES:VIEW" },
  { key: "menus", label: "Menu", to: "/admin/rbac/menus", perm: "SYS_MENUS:VIEW" },
  { key: "screens", label: "Màn hình", to: "/admin/rbac/screens", perm: "SYS_SCREENS:VIEW" },
  { key: "actions", label: "Hành động", to: "/admin/rbac/actions", perm: "SYS_ACTIONS:VIEW" },
];

type NavEntry = { group: string } | { id: string; icon: string; label: string; to: string };

/** Menu tĩnh dự phòng khi chưa tải được menu từ API: bỏ mục không đủ quyền và nhóm rỗng. */
function staticEntries(entries: Entry[], can: (p: PermissionRequirement) => boolean): NavEntry[] {
  const out: NavEntry[] = [];
  for (const e of entries) {
    if ("group" in e) out.push(e);
    else if (can(e.perm)) out.push({ id: e.key, icon: e.key === "companyRoles" ? "roles" : e.key, label: e.label, to: e.to });
  }
  return out.filter((e, i) => !("group" in e) || (i + 1 < out.length && !("group" in out[i + 1])));
}

/** Nhóm "Khác" (thông báo, việc làm công khai) đã có sẵn ở cuối thanh bên. */
const BUILT_IN_PATHS = ["/notifications", "/jobs"];

function menuEntries(menus: MenuDto[]): NavEntry[] {
  const items = menus.filter((m) => m.path != null && !BUILT_IN_PATHS.includes(m.path));
  const toEntry = (m: MenuDto): NavEntry => ({ id: m.code, icon: m.icon ?? "home", label: m.name, to: m.path ?? "/" });
  return menus.filter((m) => m.parentId == null).flatMap((m) => {
    if (m.path != null) return items.includes(m) ? [toEntry(m)] : [];
    const children = items.filter((x) => x.parentId === m.id);
    return children.length ? [{ group: m.name }, ...children.map(toEntry)] : [];
  });
}

/** Mục đang mở: đường dẫn khớp dài nhất. */
function activePath(entries: NavEntry[], pathname: string): string | null {
  let best: string | null = null;
  for (const e of entries) {
    if ("group" in e) continue;
    const hit = pathname === e.to || pathname.startsWith(`${e.to}/`);
    if (hit && (best == null || e.to.length > best.length)) best = e.to;
  }
  return best;
}

export function RecruiterLayout({ active, children }: { active: RecruiterNavKey; children: ReactNode }) {
  const { user, logout, can } = useAuth();
  const navigate = useNavigate();
  const admin = user?.accountType === "SYSTEM";
  const { pathname } = useLocation();
  const menus = useMenus();
  const entries = menus ? menuEntries(menus) : staticEntries(admin ? ADMIN_ENTRIES : ENTRIES, can);
  const current = activePath(entries, pathname);
  const [unread, setUnread] = useState(0);
  const streamEnabled = !!user;

  useEffect(() => {
    if (!streamEnabled) return;
    let activeFetch = true;
    notificationsApi
      .unreadCount()
      .then((r) => {
        if (activeFetch) setUnread(r.count);
      })
      .catch(() => {
        if (activeFetch) setUnread(0);
      });
    return () => {
      activeFetch = false;
    };
  }, [streamEnabled]);

  useNotificationStream({
    enabled: streamEnabled,
    onUnread: setUnread,
  });

  const displayUnread = streamEnabled ? unread : 0;

  return (
    <div className="app">
      <div className="app-side">
        <aside className="sidenav">
          <Brand to={admin ? "/admin" : "/recruiter"} />
          <p className="sidenav-area"><span className="sn-label">{admin ? "Quản trị hệ thống" : "Nhà tuyển dụng"}</span></p>
          <nav aria-label="Điều hướng" style={{ display: "flex", flexDirection: "column", gap: 2 }}>
            {entries.map((e) =>
              "group" in e ? (
                <p key={e.group} className="sidenav-group"><span className="sn-label">{e.group}</span></p>
              ) : (
                <Link key={e.id} to={e.to} className={e.to === current ? "item on" : "item"} title={e.label}
                  aria-current={e.to === current ? "page" : undefined}>
                  <NavIcon name={e.icon} />
                  <span className="sn-label">{e.label}</span>
                </Link>
              )
            )}
            <p className="sidenav-group"><span className="sn-label">Khác</span></p>
            <Link
              to="/notifications"
              className={active === "notifications" ? "item on" : "item"}
              title={displayUnread > 0 ? `Thông báo (${displayUnread} chưa đọc)` : "Thông báo"}
              aria-label={displayUnread > 0 ? `Thông báo, ${displayUnread} chưa đọc` : "Thông báo"}
              aria-current={active === "notifications" ? "page" : undefined}
            >
              <span style={{ position: "relative", display: "inline-flex", flex: "none" }}>
                <NavIcon name="notifications" />
                {displayUnread > 0 ? (
                  <span
                    aria-hidden="true"
                    style={{
                      position: "absolute",
                      top: -5,
                      right: -7,
                      minWidth: 16,
                      height: 16,
                      padding: "0 4px",
                      borderRadius: 8,
                      background: "var(--brand)",
                      color: "#fbf8f3",
                      fontSize: 10.5,
                      fontWeight: 700,
                      display: "grid",
                      placeItems: "center",
                      lineHeight: 1,
                    }}
                  >
                    {displayUnread > 99 ? "99+" : displayUnread}
                  </span>
                ) : null}
              </span>
              <span className="sn-label">Thông báo</span>
            </Link>
            <Link to="/jobs" className="item" title="Việc làm công khai">
              <NavIcon name="publicJobs" />
              <span className="sn-label">Việc làm công khai</span>
            </Link>
          </nav>
          <div className="sidenav-user">
            <span className="avatar">{initials(user?.fullName)}</span>
            <div className="sn-label" style={{ minWidth: 0, flex: 1 }}>
              <p style={{ fontSize: 13.5, fontWeight: 600, color: "#fbf8f3" }}>{user?.fullName}</p>
              <p style={{ fontSize: 12, color: "#bfb5a8", overflow: "hidden", textOverflow: "ellipsis" }}>{user?.email}</p>
              <button type="button" className="sidenav-logout"
                onClick={() => { logout(); navigate("/"); }}>
                Đăng xuất
              </button>
            </div>
          </div>
        </aside>
      </div>
      <main className="app-main" style={{ display: "flex", flexDirection: "column", gap: 24 }}>{children}</main>
    </div>
  );
}
