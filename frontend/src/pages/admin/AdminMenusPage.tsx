import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { Can, EmptyNote, Pager, RecruiterLayout, Table, Loading } from "../../components/common";
import { rbacApi, type AccountType, type MenuDto, type MenuInput, type ScreenDto } from "../../api/client";
import { useToast } from "../../context/ToastContext";
import { notifyMenusChanged } from "../../hooks/useMenus";
import { FormDialog } from "./FormDialog";
import { ListFilters } from "./ListFilters";
import { matchText, paginate } from "./listFilter";
import { errorText, PORTAL_LABEL, PORTALS } from "./rbacLabels";

type Kind = "GROUP" | "SCREEN" | "LINK";
type Form = MenuInput & { id: number | null; kind: Kind };

const KIND_LABEL: Record<Kind, string> = { GROUP: "Nhóm", SCREEN: "Mở màn hình", LINK: "Mở đường dẫn" };

function kindOf(m: MenuDto): Kind {
  if (m.screenId != null) return "SCREEN";
  return m.linkPath != null ? "LINK" : "GROUP";
}

/** Quản lý cây menu 2 cấp của từng khu (specs/012). */
export function AdminMenusPage() {
  const { toast } = useToast();
  const [items, setItems] = useState<MenuDto[] | null>(null);
  const [screens, setScreens] = useState<ScreenDto[]>([]);
  const [portal, setPortal] = useState<AccountType>("SYSTEM");
  const [keyword, setKeyword] = useState("");
  const [kind, setKind] = useState("");
  const [parent, setParent] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(0);
  const listStart = useRef<HTMLDivElement>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([rbacApi.menus.list(), rbacApi.screens.list()])
      .then(([m, s]) => { setItems(m); setScreens(s); })
      .catch((e) => toast(errorText(e, "Không tải được menu")));
  }, [toast]);
  useEffect(load, [load]);

  const all = items ?? [];
  const rows = all.filter((m) => m.portal === portal);
  const parentName = (m: MenuDto) => all.find((x) => x.id === m.parentId)?.name;
  // Gõ tên nhóm thì hiện cả các mục trong nhóm.
  const matched = all.filter((m) => matchText(keyword, m.name, m.code, m.screenCode, m.linkPath, m.path, parentName(m))
    && (!kind || kindOf(m) === kind) && (!parent || (parent === "NONE" ? m.parentId == null && kindOf(m) !== "GROUP"
      : String(m.parentId) === parent || String(m.id) === parent))
    && (!status || m.visible === (status === "ACTIVE")));
  const filtering = [keyword.trim(), kind, parent, status].some(Boolean);
  const shown = new Set(matched.map((m) => m.id));
  const shownCount = matched.filter((m) => m.portal === portal).length;
  // Giữ dòng nhóm của mục khớp để thấy mục nằm ở đâu.
  const topRows = rows.filter((m) => m.parentId == null && (shown.has(m.id) || rows.some((c) => c.parentId === m.id && shown.has(c.id))));
  useEffect(() => { setPage(0); }, [portal, keyword, kind, parent, status]);
  const data = paginate(topRows, page);
  const groups = rows.filter((m) => m.parentId == null && kindOf(m) === "GROUP");
  const portalScreens = screens.filter((s) => s.portal === portal);

  const close = useCallback(() => { setForm(null); setError(null); }, []);

  function patch(p: Partial<Form>) {
    setForm((f) => (f ? { ...f, ...p } : f));
  }

  function add() {
    setForm({ id: null, kind: "SCREEN", code: "", name: "", parentId: null, portal, icon: "", sortOrder: 100, visible: true,
      screenId: portalScreens[0]?.id ?? null, linkPath: null });
  }

  async function save() {
    if (!form) return;
    setBusy(true);
    setError(null);
    try {
      const { id, kind, ...rest } = form;
      const input: MenuInput = { ...rest, code: rest.code.trim(), name: rest.name.trim(), icon: rest.icon || null,
        parentId: kind === "GROUP" ? null : rest.parentId, screenId: kind === "SCREEN" ? rest.screenId : null,
        linkPath: kind === "LINK" ? (rest.linkPath ?? "").trim() : null };
      if (id == null) await rbacApi.menus.create(input);
      else await rbacApi.menus.update(id, input);
      toast("Đã lưu menu");
      setForm(null); load(); notifyMenusChanged();
    } catch (e) {
      setError(errorText(e, "Không lưu được menu"));
    } finally { setBusy(false); }
  }

  async function remove(m: MenuDto) {
    if (!window.confirm(`Xoá menu "${m.name}"?`)) return;
    try {
      await rbacApi.menus.remove(m.id);
      toast("Đã xoá menu"); load(); notifyMenusChanged();
    } catch (e) { toast(errorText(e, "Không xoá được menu")); }
  }

  function row(m: MenuDto, child: boolean) {
    const kind = kindOf(m);
    return (
      <tr key={m.id} style={kind === "GROUP" ? { background: "var(--surface)" } : undefined}>
        <td style={{ paddingLeft: child ? 36 : undefined }}>
          <p style={{ fontWeight: kind === "GROUP" ? 700 : 600 }}>{m.name}</p><code className="tiny muted">{m.code}</code>
        </td>
        <td className="small">{KIND_LABEL[kind]}</td>
        <td className="small muted">{m.screenCode ?? m.linkPath ?? ""}</td>
        <td className="small">{m.sortOrder}</td>
        <td><span className={m.visible ? "badge b-ok" : "badge b-plain"}>{m.visible ? "Hiện" : "Ẩn"}</span></td>
        <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
          <Can perm="SYS_MENUS:EDIT">
            <button type="button" className="btn btn-g btn-sm" onClick={() => setForm({ id: m.id, kind, code: m.code, name: m.name,
              parentId: m.parentId, portal: m.portal, icon: m.icon ?? "", sortOrder: m.sortOrder, visible: m.visible,
              screenId: m.screenId, linkPath: m.linkPath })}>Sửa</button>
          </Can>{" "}
          <Can perm="SYS_MENUS:DELETE"><button type="button" className="btn btn-d btn-sm" onClick={() => void remove(m)}>Xoá</button></Can>
        </td>
      </tr>
    );
  }

  return (
    <RecruiterLayout active="menus">
      <div className="page-head">
        <div>
          <p className="kicker">Phân quyền</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Menu</h1>
          <p className="muted">Người dùng chỉ thấy mục có quyền xem màn hình tương ứng; nhóm không còn mục nào sẽ tự ẩn.</p>
        </div>
        <Can perm="SYS_MENUS:EDIT"><button type="button" className="btn btn-p" onClick={add}>+ Thêm menu</button></Can>
      </div>
      <div className="row" role="tablist" aria-label="Khu" style={{ gap: 8 }}>
        {PORTALS.map((p) => (
          <button key={p} type="button" role="tab" aria-selected={p === portal} className={p === portal ? "btn btn-p btn-sm" : "btn btn-g btn-sm"}
            onClick={() => { setPortal(p); setForm(null); setParent(""); }}>
            {PORTAL_LABEL[p]}{filtering ? ` (${matched.filter((m) => m.portal === p).length})` : ""}</button>
        ))}
      </div>
      <ListFilters keyword={keyword} onKeyword={setKeyword} placeholder="Tìm theo tên, mã, màn hình hoặc đường dẫn" shown={shownCount}
        total={rows.length} onClear={() => { setKeyword(""); setKind(""); setParent(""); setStatus(""); }}
        filters={[
          { label: "Loại", value: kind, onChange: setKind, options: (Object.keys(KIND_LABEL) as Kind[]).map((k) => ({ value: k, label: KIND_LABEL[k] })) },
          { label: "Nhóm", value: parent, onChange: setParent,
            options: [{ value: "NONE", label: "Không thuộc nhóm" }, ...groups.map((g) => ({ value: String(g.id), label: g.name }))] },
          { label: "Trạng thái", value: status, onChange: setStatus, options: [{ value: "ACTIVE", label: "Hiện" }, { value: "HIDDEN", label: "Ẩn" }] },
        ]} />
      {!items ? <Loading variant="block" label="Đang tải…" /> : topRows.length === 0 ? <EmptyNote>Không có menu phù hợp.</EmptyNote> : (
        <div ref={listStart}>
        <Table>
          <thead><tr><th>Menu</th><th>Loại</th><th>Đích</th><th>Thứ tự</th><th>Trạng thái</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
          <tbody>
            {data.content.map((m) => (
              <Fragment key={m.id}>
                {row(m, false)}
                {rows.filter((c) => c.parentId === m.id && shown.has(c.id)).map((c) => row(c, true))}
              </Fragment>
            ))}
          </tbody>
        </Table>
        <Pager data={data} onPage={setPage} scrollTo={listStart} />
        </div>
      )}
      {form ? (
        <FormDialog title={form.id == null ? "Thêm menu" : "Sửa menu"} error={error} busy={busy} onClose={close}
          onSubmit={() => void save()}>
          <div className="row" style={{ gap: 12, alignItems: "flex-end", flexWrap: "wrap" }}>
            <label className="small" style={{ flex: "1 1 180px" }}>Mã
              <input className="input" required maxLength={64} pattern="[A-Z0-9_]+" value={form.code}
                onChange={(e) => patch({ code: e.target.value.toUpperCase() })} />
            </label>
            <label className="small" style={{ flex: "2 1 220px" }}>Tên
              <input className="input" required maxLength={150} value={form.name} onChange={(e) => patch({ name: e.target.value })} />
            </label>
            <label className="small" style={{ flex: "1 1 150px" }}>Loại
              <select className="input" value={form.kind} onChange={(e) => patch({ kind: e.target.value as Kind,
                screenId: form.screenId ?? portalScreens[0]?.id ?? null })}>
                {(Object.keys(KIND_LABEL) as Kind[]).map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
              </select>
            </label>
            {form.kind === "SCREEN" ? (
              <label className="small" style={{ flex: "2 1 220px" }}>Màn hình
                <select className="input" value={form.screenId ?? ""} onChange={(e) => patch({ screenId: Number(e.target.value) })}>
                  {portalScreens.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.code})</option>)}
                </select>
              </label>
            ) : null}
            {form.kind === "LINK" ? (
              <label className="small" style={{ flex: "2 1 200px" }}>Đường dẫn
                <input className="input" required maxLength={190} pattern="/[A-Za-z0-9/:_\-]*" placeholder="/companies" value={form.linkPath ?? ""}
                  onChange={(e) => patch({ linkPath: e.target.value })} />
              </label>
            ) : null}
            {form.kind !== "GROUP" ? (
              <label className="small" style={{ flex: "1 1 160px" }}>Nhóm cha
                <select className="input" value={form.parentId ?? ""} onChange={(e) => patch({ parentId: e.target.value ? Number(e.target.value) : null })}>
                  <option value="">Không có</option>
                  {groups.filter((g) => g.id !== form.id).map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
                </select>
              </label>
            ) : null}
            <label className="small" style={{ width: 140 }}>Icon
              <input className="input" maxLength={50} value={form.icon ?? ""} onChange={(e) => patch({ icon: e.target.value })} />
            </label>
            <label className="small" style={{ width: 100 }}>Thứ tự
              <input className="input" type="number" value={form.sortOrder} onChange={(e) => patch({ sortOrder: Number(e.target.value) || 0 })} />
            </label>
            <label className="row small" style={{ gap: 6, height: 44 }}>
              <input type="checkbox" checked={form.visible} onChange={(e) => patch({ visible: e.target.checked })} /> Hiện
            </label>
          </div>
        </FormDialog>
      ) : null}
    </RecruiterLayout>
  );
}
