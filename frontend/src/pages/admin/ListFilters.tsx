export interface FilterField {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}

/** Thanh tìm kiếm và lọc của các danh sách phân quyền; giá trị rỗng = không lọc. */
export function ListFilters({ keyword, onKeyword, placeholder, filters, shown, total, onClear }: {
  keyword: string;
  onKeyword: (value: string) => void;
  placeholder: string;
  filters: FilterField[];
  shown: number;
  total: number;
  onClear: () => void;
}) {
  const active = keyword.trim() !== "" || filters.some((f) => f.value !== "");
  return (
    <div className="row" style={{ gap: 10, flexWrap: "wrap" }}>
      <input className="input" type="search" placeholder={placeholder} aria-label="Tìm kiếm" style={{ flex: "1 1 260px", maxWidth: 360 }}
        value={keyword} onChange={(e) => onKeyword(e.target.value)} />
      {filters.map((f) => (
        <select key={f.label} className="input" aria-label={f.label} style={{ width: "auto" }} value={f.value}
          onChange={(e) => f.onChange(e.target.value)}>
          <option value="">{f.label}: Tất cả</option>
          {f.options.map((o) => <option key={o.value} value={o.value}>{f.label}: {o.label}</option>)}
        </select>
      ))}
      {active ? <button type="button" className="btn btn-g btn-sm" onClick={onClear}>Xoá lọc</button> : null}
      <span className="small muted" aria-live="polite" style={{ marginLeft: "auto" }}>{active ? `${shown} / ${total}` : total} mục</span>
    </div>
  );
}
