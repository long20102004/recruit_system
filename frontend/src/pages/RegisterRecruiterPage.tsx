import { useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { AuthAside, AuthForm, AuthPage, AuthPanel, Button, CompanyInfoFields, Field, ResendVerificationButton, TextInput } from "../components/common";
import { ApiError, authApi, PASSWORD_HINT, PASSWORD_RULE, type CompanyInfoInput } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { accountPath } from "../utils/account";
import { EMPTY_COMPANY_INFO } from "../utils/companyOptions";

const POINTS = [
  "Đăng ký tài khoản và khai thông tin công ty",
  "Xác thực email rồi vào dùng ngay, soạn tin ở dạng nháp",
  "Nộp mã số thuế, giấy phép; được duyệt là đăng tin và nhận hồ sơ",
  "Mời đồng nghiệp vào công ty và phân quyền theo vai trò",
];

/** Đăng ký nhà tuyển dụng: tài khoản và thông tin công ty trên một form (specs/013). */
export function RegisterRecruiterPage() {
  const { user, loading } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [company, setCompany] = useState<CompanyInfoInput>(EMPTY_COMPANY_INFO);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);

  if (!loading && user) return <Navigate to={accountPath(user)} replace />;

  async function onSubmit() {
    if (!PASSWORD_RULE.test(password)) { setError(PASSWORD_HINT); return; }
    if (password !== confirm) { setError("Mật khẩu nhập lại không khớp"); return; }
    setBusy(true);
    setError(null);
    try {
      const res = await authApi.registerRecruiter({ fullName: fullName.trim(), email: email.trim(), password,
        company: { ...company, companyName: company.companyName.trim(), phone: company.phone.trim(), website: company.website.trim() } });
      setSentTo(res.email);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Không tạo được tài khoản");
    } finally {
      setBusy(false);
    }
  }

  if (sentTo) {
    return (
      <AuthPage>
        <AuthPanel>
          <AuthAside image="recruiter" kicker="Gần xong rồi" title="Kiểm tra hộp thư" description="Tài khoản chỉ đăng nhập được sau khi bạn xác thực email." />
          <AuthForm title="Xác thực email" subtitle={<>Đã gửi link xác thực tới <strong>{sentTo}</strong>. Bấm vào link trong email để kích hoạt tài khoản và tạo công ty. Link có hiệu lực 24 giờ.</>}>
            <ResendVerificationButton email={sentTo} />
            <p className="small muted" style={{ textAlign: "center" }}>
              Không thấy email? Kiểm tra thư mục spam rồi gửi lại.<br /><Link to="/login">Đến trang đăng nhập</Link>
            </p>
          </AuthForm>
        </AuthPanel>
      </AuthPage>
    );
  }

  return (
    <AuthPage>
      <AuthPanel>
        <AuthAside image="recruiter" kicker="Dành cho nhà tuyển dụng" title="Đăng và quản lý tin tuyển dụng ở một nơi." description="" points={POINTS} />
        <AuthForm wide title="Tạo tài khoản nhà tuyển dụng" subtitle={<>Đã có tài khoản? <Link to="/login" style={{ fontWeight: 650, textDecoration: "underline" }}>Đăng nhập</Link></>} onSubmit={() => void onSubmit()}>
          <div className="form-grid">
            <Field label="Họ tên *" htmlFor="rr-name">
              <TextInput id="rr-name" required maxLength={100} placeholder="Nguyễn Văn A" autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </Field>
            <Field label="Số điện thoại *" htmlFor="rr-phone">
              <TextInput id="rr-phone" type="tel" required pattern="\+?[0-9 .\-]{8,20}" title="8–20 chữ số" placeholder="0901 234 567" autoComplete="tel"
                value={company.phone} onChange={(e) => setCompany({ ...company, phone: e.target.value })} />
            </Field>
            <Field label="Email đăng nhập *" htmlFor="rr-email" className="span2">
              <TextInput id="rr-email" type="email" required maxLength={255} placeholder="ten@congty.vn" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Mật khẩu *" htmlFor="rr-password">
              <TextInput id="rr-password" type="password" required minLength={8} maxLength={100} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <Field label="Nhập lại mật khẩu *" htmlFor="rr-confirm">
              <TextInput id="rr-confirm" type="password" required autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            </Field>
          </div>
          <p className="help">{PASSWORD_HINT}</p>
          <h3 style={{ fontSize: 18, marginTop: 8 }}>Thông tin công ty</h3>
          <CompanyInfoFields value={company} onChange={setCompany} />
          {error ? <div className="note note-warn small" role="alert">{error}</div> : null}
          <Button variant="primary" block type="submit" disabled={busy}>{busy ? "Đang tạo…" : "Tạo tài khoản"}</Button>
          <p className="small muted" style={{ textAlign: "center" }}>
            Công ty đã có trên HireLens? Hãy nhờ quản trị viên công ty mời bạn.<br />
            Bạn tìm việc? <Link to="/register" style={{ fontWeight: 650, textDecoration: "underline" }}>Đăng ký ứng viên</Link>
          </p>
        </AuthForm>
      </AuthPanel>
    </AuthPage>
  );
}
