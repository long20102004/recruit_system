import { useState } from "react";
import { Loading } from "../../components/common";
import type { RbacRoleDto } from "../../api/client";
import { matchText } from "./listFilter";

/** Bảng chọn nhiều vai trò, có tìm kiếm. roles null: đang tải. */
export function RolePicker({ roles, picked, onChange }: {
  roles: RbacRoleDto[] | null;
  picked: Set<number>;
  onChange: (next: Set<number>) => void;
}) {
  const [keyword, setKeyword] = useState("");
  const rows = (roles ?? []).filter((r) => matchText(keyword, r.name, r.code, r.description));
  const all = rows.length > 0 && rows.every((r) => picked.has(r.id));
  const some = rows.some((r) => picked.has(r.id));

  function toggle(ids: number[], on: boolean) {
    const next = new Set(picked);
    for (const id of ids) {
      if (on) next.add(id);
      else next.delete(id);
    }
    onChange(next);
  }

  return (
    <>
      <input className="input" type="search" placeholder="Tìm vai trò theo tên hoặc mã" aria-label="Tìm vai trò" value={keyword}
        onChange={(e) => setKeyword(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") e.preventDefault(); }} />
      <div className="tbl-box" style={{ maxHeight: "45vh", overflowY: "auto" }}>
        <table className="tbl" style={{ minWidth: 0 }}>
          <thead>
            <tr>
              <th style={{ width: 56 }}>STT</th>
              <th style={{ width: 56, textAlign: "center" }}>
                <input type="checkbox" aria-label="Chọn tất cả" checked={all} disabled={rows.length === 0}
                  ref={(el) => { if (el) el.indeterminate = some && !all; }} style={{ width: 18, height: 18, accentColor: "var(--brand)" }}
                  onChange={(e) => toggle(rows.map((r) => r.id), e.target.checked)} />
              </th>
              <th>Mã vai trò</th><th>Tên vai trò</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.id} style={{ cursor: "pointer" }} onClick={() => toggle([r.id], !picked.has(r.id))}>
                <td>{i + 1}</td>
                <td style={{ textAlign: "center" }}>
                  <input type="checkbox" aria-label={`Chọn ${r.name}`} checked={picked.has(r.id)} style={{ width: 18, height: 18, accentColor: "var(--brand)" }}
                    onClick={(e) => e.stopPropagation()} onChange={(e) => toggle([r.id], e.target.checked)} />
                </td>
                <td><code>{r.code}</code></td>
                <td>{r.name}{r.status === "HIDDEN" ? <span className="tiny muted"> (đang ẩn, không cấp quyền)</span> : null}</td>
              </tr>
            ))}
            {rows.length === 0 ? <tr><td colSpan={4} className="small muted">{roles ? "Không có vai trò phù hợp." : <Loading label="Đang tải vai trò…" />}</td></tr> : null}
          </tbody>
        </table>
      </div>
      <p className="small muted" aria-live="polite">Đã chọn {picked.size} vai trò</p>
    </>
  );
}
