import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { AuthAside, AuthForm, AuthPage, AuthPanel, Button, Field, TextInput, Loading } from "../components/common";
import { ApiError, invitationApi, PASSWORD_HINT, PASSWORD_RULE, type InvitationInfoDto } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { loginPath } from "../utils/account";

/** Trang đích của liên kết mời: /invitation?token=… */
export function InvitationPage() {
  const { user, loading, login, logout, register } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const token = useSearchParams()[0].get("token") ?? "";
  const [info, setInfo] = useState<InvitationInfoDto | null>(null);
  const [error, setError] = useState<string | null>(token ? null : "Liên kết không hợp lệ");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    invitationApi.byToken(token).then((i) => { if (active) setInfo(i); })
      .catch((e) => { if (active) setError(e instanceof ApiError ? e.message : "Không tải được lời mời"); });
    return () => { active = false; };
  }, [token]);

  if (loading || (!info && !error)) return <main className="wrap page-hl"><Loading variant="page" label="Đang tải…" /></main>;
  if (info && user && user.email.toLowerCase() === info.email) return <Navigate to="/invitations" replace />;

  async function onRegister() {
    if (!info) return;
    if (!PASSWORD_RULE.test(password)) { toast(PASSWORD_HINT); return; }
    if (password !== confirm) { toast("Mật khẩu nhập lại không khớp"); return; }
    setBusy(true);
    try {
      await register({ email: info.email, password, invitationToken: token });
      await login(info.email, password);
      navigate("/invitations", { replace: true });
    } catch (e) {
      toast(e instanceof ApiError ? e.message : "Không tạo được tài khoản");
      setBusy(false);
    }
  }

  return (
    <AuthPage>
      <AuthPanel>
        <AuthAside image="recruiter" kicker="Lời mời vào công ty" title={info ? info.companyName : "Lời mời"}
          description="Sau khi đăng nhập bằng đúng email được mời, bạn chấp nhận hoặc từ chối lời mời." />
        {!info ? (
          <AuthForm title="Lời mời không dùng được" subtitle={error ?? ""}>
            <p className="small muted">Hãy nhờ quản trị viên công ty gửi lại lời mời. <Link to="/">Về trang chủ</Link></p>
          </AuthForm>
        ) : user ? (
          <AuthForm title="Sai tài khoản" subtitle={<>Lời mời gửi tới <strong>{info.email}</strong>, bạn đang đăng nhập bằng {user.email}.</>}>
            <Button variant="primary" block onClick={logout}>Đăng xuất để dùng email được mời</Button>
          </AuthForm>
        ) : info.hasAccount ? (
          <AuthForm title={`Tham gia ${info.companyName}`} subtitle={<>Email <strong>{info.email}</strong> đã có tài khoản.</>}>
            <Button variant="primary" block to={loginPath("/invitations")}>Đăng nhập để trả lời</Button>
          </AuthForm>
        ) : (
          <AuthForm title={`Tham gia ${info.companyName}`} subtitle="Tạo mật khẩu để có tài khoản HireLens. Email coi như đã xác thực." onSubmit={onRegister}>
            <Field label="Email"><TextInput type="email" value={info.email} disabled /></Field>
            <Field label="Mật khẩu">
              <TextInput type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" minLength={8} maxLength={100} required />
            </Field>
            <Field label="Nhập lại mật khẩu">
              <TextInput type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" required />
            </Field>
            <p className="help">{PASSWORD_HINT}</p>
            <Button variant="primary" block type="submit" disabled={busy}>{busy ? "Đang tạo…" : "Tạo tài khoản"}</Button>
          </AuthForm>
        )}
      </AuthPanel>
    </AuthPage>
  );
}
