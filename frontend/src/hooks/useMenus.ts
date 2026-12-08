import { useEffect, useState } from "react";
import { rbacApi, type MenuDto } from "../api/client";
import { useAuth } from "../context/AuthContext";

/** Route có trang FE; menu trỏ tới đường dẫn khác bị bỏ để không có liên kết chết. */
const KNOWN_PATHS = new Set(["/candidate", "/candidate/matching", "/candidate/cvs", "/candidate/applications",
  "/candidate/interview", "/candidate/saved", "/candidate/alerts", "/candidate/profile", "/companies", "/jobs", "/notifications",
  "/recruiter", "/recruiter/jobs", "/recruiter/candidates", "/recruiter/matching", "/recruiter/cv-imports", "/recruiter/interview-results",
  "/recruiter/interviews", "/recruiter/cv-search", "/recruiter/company", "/recruiter/team", "/recruiter/roles",
  "/admin", "/admin/companies", "/admin/jobs", "/admin/users", "/admin/questions", "/admin/cv-templates", "/admin/roles",
  "/admin/rbac/menus", "/admin/rbac/screens", "/admin/rbac/actions"]);

const CHANGED = "hirelens:menus-changed";
let cache: { userId: number; menus: MenuDto[] } | null = null;

/** Gọi sau khi sửa menu, màn hình để thanh điều hướng cập nhật ngay. */
export function notifyMenusChanged() {
  window.dispatchEvent(new Event(CHANGED));
}

/** Menu của người dùng theo quyền; null khi chưa tải được (nơi dùng hiện menu tĩnh). */
export function useMenus(): MenuDto[] | null {
  const { user } = useAuth();
  const userId = user?.id;
  const [menus, setMenus] = useState<MenuDto[] | null>(cache && cache.userId === userId ? cache.menus : null);

  useEffect(() => {
    if (userId == null) return;
    let active = true;
    const load = () => {
      rbacApi.myMenus().then((list) => {
        const items = list.filter((m) => m.path == null || KNOWN_PATHS.has(m.path));
        const shown = items.filter((m) => m.path != null || items.some((x) => x.parentId === m.id));
        cache = { userId, menus: shown };
        if (active) setMenus(shown);
      }).catch(() => undefined);
    };
    load();
    window.addEventListener(CHANGED, load);
    return () => {
      active = false;
      window.removeEventListener(CHANGED, load);
    };
  }, [userId]);

  return menus;
}
