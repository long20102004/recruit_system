/**
 * Tách mô tả việc làm dạng văn bản thô (thường dán từ trang tuyển dụng khác) thành khối có cấu trúc:
 * tiêu đề mục, đoạn văn, danh sách (kèm danh sách con) để hiển thị dễ đọc.
 */
export type JobTextBlock =
  | { type: "heading"; level: 1 | 2; text: string }
  | { type: "paragraph"; text: string }
  | { type: "list"; items: { text: string; sub: string[] }[] };

const BULLET = /^[•●▪■◆►✓✔\-–—*+·]\s*/;
const SUB_BULLET = /^(?:o|◦|○)\s+/;
const NUMBERED = /^(?:\d{1,2}|[A-ZĐ]|[IVX]{1,4})[.)]\s+\S/;
const SECTION_TITLES = [
  "mô tả công việc", "yêu cầu công việc", "yêu cầu ứng viên", "yêu cầu", "trách nhiệm", "nhiệm vụ",
  "quyền lợi", "phúc lợi", "chế độ đãi ngộ", "thông tin khác", "địa điểm làm việc", "cách thức ứng tuyển",
  "job description", "job summary", "responsibilities", "requirements", "benefits",
];
const MAX_HEADING = 90;

function isAllCaps(line: string): boolean {
  const letters = line.replace(/[^\p{L}]/gu, "");
  return letters.length >= 4 && line === line.toLocaleUpperCase("vi") && line !== line.toLocaleLowerCase("vi");
}

function normalize(s: string): string {
  return s.toLocaleLowerCase("vi").replace(/[:：.]+$/, "").trim();
}

function headingLevel(line: string): 1 | 2 | null {
  if (line.length > MAX_HEADING) return null;
  const norm = normalize(line);
  if (SECTION_TITLES.includes(norm) || (isAllCaps(line) && !/[.!?]$/.test(line))) return 1;
  if (NUMBERED.test(line) && !/[.!?]$/.test(line)) return 2;
  if (/[:：]$/.test(line)) return 2;
  return null;
}

export function parseJobText(text: string, opts: { title?: string; splitCommas?: boolean } = {}): JobTextBlock[] {
  const raw = (text ?? "").replace(/\r\n?/g, "\n").trim();
  if (!raw) return [];
  let lines = raw.split("\n").map((l) => l.trim()).filter(Boolean);

  // Một dòng duy nhất kiểu "Java, Spring, MySQL": hiện thành danh sách.
  if (lines.length === 1 && opts.splitCommas) {
    const parts = lines[0].split(",").map((p) => p.trim()).filter(Boolean);
    if (parts.length >= 2) return [{ type: "list", items: parts.map((p) => ({ text: p, sub: [] })) }];
  }
  // Dòng đầu trùng tên mục đang hiển thị (vd. "Mô tả công việc") thì bỏ.
  if (opts.title && lines.length > 1 && normalize(lines[0]) === normalize(opts.title)) lines = lines.slice(1);

  const blocks: JobTextBlock[] = [];
  const lastList = () => {
    const b = blocks[blocks.length - 1];
    return b && b.type === "list" ? b : null;
  };
  for (const line of lines) {
    if (SUB_BULLET.test(line)) {
      const item = line.replace(SUB_BULLET, "");
      const list = lastList();
      if (list && list.items.length) list.items[list.items.length - 1].sub.push(item);
      else blocks.push({ type: "list", items: [{ text: item, sub: [] }] });
      continue;
    }
    if (BULLET.test(line)) {
      const item = line.replace(BULLET, "");
      if (!item) continue;
      const list = lastList();
      if (list) list.items.push({ text: item, sub: [] });
      else blocks.push({ type: "list", items: [{ text: item, sub: [] }] });
      continue;
    }
    const level = headingLevel(line);
    if (level) blocks.push({ type: "heading", level, text: line.replace(/[:：]$/, "") });
    else blocks.push({ type: "paragraph", text: line });
  }
  return blocks;
}
