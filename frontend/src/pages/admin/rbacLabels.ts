import { ApiError, type AccountType, type RbacRoleDto } from "../../api/client";

export const PORTAL_LABEL: Record<AccountType, string> = { CANDIDATE: "Ứng viên", COMPANY: "Công ty", SYSTEM: "Hệ thống" };
export const SCOPE_LABEL: Record<RbacRoleDto["scope"], string> = { DEFAULT: "Mặc định", SYSTEM: "Hệ thống", COMPANY: "Công ty" };
export const PORTALS: AccountType[] = ["SYSTEM", "COMPANY", "CANDIDATE"];

export function errorText(e: unknown, fallback: string): string {
  return e instanceof ApiError ? e.message : fallback;
}
