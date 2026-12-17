/** Bỏ dấu, chữ thường để tìm "vai tro" khớp "Vai trò". */
function fold(s: string): string {
  return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/gi, "d").toLowerCase();
}

/** true nếu mọi từ khoá đều có trong ít nhất một trường. */
export function matchText(keyword: string, ...fields: (string | null | undefined)[]): boolean {
  const text = fold(fields.filter(Boolean).join(" "));
  return fold(keyword).split(/\s+/).filter(Boolean).every((w) => text.includes(w));
}
import type { PageDto } from "../../api/client";

/** Client-side page for the small RBAC configuration lists. */
export function paginate<T>(items: T[], page: number, size = 10): PageDto<T> {
  const totalPages = Math.ceil(items.length / size);
  const pageNumber = totalPages ? Math.min(page, totalPages - 1) : 0;
  return { content: items.slice(pageNumber * size, (pageNumber + 1) * size), pageNumber, pageSize: size,
    totalElements: items.length, totalPages, last: pageNumber >= totalPages - 1 };
}
