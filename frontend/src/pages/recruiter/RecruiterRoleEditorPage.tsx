import { companyRoleApi } from "../../api/client";
import { RoleEditorPage, type RoleSite } from "../admin/AdminRoleEditorPage";

const COMPANY_SITE: RoleSite = {
  api: companyRoleApi,
  basePath: "/recruiter/roles",
  editPerm: "COM_ROLES:EDIT",
  nav: "companyRoles",
  createTitle: "Thêm vai trò công ty",
  createHint: "Chỉ dùng trong công ty của bạn.",
  locked: (role) => role.scope !== "COMPANY",
};

/** Tạo / sửa vai trò riêng của công ty; vai trò dùng chung chỉ xem (specs/012). */
export function RecruiterRoleEditorPage() {
  return <RoleEditorPage site={COMPANY_SITE} />;
}
