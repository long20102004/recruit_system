import { Fragment, useMemo } from "react";
import type { ActionCode, MatrixDto, ScreenDto } from "../../api/client";
import type { MatrixDraft } from "./matrixDraft";

const COLUMNS: { code: ActionCode; label: string }[] = [
  { code: "VIEW", label: "Xem" }, { code: "EDIT", label: "Thêm / sửa" }, { code: "DELETE", label: "Xoá" },
];

/** EDIT và DELETE kéo theo VIEW; bỏ VIEW thì bỏ cả hai. */
function applyCell(current: ActionCode[], code: ActionCode, on: boolean): ActionCode[] {
  if (on) return [...new Set<ActionCode>([...current, "VIEW", code])];
  return code === "VIEW" ? [] : current.filter((a) => a !== code);
}

function TriCheckbox({ label, checked, partial, disabled, onChange }: {
  label: string; checked: boolean; partial?: boolean; disabled: boolean; onChange: (on: boolean) => void;
}) {
  return (
    <input type="checkbox" aria-label={label} checked={checked} disabled={disabled}
      ref={(el) => { if (el) el.indeterminate = !!partial && !checked; }}
      onChange={(e) => onChange(e.target.checked)} style={{ width: 18, height: 18, accentColor: "var(--brand)" }} />
  );
}

/** Bảng màn hình × hành động, gom theo nhóm menu; tick được cả nhóm và cả cột. */
export function PermissionMatrix({ matrix, draft, readOnly, onChange }: {
  matrix: MatrixDto;
  draft: MatrixDraft;
  readOnly: boolean;
  onChange: (next: MatrixDraft) => void;
}) {
  /** Màn hình theo nhóm menu; màn không có menu gom vào nhóm cuối. */
  const groups = useMemo(() => {
    const out: { name: string; screens: ScreenDto[] }[] = [];
    const used = new Set<number>();
    const pick = (menuIds: (number | null)[]) => matrix.screens.filter((s) => {
      const hit = !used.has(s.id) && menuIds.includes(s.id);
      if (hit) used.add(s.id);
      return hit;
    });
    out.push({ name: "Chung", screens: pick(matrix.menus.filter((m) => m.parentId == null && m.screenId != null).map((m) => m.screenId)) });
    for (const g of matrix.menus.filter((m) => m.parentId == null && m.screenId == null)) {
      out.push({ name: g.name, screens: pick(matrix.menus.filter((m) => m.parentId === g.id).map((m) => m.screenId)) });
    }
    out.push({ name: "Không thuộc menu", screens: matrix.screens.filter((s) => !used.has(s.id)) });
    return out.filter((g) => g.screens.length > 0);
  }, [matrix]);

  const has = (s: ScreenDto, code: ActionCode) => (draft[s.id] ?? []).includes(code);

  function set(screens: ScreenDto[], code: ActionCode, on: boolean) {
    const next = { ...draft };
    for (const s of screens) if (s.actions.includes(code)) next[s.id] = applyCell(next[s.id] ?? [], code, on);
    onChange(next);
  }

  function bulk(screens: ScreenDto[], code: ActionCode, label: string) {
    const able = screens.filter((s) => s.actions.includes(code));
    if (able.length === 0) return null;
    const n = able.filter((s) => has(s, code)).length;
    return <TriCheckbox label={label} checked={n === able.length} partial={n > 0} disabled={readOnly}
      onChange={(on) => set(able, code, on)} />;
  }

  let stt = 0;
  return (
    <div className="tbl-box">
      <table className="tbl">
        <thead>
          <tr>
            <th style={{ width: 60 }}>STT</th><th>Tên chức năng</th>
            {COLUMNS.map((c) => (
              <th key={c.code} style={{ textAlign: "center", width: 110 }}>
                {c.label}<br />{bulk(matrix.screens, c.code, `Chọn cả cột ${c.label}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {groups.map((g) => (
            <Fragment key={g.name}>
              <tr style={{ background: "var(--surface)" }}>
                <td /><td style={{ fontWeight: 700 }}>{g.name}</td>
                {COLUMNS.map((c) => (
                  <td key={c.code} style={{ textAlign: "center" }}>{bulk(g.screens, c.code, `${g.name}: ${c.label}`)}</td>
                ))}
              </tr>
              {g.screens.map((s) => {
                stt += 1;
                return (
                  <tr key={s.id}>
                    <td>{stt}</td>
                    <td style={{ paddingLeft: 28 }}>{s.name}{s.active ? "" : " (đang ẩn)"} <code className="tiny muted">{s.code}</code></td>
                    {COLUMNS.map((c) => (
                      <td key={c.code} style={{ textAlign: "center" }}>
                        {s.actions.includes(c.code) ? (
                          <TriCheckbox label={`${s.name}: ${c.label}`} checked={has(s, c.code)} disabled={readOnly}
                            onChange={(on) => set([s], c.code, on)} />
                        ) : <span className="muted">—</span>}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}
