import { useCallback, useEffect, useRef, useState } from "react";
import { Can, EmptyNote, Pager, RecruiterLayout, Table, Loading } from "../../components/common";
import { rbacApi, type AccountType, type ActionCode, type ActionDto, type ScreenDto, type ScreenInput } from "../../api/client";
import { useToast } from "../../context/ToastContext";
import { notifyMenusChanged } from "../../hooks/useMenus";
import { FormDialog } from "./FormDialog";
import { ListFilters } from "./ListFilters";
import { matchText, paginate } from "./listFilter";
import { errorText, PORTAL_LABEL, PORTALS } from "./rbacLabels";

type Form = ScreenInput & { id: number | null; builtIn: boolean };

const EMPTY: Form = { id: null, builtIn: false, code: "", name: "", active: true, sortOrder: 0, actions: ["VIEW"], routes: [] };

/** Quản lý màn hình truy cập (specs/012). */
export function AdminScreensPage() {
  const { toast } = useToast();
  const [items, setItems] = useState<ScreenDto[] | null>(null);
  const [actions, setActions] = useState<ActionDto[]>([]);
  const [portal, setPortal] = useState<AccountType>("SYSTEM");
  const [keyword, setKeyword] = useState("");
  const [action, setAction] = useState("");
  const [kind, setKind] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(0);
  const listStart = useRef<HTMLDivElement>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([rbacApi.screens.list(), rbacApi.actions()])
      .then(([s, a]) => { setItems(s); setActions(a); })
      .catch((e) => toast(errorText(e, "Không tải được màn hình")));
  }, [toast]);
  useEffect(load, [load]);

  const close = useCallback(() => { setForm(null); setError(null); }, []);

  function patch(p: Partial<Form>) {
    setForm((f) => (f ? { ...f, ...p } : f));
  }

  function toggleAction(code: ActionCode, on: boolean) {
    if (!form) return;
    const next = on ? [...form.actions, code] : form.actions.filter((a) => a !== code);
    patch({ actions: next, routes: form.routes.filter((r) => next.includes(r.action)) });
  }

  async function save() {
    if (!form) return;
    setBusy(true);
    setError(null);
    try {
      const input: ScreenInput = { code: form.code.trim(), name: form.name.trim(), active: form.active, sortOrder: form.sortOrder,
        actions: form.actions, routes: form.routes.map((r) => ({ ...r, path: r.path.trim() })) };
      if (form.id == null) await rbacApi.screens.create(input);
      else await rbacApi.screens.update(form.id, input);
      toast("Đã lưu màn hình");
      setForm(null); load(); notifyMenusChanged();
    } catch (e) {
      setError(errorText(e, "Không lưu được màn hình"));
    } finally { setBusy(false); }
  }

  async function remove(s: ScreenDto) {
    if (!window.confirm(`Xoá màn hình "${s.name}"? Quyền đã cấp trên màn hình này cũng bị xoá.`)) return;
    try {
      await rbacApi.screens.remove(s.id);
      toast("Đã xoá màn hình"); load();
    } catch (e) { toast(errorText(e, "Không xoá được màn hình")); }
  }

  const all = items ?? [];
  const matched = all.filter((s) => matchText(keyword, s.name, s.code, ...s.routes.map((r) => r.path))
    && (!action || s.actions.some((a) => a === action)) && (!kind || s.builtIn === (kind === "BUILT_IN"))
    && (!status || s.active === (status === "ACTIVE")));
  const filtering = [keyword.trim(), action, kind, status].some(Boolean);
  const rows = matched.filter((s) => s.portal === portal);
  useEffect(() => { setPage(0); }, [portal, keyword, action, kind, status]);
  const data = paginate(rows, page);
  return (
    <RecruiterLayout active="screens">
      <div className="page-head">
        <div>
          <p className="kicker">Phân quyền</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Màn hình truy cập</h1>
          <p className="muted">Màn hình có sẵn gắn với mã nguồn: đổi được tên, thứ tự, đường dẫn và ẩn/hiện; không xoá được.</p>
        </div>
        <Can perm="SYS_SCREENS:EDIT">
          <button type="button" className="btn btn-p" onClick={() => setForm(EMPTY)}>+ Thêm màn hình</button>
        </Can>
      </div>
      <div className="row" role="tablist" aria-label="Khu" style={{ gap: 8 }}>
        {PORTALS.map((p) => (
          <button key={p} type="button" role="tab" aria-selected={p === portal} className={p === portal ? "btn btn-p btn-sm" : "btn btn-g btn-sm"}
            onClick={() => setPortal(p)}>{PORTAL_LABEL[p]}{filtering ? ` (${matched.filter((s) => s.portal === p).length})` : ""}</button>
        ))}
      </div>
      <ListFilters keyword={keyword} onKeyword={setKeyword} placeholder="Tìm theo tên, mã hoặc đường dẫn" shown={rows.length}
        total={all.filter((s) => s.portal === portal).length}
        onClear={() => { setKeyword(""); setAction(""); setKind(""); setStatus(""); }}
        filters={[
          { label: "Hành động", value: action, onChange: setAction, options: actions.map((a) => ({ value: a.code, label: a.name })) },
          { label: "Loại", value: kind, onChange: setKind,
            options: [{ value: "BUILT_IN", label: "Có sẵn" }, { value: "CUSTOM", label: "Tự thêm" }] },
          { label: "Trạng thái", value: status, onChange: setStatus, options: [{ value: "ACTIVE", label: "Đang dùng" }, { value: "HIDDEN", label: "Ẩn" }] },
        ]} />
      {!items ? <Loading variant="block" label="Đang tải…" /> : rows.length === 0 ? <EmptyNote>Không có màn hình phù hợp.</EmptyNote> : (
        <div ref={listStart}>
        <Table>
          <thead><tr><th style={{ width: 60 }}>STT</th><th>Màn hình</th><th>Hành động</th><th>Đường dẫn</th><th>Trạng thái</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
          <tbody>
            {data.content.map((s, i) => (
              <tr key={s.id}>
                <td>{data.pageNumber * data.pageSize + i + 1}</td>
                <td><p style={{ fontWeight: 600 }}>{s.name}</p><code className="tiny muted">{s.code}</code></td>
                <td className="small">{actions.filter((a) => s.actions.includes(a.code)).map((a) => a.name).join(", ")}</td>
                <td className="tiny muted">{s.routes.map((r) => <div key={r.path}>{r.path}</div>)}</td>
                <td><span className={s.active ? "badge b-ok" : "badge b-plain"}>{s.active ? "Đang dùng" : "Ẩn"}</span></td>
                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                  <Can perm="SYS_SCREENS:EDIT">
                    <button type="button" className="btn btn-g btn-sm" onClick={() => setForm({ ...s })}>Sửa</button>
                  </Can>{" "}
                  {s.builtIn ? null : (
                    <Can perm="SYS_SCREENS:DELETE"><button type="button" className="btn btn-d btn-sm" onClick={() => void remove(s)}>Xoá</button></Can>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
        <Pager data={data} onPage={setPage} scrollTo={listStart} />
        </div>
      )}
      {form ? (
        <FormDialog title={form.id == null ? "Thêm màn hình" : `Sửa màn hình ${form.code}`} error={error} busy={busy} onClose={close} onSubmit={() => void save()}>
          <div className="row" style={{ gap: 12, alignItems: "flex-end", flexWrap: "wrap" }}>
            <label className="small" style={{ flex: "1 1 220px" }}>Mã (CAN_, COM_ hoặc SYS_ quyết định khu)
              <input className="input" required maxLength={64} pattern="(CAN|COM|SYS)_[A-Z0-9_]+" disabled={form.id != null}
                value={form.code} onChange={(e) => patch({ code: e.target.value.toUpperCase() })} />
            </label>
            <label className="small" style={{ flex: "2 1 260px" }}>Tên
              <input className="input" required maxLength={150} value={form.name} onChange={(e) => patch({ name: e.target.value })} />
            </label>
            <label className="small" style={{ width: 110 }}>Thứ tự
              <input className="input" type="number" value={form.sortOrder} onChange={(e) => patch({ sortOrder: Number(e.target.value) || 0 })} />
            </label>
            <label className="row small" style={{ gap: 6, height: 44 }}>
              <input type="checkbox" checked={form.active} onChange={(e) => patch({ active: e.target.checked })} /> Đang dùng
            </label>
          </div>
          <div className="row small" style={{ gap: 16 }}>
            <strong>Hành động</strong>
            {actions.map((a) => (
              <label key={a.code} className="row" style={{ gap: 6 }}>
                <input type="checkbox" checked={form.actions.includes(a.code)} disabled={form.builtIn || a.code === "VIEW"}
                  onChange={(e) => toggleAction(a.code, e.target.checked)} /> {a.name}
              </label>
            ))}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <strong className="small">Đường dẫn</strong>
            {form.routes.map((r, i) => (
              <div key={i} className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
                <input className="input" required aria-label={`Đường dẫn ${i + 1}`} placeholder="/recruiter/…" value={r.path}
                  onChange={(e) => patch({ routes: form.routes.map((x, k) => (k === i ? { ...x, path: e.target.value } : x)) })} />
                <select className="input" aria-label={`Hành động của đường dẫn ${i + 1}`} style={{ width: 150 }} value={r.action}
                  onChange={(e) => patch({ routes: form.routes.map((x, k) => (k === i ? { ...x, action: e.target.value as ActionCode } : x)) })}>
                  {actions.filter((a) => form.actions.includes(a.code)).map((a) => <option key={a.code} value={a.code}>{a.name}</option>)}
                </select>
                <button type="button" className="btn btn-g btn-sm" onClick={() => patch({ routes: form.routes.filter((_, k) => k !== i) })}>Bỏ</button>
              </div>
            ))}
            <div><button type="button" className="btn btn-g btn-sm"
              onClick={() => patch({ routes: [...form.routes, { path: "", action: "VIEW" }] })}>+ Đường dẫn</button></div>
          </div>
        </FormDialog>
      ) : null}
    </RecruiterLayout>
  );
}
