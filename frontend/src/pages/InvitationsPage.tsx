import { useEffect, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Brand, Loading } from "../components/common";
import { ApiError, invitationApi, type InvitationDto } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { accountPath, loginPath } from "../utils/account";

/** Lời mời vào công ty gửi tới email của mình: chấp nhận hoặc từ chối (specs/012). */
export function InvitationsPage() {
  const { user, loading, applySession, logout } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [items, setItems] = useState<InvitationDto[] | null>(null);
  const [busy, setBusy] = useState(false);
  const userId = user?.id;

  useEffect(() => {
    if (userId == null) return;
    let active = true;
    invitationApi.mine().then((list) => { if (active) setItems(list); })
      .catch((e) => { if (active) { setItems([]); toast(e instanceof ApiError ? e.message : "Không tải được lời mời"); } });
    return () => { active = false; };
  }, [userId, toast]);

  if (loading) return <main className="wrap page-hl"><Loading variant="page" label="Đang tải…" /></main>;
  if (!user) return <Navigate to={loginPath("/invitations")} replace />;

  async function accept(i: InvitationDto) {
    setBusy(true);
    try {
      const res = await invitationApi.accept(i.id);
      applySession(res);
      toast(`Bạn đã vào ${i.companyName}`);
      navigate(accountPath(res.user), { replace: true });
    } catch (e) {
      toast(e instanceof ApiError ? e.message : "Không chấp nhận được lời mời");
      setBusy(false);
    }
  }

  async function decline(i: InvitationDto) {
    if (!window.confirm(`Từ chối lời mời của ${i.companyName}?`)) return;
    setBusy(true);
    try {
      await invitationApi.decline(i.id);
      setItems((cur) => (cur ?? []).filter((x) => x.id !== i.id));
      toast("Đã từ chối lời mời");
    } catch (e) {
      toast(e instanceof ApiError ? e.message : "Không từ chối được lời mời");
    } finally {
      setBusy(false);
    }
  }

  const home = accountPath(user);
  return (
    <div className="auth-simple">
      <header className="wrap between" style={{ minHeight: 72 }}>
        <Brand to="/" />
        <button type="button" className="btn btn-g btn-sm" onClick={() => { logout(); navigate("/"); }}>Đăng xuất</button>
      </header>
      <main className="wrap" style={{ maxWidth: 720, display: "flex", flexDirection: "column", gap: 20, paddingTop: 40, paddingBottom: 64 }}>
        <div>
          <p className="kicker">{user.email}</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Lời mời vào công ty</h1>
        </div>
        {items === null ? <Loading label="Đang tải…" /> : items.length === 0 ? (
          <div className="card stack" style={{ gap: 8 }}>
            <p style={{ fontWeight: 650 }}>Không có lời mời nào đang chờ.</p>
            {user.accountType === "COMPANY" && user.companyId == null && user.roleChosen !== false && home === "/invitations"
              ? <p className="small muted">Bạn chưa thuộc công ty nào. Hãy nhờ quản trị viên công ty gửi lời mời tới email này.</p> : null}
          </div>
        ) : items.map((i) => (
          <section key={i.id} className="card stack" style={{ gap: 14 }}>
            <div>
              <h2 style={{ fontSize: 22 }}>{i.companyName}</h2>
              <p className="small muted">{i.invitedByName} mời bạn với vai trò {i.roles.map((r) => r.name).join(", ")}. Hết hạn {new Date(i.expiresAt).toLocaleDateString("vi-VN")}.</p>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <button type="button" className="btn btn-p" disabled={busy} onClick={() => void accept(i)}>Chấp nhận</button>
              <button type="button" className="btn btn-g" disabled={busy} onClick={() => void decline(i)}>Từ chối</button>
            </div>
          </section>
        ))}
        {home === "/invitations" ? null : (
          <button type="button" className="btn btn-g" style={{ alignSelf: "flex-start" }} onClick={() => navigate(home)}>
            {user.roleChosen === false ? "Bỏ qua, chọn loại tài khoản" : "Về trang chính"}
          </button>
        )}
      </main>
    </div>
  );
}
