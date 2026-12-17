import { useCallback, useEffect, useState } from "react";
import { Can, EmptyNote, Pager, RecruiterLayout, Loading } from "../../components/common";
import { adminApi, ApiError, type AdminUserDto, type PageDto } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { AssignRolesDialog } from "./AssignRolesDialog";
import { CreateAdminDialog } from "./CreateAdminDialog";
import { initials, shortDate } from "../../utils/format";

const ROLE_LABEL: Record<string, string> = { CANDIDATE: "Ứng viên", COMPANY: "Công ty", SYSTEM: "Quản trị nền tảng" };
const STATUS: Record<string, { label: string; cls: string }> = {
  ACTIVE: { label: "Hoạt động", cls: "badge b-ok" },
  INACTIVE: { label: "Không hoạt động", cls: "badge b-plain" },
  BANNED: { label: "Bị khoá", cls: "badge b-danger" },
};

/** Quản trị người dùng: gán quyền, gửi liên kết đặt lại mật khẩu, khoá / mở khoá. */
export function AdminUsersPage() {
  const { toast } = useToast();
  const { user: me, refreshUser } = useAuth();
  const superAdmin = me?.roles?.includes("SUPER_ADMIN") ?? false;
  const [creating, setCreating] = useState(false);
  const [assigning, setAssigning] = useState<AdminUserDto | null>(null);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(0);
  const [data, setData] = useState<PageDto<AdminUserDto> | null>(null);
  const [lockingId, setLockingId] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    adminApi.users({ q, status, page }).then(setData)
      .catch((e) => toast(e instanceof ApiError ? e.message : "Không tải được người dùng"));
  }, [q, status, page, toast]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  async function lock(id: number) {
    if (!reason.trim()) { toast("Nhập lý do khoá"); return; }
    setBusy(true);
    try {
      await adminApi.lock(id, reason.trim());
      toast("Đã khoá tài khoản");
      setLockingId(null); setReason(""); load();
    } catch (e) {
      toast(e instanceof ApiError ? e.message : "Không khoá được");
    } finally { setBusy(false); }
  }

  async function resetPassword(u: AdminUserDto) {
    if (!window.confirm(`Gửi liên kết đặt lại mật khẩu tới ${u.email}?`)) return;
    setBusy(true);
    try {
      await adminApi.resetPassword(u.id);
      toast("Đã gửi liên kết đặt lại mật khẩu");
    } catch (e) {
      toast(e instanceof ApiError ? e.message : "Không gửi được liên kết");
    } finally { setBusy(false); }
  }

  async function unlock(id: number) {
    setBusy(true);
    try {
      await adminApi.unlock(id);
      toast("Đã mở khoá");
      load();
    } catch (e) {
      toast(e instanceof ApiError ? e.message : "Không mở khoá được");
    } finally { setBusy(false); }
  }

  return (
    <RecruiterLayout active="users">
      <div className="page-head" style={{ marginBottom: 0 }}>
        <div>
          <h1 style={{ fontSize: 32 }}>Người dùng</h1>
          <p className="muted">{data ? `${data.totalElements} tài khoản` : "Đang tải…"}</p>
        </div>
        {superAdmin ? (
          <Can perm="SYS_USERS:EDIT">
            <button type="button" className="btn btn-p" onClick={() => setCreating(true)}>+ Thêm quản trị viên</button>
          </Can>
        ) : null}
      </div>
      <div className="row">
        <input className="input" type="search" placeholder="Tìm theo email hoặc họ tên" aria-label="Tìm người dùng"
          style={{ flex: "1 1 260px", maxWidth: 360 }} value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} />
        <select className="input" aria-label="Trạng thái" style={{ width: "auto" }} value={status}
          onChange={(e) => { setStatus(e.target.value); setPage(0); }}>
          <option value="">Mọi trạng thái</option>
          <option value="ACTIVE">Hoạt động</option>
          <option value="BANNED">Bị khoá</option>
          <option value="INACTIVE">Không hoạt động</option>
        </select>
      </div>
      {!data ? (
        <Loading variant="block" label="Đang tải…" />
      ) : data.content.length === 0 ? (
        <EmptyNote>Không có người dùng phù hợp.</EmptyNote>
      ) : (
        <div className="tbl-box">
          <table className="tbl admin-users-tbl">
            <thead><tr><th>Người dùng</th><th>Loại tài khoản</th><th>Vai trò</th><th>Xác thực email</th><th>Đăng ký</th><th>Trạng thái</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
            <tbody>
              {data.content.map((u) => {
                const st = STATUS[u.status] ?? { label: u.status, cls: "badge" };
                const self = me?.id === u.id;
                return (
                  <tr key={u.id}>
                    <td>
                      <div className="row" style={{ gap: 10, flexWrap: "nowrap" }}>
                        <span className="avatar">{initials(u.fullName)}</span>
                        <div style={{ minWidth: 0 }}>
                          <p style={{ fontWeight: 650 }}>{u.fullName}</p>
                          <p className="tiny muted">{u.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="small">{ROLE_LABEL[u.accountType] ?? u.accountType}</td>
                    <td className="small">{u.roles.length ? u.roles.join(", ") : <span className="muted">Chưa gán</span>}</td>
                    <td className="small">{u.emailVerified ? "Đã xác thực" : <span className="muted">Chưa xác thực</span>}</td>
                    <td className="small muted">{shortDate(u.createdAt)}</td>
                    <td>
                      <span className={st.cls}>{st.label}</span>
                      {u.lockedReason ? <p className="tiny muted" style={{ marginTop: 4 }}>{u.lockedReason}</p> : null}
                    </td>
                    <td style={{ minWidth: 220 }}>
                      <div className="row" style={{ gap: 6, justifyContent: "flex-end" }}>
                      <Can perm="SYS_USERS:EDIT">
                        {lockingId === u.id ? null : (
                          <>
                            <button type="button" className="btn btn-g btn-sm" disabled={busy} onClick={() => setAssigning(u)}>Gán quyền</button>
                            {u.status === "ACTIVE" ? (
                              <button type="button" className="btn btn-g btn-sm" disabled={busy} onClick={() => void resetPassword(u)}>Đặt lại mật khẩu</button>
                            ) : null}
                          </>
                        )}
                        {u.accountType === "SYSTEM" && !superAdmin ? null : u.status === "BANNED" ? (
                          <button type="button" className="btn btn-g btn-sm" disabled={busy} onClick={() => unlock(u.id)}>Mở khoá</button>
                        ) : self ? null : lockingId === u.id ? (
                          <div className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                            <input className="input" style={{ height: 36 }} placeholder="Lý do khoá" aria-label="Lý do khoá"
                              value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} />
                            <button type="button" className="btn btn-d btn-sm" disabled={busy} onClick={() => lock(u.id)}>Khoá</button>
                            <button type="button" className="btn btn-sm" onClick={() => { setLockingId(null); setReason(""); }}>Huỷ</button>
                          </div>
                        ) : (
                          <button type="button" className="btn btn-d btn-sm" onClick={() => { setLockingId(u.id); setReason(""); }}>Khoá</button>
                        )}
                      </Can>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {creating ? (
        <CreateAdminDialog onClose={() => setCreating(false)} onSaved={(u) => {
          toast(`Đã thêm quản trị viên, liên kết đặt mật khẩu được gửi tới ${u.email}`);
          setCreating(false);
          load();
        }} />
      ) : null}
      {assigning ? (
        <AssignRolesDialog load={adminApi.userRoles} save={adminApi.assignRoles} key={assigning.id} user={assigning} onClose={() => setAssigning(null)} onSaved={() => {
          toast("Đã gán quyền, có hiệu lực ngay");
          if (assigning.id === me?.id) void refreshUser();
          setAssigning(null);
          load();
        }} />
      ) : null}
      <Pager data={data} onPage={setPage} />
      <div className="note small">Khoá tài khoản sẽ chặn đăng nhập và đăng xuất người đó khỏi mọi thiết bị ngay lập tức.</div>
    </RecruiterLayout>
  );
}
