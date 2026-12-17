import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Can, EmptyNote, RecruiterLayout, Table, Loading } from "../../components/common";
import { companyRoleApi, type RbacRoleDto } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { ListFilters } from "../admin/ListFilters";
import { matchText } from "../admin/listFilter";
import { errorText, SCOPE_LABEL } from "../admin/rbacLabels";

const SCOPES: RbacRoleDto["scope"][] = ["DEFAULT", "SYSTEM", "COMPANY"];

/** Vai trò của công ty: vai trò dùng chung chỉ xem, vai trò riêng thì thêm, sửa, xoá (specs/012). */
export function RecruiterRolesPage() {
  const { toast } = useToast();
  const { can } = useAuth();
  const navigate = useNavigate();
  const [roles, setRoles] = useState<RbacRoleDto[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [keyword, setKeyword] = useState("");
  const [scope, setScope] = useState("");
  const [status, setStatus] = useState("");

  const rows = (roles ?? []).filter((r) => matchText(keyword, r.name, r.code, r.description)
    && (!scope || r.scope === scope) && (!status || r.status === status));

  const load = useCallback(() => {
    companyRoleApi.list().then(setRoles).catch((e) => setLoadError(errorText(e, "Không tải được vai trò")));
  }, []);
  useEffect(load, [load]);

  async function remove(r: RbacRoleDto) {
    if (!window.confirm(`Xoá vai trò "${r.name}"?`)) return;
    try {
      await companyRoleApi.remove(r.id);
      toast("Đã xoá vai trò"); load();
    } catch (e) { toast(errorText(e, "Không xoá được vai trò")); }
  }

  return (
    <RecruiterLayout active="companyRoles">
      <div className="page-head">
        <div>
          <p className="kicker">Công ty</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Vai trò & phân quyền</h1>
          <p className="muted">Vai trò mặc định và vai trò hệ thống do HireLens quản lý, chỉ xem. Công ty tạo thêm vai trò riêng.</p>
        </div>
        <Can perm="COM_ROLES:EDIT">
          <button type="button" className="btn btn-p" onClick={() => navigate("/recruiter/roles/new")}>+ Thêm vai trò</button>
        </Can>
      </div>
      <ListFilters keyword={keyword} onKeyword={setKeyword} placeholder="Tìm theo tên, mã hoặc mô tả" shown={rows.length} total={roles?.length ?? 0}
        onClear={() => { setKeyword(""); setScope(""); setStatus(""); }}
        filters={[
          { label: "Phạm vi", value: scope, onChange: setScope, options: SCOPES.map((s) => ({ value: s, label: SCOPE_LABEL[s] })) },
          { label: "Trạng thái", value: status, onChange: setStatus, options: [{ value: "ACTIVE", label: "Đang dùng" }, { value: "HIDDEN", label: "Ẩn" }] },
        ]} />
      {loadError ? <div className="note note-warn" role="alert">{loadError}</div>
        : !roles ? <Loading variant="block" label="Đang tải…" /> : rows.length === 0 ? <EmptyNote>Không có vai trò phù hợp.</EmptyNote> : (
        <Table>
          <thead><tr><th style={{ width: 60 }}>STT</th><th>Vai trò</th><th>Phạm vi</th><th>Thành viên</th><th>Trạng thái</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.id}>
                <td>{i + 1}</td>
                <td>
                  <p style={{ fontWeight: 600 }}>{r.name} <code className="tiny muted">{r.code}</code></p>
                  {r.description ? <p className="tiny muted">{r.description}</p> : null}
                </td>
                <td className="small">{SCOPE_LABEL[r.scope]}</td>
                <td className="small">{r.userCount}</td>
                <td><span className={r.status === "ACTIVE" ? "badge b-ok" : "badge b-plain"}>{r.status === "ACTIVE" ? "Đang dùng" : "Ẩn"}</span></td>
                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                  <Link className="btn btn-g btn-sm" to={`/recruiter/roles/${r.id}`}>{r.scope === "COMPANY" && can("COM_ROLES:EDIT") ? "Sửa" : "Xem"}</Link>{" "}
                  {!r.deletable ? null : (
                    <Can perm="COM_ROLES:DELETE"><button type="button" className="btn btn-d btn-sm" onClick={() => void remove(r)}>Xoá</button></Can>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </RecruiterLayout>
  );
}
