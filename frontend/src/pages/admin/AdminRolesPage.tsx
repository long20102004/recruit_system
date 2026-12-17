import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Can, EmptyNote, Pager, RecruiterLayout, Table, Loading } from "../../components/common";
import { rbacApi, type RbacRoleDto } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { ListFilters } from "./ListFilters";
import { matchText } from "./listFilter";
import { errorText, PORTAL_LABEL, PORTALS, SCOPE_LABEL } from "./rbacLabels";
import { paginate } from "./listFilter";

/** Danh sách vai trò mặc định và vai trò hệ thống; tạo / sửa ở màn riêng (specs/012). */
export function AdminRolesPage() {
  const { toast } = useToast();
  const { can } = useAuth();
  const navigate = useNavigate();
  const [roles, setRoles] = useState<RbacRoleDto[] | null>(null);

  const [keyword, setKeyword] = useState("");
  const [scope, setScope] = useState("");
  const [portal, setPortal] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(0);
  const listStart = useRef<HTMLDivElement>(null);

  const rows = (roles ?? []).filter((r) => matchText(keyword, r.name, r.code, r.description)
    && (!scope || r.scope === scope) && (!portal || r.portal === portal) && (!status || r.status === status));
  useEffect(() => { setPage(0); }, [keyword, scope, portal, status]);
  const data = paginate(rows, page);

  const load = useCallback(() => {
    rbacApi.roles.list().then(setRoles).catch((e) => toast(errorText(e, "Không tải được vai trò")));
  }, [toast]);
  useEffect(load, [load]);

  async function remove(r: RbacRoleDto) {
    const warn = r.scope === "DEFAULT"
      ? "\n\nĐây là vai trò mặc định: sau khi xoá, người mới sẽ không đăng ký được loại tài khoản này." : "";
    if (!window.confirm(`Xoá vai trò "${r.name}"?${warn}`)) return;
    try {
      await rbacApi.roles.remove(r.id);
      toast("Đã xoá vai trò"); load();
    } catch (e) { toast(errorText(e, "Không xoá được vai trò")); }
  }

  return (
    <RecruiterLayout active="roles">
      <div className="page-head">
        <div>
          <p className="kicker">Phân quyền</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Vai trò & ma trận</h1>
          <p className="muted">Vai trò mặc định cấp tự động khi đăng ký; vai trò hệ thống (vd HR, MANAGER) dùng chung cho mọi công ty. Công ty không sửa được.</p>
        </div>
        <Can perm="SYS_ROLES:EDIT">
          <button type="button" className="btn btn-p" onClick={() => navigate("/admin/roles/new")}>+ Thêm vai trò</button>
        </Can>
      </div>
      <ListFilters keyword={keyword} onKeyword={setKeyword} placeholder="Tìm theo tên, mã hoặc mô tả" shown={rows.length} total={roles?.length ?? 0}
        onClear={() => { setKeyword(""); setScope(""); setPortal(""); setStatus(""); }}
        filters={[
          { label: "Phạm vi", value: scope, onChange: setScope,
            options: [{ value: "DEFAULT", label: SCOPE_LABEL.DEFAULT }, { value: "SYSTEM", label: SCOPE_LABEL.SYSTEM }] },
          { label: "Khu", value: portal, onChange: setPortal, options: PORTALS.map((p) => ({ value: p, label: PORTAL_LABEL[p] })) },
          { label: "Trạng thái", value: status, onChange: setStatus, options: [{ value: "ACTIVE", label: "Đang dùng" }, { value: "HIDDEN", label: "Ẩn" }] },
        ]} />
      {!roles ? <Loading variant="block" label="Đang tải…" /> : rows.length === 0 ? <EmptyNote>Không có vai trò phù hợp.</EmptyNote> : (
        <div ref={listStart}>
        <Table>
          <thead><tr><th style={{ width: 60 }}>STT</th><th>Vai trò</th><th>Phạm vi</th><th>Khu</th><th>Tài khoản</th><th>Trạng thái</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
          <tbody>
            {data.content.map((r, i) => {
              const editable = can("SYS_ROLES:EDIT");
              return (
                <tr key={r.id}>
                  <td>{data.pageNumber * data.pageSize + i + 1}</td>
                  <td>
                    <p style={{ fontWeight: 600 }}>{r.name} <code className="tiny muted">{r.code}</code></p>
                    {r.description ? <p className="tiny muted">{r.description}</p> : null}
                  </td>
                  <td className="small">{SCOPE_LABEL[r.scope]}</td>
                  <td className="small">{PORTAL_LABEL[r.portal]}</td>
                  <td className="small">{r.userCount}</td>
                  <td><span className={r.status === "ACTIVE" ? "badge b-ok" : "badge b-plain"}>{r.status === "ACTIVE" ? "Đang dùng" : "Ẩn"}</span></td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    <Link className="btn btn-g btn-sm" to={`/admin/roles/${r.id}`}>{editable ? "Sửa" : "Xem"}</Link>{" "}
                    {!r.deletable ? null : (
                      <Can perm="SYS_ROLES:DELETE"><button type="button" className="btn btn-d btn-sm" onClick={() => void remove(r)}>Xoá</button></Can>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </Table>
        <Pager data={data} onPage={setPage} scrollTo={listStart} />
        </div>
      )}
    </RecruiterLayout>
  );
}
