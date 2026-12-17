import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Brand, Button, CompanyInfoFields, Field, TextInput, Loading } from "../components/common";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { ApiError, invitationApi, type AccountType, type CompanyInfoInput } from "../api/client";
import { accountPath } from "../utils/account";
import { EMPTY_COMPANY_INFO } from "../utils/companyOptions";

export function ChooseRolePage() {
  const { user, loading, chooseRole } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [role, setRole] = useState<Exclude<AccountType, "SYSTEM">>("CANDIDATE");
  const [busy, setBusy] = useState(false);
  const [company, setCompany] = useState<CompanyInfoInput>(EMPTY_COMPANY_INFO);
  const [invited, setInvited] = useState(0);
  const userId = user?.id;

  useEffect(() => {
    if (userId == null) return;
    let active = true;
    invitationApi.mine().then((list) => { if (active) setInvited(list.length); }).catch(() => undefined);
    return () => { active = false; };
  }, [userId]);

  if (loading) return <main className="wrap page-hl"><Loading variant="page" label="Đang tải…" /></main>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.roleChosen !== false) return <Navigate to={accountPath(user)} replace />;

  async function onSubmit() {
    setBusy(true);
    try {
      const updated = await chooseRole(role, role === "COMPANY" ? company : undefined);
      toast("Đã lưu vai trò");
      navigate(accountPath(updated));
    } catch (e) {
      toast(e instanceof ApiError ? e.message : "Không lưu được vai trò");
    } finally {
      setBusy(false);
    }
  }

  const options: {
    value: Exclude<AccountType, "SYSTEM">;
    title: string;
    points: string[];
    icon: React.ReactNode;
  }[] = [
    {
      value: "CANDIDATE",
      title: "Tôi tìm việc",
      points: ["Tải CV, xem việc phù hợp", "Ứng tuyển và theo dõi đơn", "Luyện phỏng vấn theo JD"],
      icon: (
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <circle cx="12" cy="8" r="4" />
          <path d="M4 21c0-4 4-6 8-6s8 2 8 6" />
        </svg>
      ),
    },
    {
      value: "COMPANY",
      title: "Tôi tuyển dụng",
      points: ["Đăng tin, quản lý đơn ứng tuyển", "Xếp hạng ứng viên theo CV", "Xem kết quả phỏng vấn"],
      icon: (
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <rect x="3" y="7" width="18" height="13" rx="1" />
          <path d="M9 7V4h6v3" />
        </svg>
      ),
    },
  ];

  return (
    <div className="auth-simple">
      <header className="wrap" style={{ minHeight: 72, display: "flex", alignItems: "center" }}>
        <Brand to="/" />
      </header>
      <form
        className="wrap"
        style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center",
          gap: 28, paddingBottom: 64, textAlign: "center" }}
        onSubmit={(e) => {
          e.preventDefault();
          void onSubmit();
        }}
      >
        <div>
          <p className="kicker">Bước cuối · chỉ chọn một lần</p>
          <h1 style={{ fontSize: 40, marginTop: 8 }}>Bạn dùng HireLens để làm gì?</h1>
          <p className="muted" style={{ marginTop: 10 }}>
            Vai trò quyết định giao diện bạn thấy. Sau khi chọn sẽ không đổi được; cần đổi thì liên hệ quản trị viên.
          </p>
        </div>
        {invited > 0 ? (
          <div className="note">Bạn có {invited} lời mời vào công ty. <Link to="/invitations" style={{ fontWeight: 650, textDecoration: "underline" }}>Xem lời mời</Link></div>
        ) : null}
        <div role="radiogroup" aria-label="Chọn vai trò"
          style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 340px), 1fr))", gap: 20,
            width: "min(780px, 100%)", textAlign: "left" }}>
          {options.map((o) => {
            const on = role === o.value;
            return (
              <label key={o.value} className="card"
                style={{ padding: 28, display: "flex", flexDirection: "column", gap: 14, cursor: "pointer",
                  border: on ? "2px solid var(--brand)" : undefined, background: on ? "#f5f7fd" : undefined }}>
                <div className="between">
                  <span className="logo" style={{ color: on ? "var(--brand)" : "var(--ink-soft)",
                    background: on ? "var(--brand-soft)" : undefined }}>{o.icon}</span>
                  <input type="radio" name="role" checked={on} onChange={() => setRole(o.value)}
                    style={{ width: 20, height: 20, accentColor: "var(--brand)" }} />
                </div>
                <h3>{o.title}</h3>
                <ul style={{ margin: 0, paddingLeft: 18, color: "var(--ink-soft)", display: "grid", gap: 4, fontSize: 14 }}>
                  {o.points.map((p) => <li key={p}>{p}</li>)}
                </ul>
              </label>
            );
          })}
        </div>
        {role === "COMPANY" ? (
          <section className="card stack" style={{ gap: 16, padding: 28, width: "min(780px, 100%)", textAlign: "left" }}>
            <h3>Thông tin công ty</h3>
            <Field label="Số điện thoại *" htmlFor="cr-phone">
              <TextInput id="cr-phone" type="tel" required pattern="\+?[0-9 .\-]{8,20}" title="8–20 chữ số" placeholder="0901 234 567" autoComplete="tel"
                value={company.phone} onChange={(e) => setCompany({ ...company, phone: e.target.value })} />
            </Field>
            <CompanyInfoFields value={company} onChange={setCompany} />
          </section>
        ) : null}
        <Button variant="primary" type="submit" disabled={busy} style={{ minWidth: 260 }}>
          {busy ? "Đang lưu…" : "Tiếp tục"}
        </Button>
      </form>
    </div>
  );
}
