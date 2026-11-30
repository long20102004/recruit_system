/** Bỏ dấu, chữ thường để tìm "vai tro" khớp "Vai trò". */
function fold(s: string): string {
  return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/gi, "d").toLowerCase();
}

/** true nếu mọi từ khoá đều có trong ít nhất một trường. */
export function matchText(keyword: string, ...fields: (string | null | undefined)[]): boolean {
  const text = fold(fields.filter(Boolean).join(" "));
  return fold(keyword).split(/\s+/).filter(Boolean).every((w) => text.includes(w));
}
