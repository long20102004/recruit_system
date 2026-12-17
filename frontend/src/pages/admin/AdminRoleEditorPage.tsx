import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { RecruiterLayout, Loading } from "../../components/common";
import { rbacApi, type MatrixDto, type RbacRoleDto, type RoleInput } from "../../api/client";
import type { RecruiterNavKey } from "../../components/common/RecruiterLayout";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { isDirty, toDraft, toRows, type MatrixDraft } from "./matrixDraft";
import { PermissionMatrix } from "./PermissionMatrix";
import { errorText, PORTAL_LABEL, SCOPE_LABEL } from "./rbacLabels";

type Info = Omit<RoleInput, "rows">;

const EMPTY: Info = { code: "", name: "", description: "", status: "ACTIVE" };

function infoOf(m: MatrixDto): Info {
  return m.role ? { code: m.role.code, name: m.role.name, description: m.role.description ?? "", status: m.role.status } : EMPTY;
}

export interface RoleSite {
  api: Pick<typeof rbacApi.roles, "create" | "update"> & Pick<typeof rbacApi, "matrix" | "matrixTemplate">;
  basePath: string;
  editPerm: string;
  nav: RecruiterNavKey;
  createTitle: string;
  createHint: string;
  /** Vai trò chỉ xem dù có quyền sửa. */
  locked: (role: RbacRoleDto) => boolean;
}

const SYSTEM_SITE: RoleSite = {
  api: { ...rbacApi.roles, matrix: rbacApi.matrix, matrixTemplate: rbacApi.matrixTemplate },
  basePath: "/admin/roles",
  editPerm: "SYS_ROLES:EDIT",
  nav: "roles",
  createTitle: "Thêm vai trò hệ thống",
  createHint: "Dùng chung cho mọi công ty; công ty không sửa được.",
  locked: () => false,
};

/** Tạo / sửa vai trò: thông tin và ma trận trên cùng một màn (specs/012). */
export function AdminRoleEditorPage() {
  return <RoleEditorPage site={SYSTEM_SITE} />;
}

/** Dùng chung cho site hệ thống và site công ty. */
export function RoleEditorPage({ site }: { site: RoleSite }) {
  const { id } = useParams();
  // key: đổi vai trò thì bắt đầu lại từ dữ liệu mới.
  return <RoleEditor key={id ?? "new"} site={site} roleId={id == null ? null : Number(id)} />;
}

function RoleEditor({ site, roleId }: { site: RoleSite; roleId: number | null }) {
  const { toast } = useToast();
  const { can } = useAuth();
  const navigate = useNavigate();
  const [matrix, setMatrix] = useState<MatrixDto | null>(null);
  const [info, setInfo] = useState<Info>(EMPTY);
  const [draft, setDraft] = useState<MatrixDraft>({});
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    (roleId == null ? site.api.matrixTemplate() : site.api.matrix(roleId))
      .then((m) => { if (active) { setMatrix(m); setInfo(infoOf(m)); setDraft(toDraft(m)); } })
      .catch((e) => { if (active) setLoadError(errorText(e, "Không tải được vai trò")); });
    return () => { active = false; };
  }, [roleId, site]);

  const role = matrix?.role ?? null;
  const readOnly = !can(site.editPerm) || (!!role && site.locked(role));
  const dirty = !!matrix && !readOnly && (isDirty(matrix, draft) || JSON.stringify(info) !== JSON.stringify(infoOf(matrix)));

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  function back() {
    if (dirty && !window.confirm("Thay đổi chưa lưu sẽ mất. Quay lại?")) return;
    navigate(site.basePath);
  }

  async function save() {
    if (!matrix) return;
    setBusy(true);
    setError(null);
    try {
      const input: RoleInput = { ...info, code: info.code.trim(), name: info.name.trim(), rows: toRows(matrix, draft) };
      if (roleId == null) await site.api.create(input);
      else await site.api.update(roleId, input);
      toast(roleId == null ? "Đã tạo vai trò" : "Đã lưu, có hiệu lực ngay");
      navigate(site.basePath);
    } catch (e) {
      setError(errorText(e, "Không lưu được vai trò"));
      setBusy(false);
    }
  }

  const title = roleId == null ? site.createTitle : readOnly ? `Vai trò ${role?.name ?? ""}` : `Sửa vai trò ${role?.name ?? ""}`;
  return (
    <RecruiterLayout active={site.nav}>
      <div className="page-head">
        <div>
          <p className="kicker"><Link to={site.basePath} onClick={(e) => { e.preventDefault(); back(); }}>← Vai trò & ma trận</Link></p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>{title}</h1>
          {role ? <p className="muted">{SCOPE_LABEL[role.scope]} · khu {PORTAL_LABEL[role.portal]} · {role.userCount} tài khoản</p>
            : <p className="muted">{site.createHint}</p>}
        </div>
      </div>
      {loadError ? <div className="note note-warn" role="alert">{loadError}</div> : !matrix ? <Loading variant="block" label="Đang tải…" /> : (
        <form style={{ display: "flex", flexDirection: "column", gap: 20 }} onSubmit={(e) => { e.preventDefault(); void save(); }}>
          <section className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <h2 style={{ fontSize: 20 }}>Thông tin vai trò</h2>
            <div className="row" style={{ gap: 12, alignItems: "flex-end", flexWrap: "wrap" }}>
              <label className="small" style={{ flex: "1 1 180px" }}>Mã
                <input className="input" required maxLength={64} pattern="[A-Z][A-Z0-9_]*" placeholder="HR" disabled={readOnly || roleId != null}
                  value={info.code} onChange={(e) => setInfo({ ...info, code: e.target.value.toUpperCase() })} />
              </label>
              <label className="small" style={{ flex: "1 1 220px" }}>Tên
                <input className="input" required maxLength={100} disabled={readOnly} value={info.name}
                  onChange={(e) => setInfo({ ...info, name: e.target.value })} />
              </label>
              <label className="small" style={{ flex: "2 1 280px" }}>Mô tả
                <input className="input" maxLength={255} disabled={readOnly} value={info.description ?? ""}
                  onChange={(e) => setInfo({ ...info, description: e.target.value })} />
              </label>
              <label className="small" style={{ width: 190 }}>Trạng thái
                <select className="input" disabled={readOnly} value={info.status}
                  onChange={(e) => setInfo({ ...info, status: e.target.value as Info["status"] })}>
                  <option value="ACTIVE">Đang dùng</option>
                  <option value="HIDDEN">Ẩn (không cấp quyền)</option>
                </select>
              </label>
            </div>
          </section>
          <section style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <h2 style={{ fontSize: 20 }}>Ma trận phân quyền</h2>
            <p className="small muted">Tick thêm/sửa hoặc xoá sẽ tự tick xem.
              {role && role.userCount > 0 ? ` Thay đổi áp dụng ngay cho ${role.userCount} tài khoản đang có vai trò này.` : ""}</p>
            <PermissionMatrix matrix={matrix} draft={draft} readOnly={readOnly} onChange={setDraft} />
          </section>
          {error ? <div className="note note-warn small" role="alert">{error}</div> : null}
          <div className="row" style={{ gap: 8, justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-g" disabled={busy} onClick={back}>{readOnly ? "Quay lại" : "Huỷ"}</button>
            {readOnly ? null : (
              <button type="submit" className="btn btn-p" disabled={busy || (roleId != null && !dirty)}>{busy ? "Đang lưu…" : "Lưu"}</button>
            )}
          </div>
        </form>
      )}
    </RecruiterLayout>
  );
}
