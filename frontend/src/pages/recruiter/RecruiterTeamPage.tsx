import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Can, EmptyNote, RecruiterLayout, Table, Loading } from "../../components/common";
import { companyMemberApi, companyMembershipApi, type InvitationDto, type InvitationStatus, type MemberDto } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { initials } from "../../utils/format";
import { AssignRolesDialog } from "../admin/AssignRolesDialog";
import { ListFilters } from "../admin/ListFilters";
import { matchText } from "../admin/listFilter";
import { errorText } from "../admin/rbacLabels";
import { InviteMemberDialog } from "./InviteMemberDialog";

const INVITE_LABEL: Record<InvitationStatus, { text: string; badge: string }> = {
  PENDING: { text: "Đang chờ", badge: "badge b-warn" },
  EXPIRED: { text: "Hết hạn", badge: "badge b-plain" },
  ACCEPTED: { text: "Đã chấp nhận", badge: "badge b-ok" },
  DECLINED: { text: "Đã từ chối", badge: "badge b-plain" },
  REVOKED: { text: "Đã huỷ", badge: "badge b-plain" },
};

/** Thành viên công ty và lời mời (specs/012). */
export function RecruiterTeamPage() {
  const { toast } = useToast();
  const { user, can, refreshUser } = useAuth();
  const navigate = useNavigate();
  const [members, setMembers] = useState<MemberDto[] | null>(null);
  const [invites, setInvites] = useState<InvitationDto[]>([]);
  const [company, setCompany] = useState<string>("");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [assigning, setAssigning] = useState<MemberDto | null>(null);
  const [inviting, setInviting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [keyword, setKeyword] = useState("");
  const [roleId, setRoleId] = useState("");
  const [inviteStatus, setInviteStatus] = useState("");

  const isAdmin = user?.roles?.includes("ADMIN") ?? false;

  const load = useCallback(() => {
    Promise.all([companyMemberApi.list(), companyMemberApi.invitations()])
      .then(([m, i]) => { setMembers(m); setInvites(i); })
      .catch((e) => setLoadError(errorText(e, "Không tải được danh sách thành viên")));
  }, []);
  useEffect(load, [load]);
  useEffect(() => {
    companyMembershipApi.mine().then((c) => setCompany(c[0]?.name ?? "")).catch(() => undefined);
  }, []);

  const usedRoles = [...new Map((members ?? []).flatMap((m) => m.roles).map((r) => [r.id, r.name])).entries()];
  const rows = (members ?? []).filter((m) => matchText(keyword, m.fullName, m.email)
    && (!roleId || m.roles.some((r) => String(r.id) === roleId)));
  const inviteRows = invites.filter((i) => !inviteStatus || i.status === inviteStatus);

  async function run(action: () => Promise<unknown>, done: string, failed: string) {
    setBusy(true);
    try {
      await action();
      toast(done);
      load();
    } catch (e) {
      toast(errorText(e, failed));
    } finally {
      setBusy(false);
    }
  }

  async function leave() {
    if (!window.confirm(`Rời ${company || "công ty"}? Bạn sẽ mất quyền truy cập mọi dữ liệu của công ty này.`)) return;
    setBusy(true);
    try {
      await companyMembershipApi.leave();
      await refreshUser();
      navigate("/invitations");
    } catch (e) {
      toast(errorText(e, "Không rời được công ty"));
      setBusy(false);
    }
  }

  return (
    <RecruiterLayout active="team">
      <div className="page-head">
        <div>
          <p className="kicker">{company || "Công ty"}</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Thành viên</h1>
          <p className="muted">Mọi thành viên xem dữ liệu chung của công ty; thao tác được theo vai trò.</p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <button type="button" className="btn btn-g" disabled={busy} onClick={() => void leave()}>Rời công ty</button>
          <Can perm="COM_MEMBERS:EDIT">
            <button type="button" className="btn btn-p" onClick={() => setInviting(true)}>+ Mời thành viên</button>
          </Can>
        </div>
      </div>

      {loadError ? <div className="note note-warn" role="alert">{loadError}</div> : !members ? <Loading variant="block" label="Đang tải…" /> : (
        <>
          <ListFilters keyword={keyword} onKeyword={setKeyword} placeholder="Tìm theo tên hoặc email" shown={rows.length} total={members.length}
            onClear={() => { setKeyword(""); setRoleId(""); }}
            filters={[{ label: "Vai trò", value: roleId, onChange: setRoleId, options: usedRoles.map(([id, name]) => ({ value: String(id), label: name })) }]} />
          {rows.length === 0 ? <EmptyNote>Không có thành viên phù hợp.</EmptyNote> : (
            <Table>
              <thead><tr><th>Thành viên</th><th>Vai trò</th><th>Trạng thái</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
              <tbody>
                {rows.map((m) => {
                  const manageable = !m.admin || isAdmin;
                  return (
                    <tr key={m.id}>
                      <td>
                        <div className="row" style={{ gap: 10, flexWrap: "nowrap" }}>
                          <span className="avatar">{initials(m.fullName)}</span>
                          <div>
                            <p style={{ fontWeight: 650 }}>{m.fullName}{m.self ? <span className="tiny muted"> (bạn)</span> : null}</p>
                            <p className="tiny muted">{m.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="small">{m.roles.map((r) => r.name).join(", ") || <span className="muted">Chưa có vai trò</span>}</td>
                      <td><span className={m.status === "ACTIVE" ? "badge b-ok" : "badge b-danger"}>{m.status === "ACTIVE" ? "Hoạt động" : "Bị khoá"}</span></td>
                      <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                        {manageable ? (
                          <>
                            <Can perm="COM_MEMBERS:EDIT">
                              <button type="button" className="btn btn-g btn-sm" onClick={() => setAssigning(m)}>Gán quyền</button>
                            </Can>{" "}
                            {m.self ? null : (
                              <Can perm="COM_MEMBERS:DELETE">
                                <button type="button" className="btn btn-d btn-sm" disabled={busy} onClick={() => {
                                  if (window.confirm(`Gỡ ${m.fullName} khỏi công ty? Người này mất quyền ngay.`)) {
                                    void run(() => companyMemberApi.remove(m.id), "Đã gỡ thành viên", "Không gỡ được thành viên");
                                  }
                                }}>Gỡ</button>
                              </Can>
                            )}
                          </>
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </Table>
          )}

          <section className="stack" style={{ gap: 10 }}>
            <div className="between">
              <h2 style={{ fontSize: 20 }}>Lời mời</h2>
              <select className="input" aria-label="Trạng thái lời mời" style={{ width: "auto" }} value={inviteStatus} onChange={(e) => setInviteStatus(e.target.value)}>
                <option value="">Trạng thái: Tất cả</option>
                {(Object.keys(INVITE_LABEL) as InvitationStatus[]).map((s) => <option key={s} value={s}>Trạng thái: {INVITE_LABEL[s].text}</option>)}
              </select>
            </div>
            {inviteRows.length === 0 ? <EmptyNote>Không có lời mời nào.</EmptyNote> : (
              <Table style={{ minWidth: 640 }}>
                <thead><tr><th>Email</th><th>Vai trò</th><th>Mời bởi</th><th>Hết hạn</th><th>Trạng thái</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
                <tbody>
                  {inviteRows.map((i) => {
                    const open = i.status === "PENDING" || i.status === "EXPIRED";
                    return (
                      <tr key={i.id}>
                        <td>{i.email}</td>
                        <td className="small">{i.roles.map((r) => r.name).join(", ")}</td>
                        <td className="small">{i.invitedByName}</td>
                        <td className="small">{new Date(i.expiresAt).toLocaleDateString("vi-VN")}</td>
                        <td><span className={INVITE_LABEL[i.status].badge}>{INVITE_LABEL[i.status].text}</span></td>
                        <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                          {open && can("COM_MEMBERS:EDIT") ? (
                            <button type="button" className="btn btn-g btn-sm" disabled={busy}
                              onClick={() => void run(() => companyMemberApi.resend(i.id), `Đã gửi lại lời mời tới ${i.email}`, "Không gửi lại được")}>Gửi lại</button>
                          ) : null}{" "}
                          {open && can("COM_MEMBERS:DELETE") ? (
                            <button type="button" className="btn btn-d btn-sm" disabled={busy}
                              onClick={() => void run(() => companyMemberApi.revoke(i.id), "Đã huỷ lời mời", "Không huỷ được")}>Huỷ</button>
                          ) : null}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </Table>
            )}
          </section>
        </>
      )}
      {inviting ? (
        <InviteMemberDialog onClose={() => setInviting(false)} onSaved={(i) => {
          setInviting(false);
          toast(`Đã gửi lời mời tới ${i.email}`);
          load();
        }} />
      ) : null}
      {assigning ? (
        <AssignRolesDialog user={assigning} load={companyMemberApi.roles} save={companyMemberApi.assignRoles}
          onClose={() => setAssigning(null)} onSaved={() => {
            toast("Đã gán quyền, có hiệu lực ngay");
            if (assigning.self) void refreshUser();
            setAssigning(null);
            load();
          }} />
      ) : null}
    </RecruiterLayout>
  );
}
