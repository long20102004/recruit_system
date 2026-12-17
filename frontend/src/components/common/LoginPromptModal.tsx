import { useEffect } from "react";
import { Button } from "./Button";
import { loginPath } from "../../utils/account";

export interface LoginPromptModalProps {
  /** Tên việc làm khách đang muốn ứng tuyển (hiện trong lời nhắc). */
  jobTitle?: string;
  /** Trang quay lại sau khi đăng nhập xong. */
  redirect: string;
  onClose: () => void;
}

/** Khách bấm "Ứng tuyển": hỏi đăng nhập, đăng ký hoặc đóng thay vì ép chuyển trang. */
export function LoginPromptModal({ jobTitle, redirect, onClose }: LoginPromptModalProps) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div style={{ position: "fixed", inset: 0, zIndex: 50, display: "grid", placeItems: "center", padding: 16 }}>
      <div className="scrim" style={{ position: "fixed" }} onClick={onClose} />
      <div className="modal stack" role="dialog" aria-modal="true" aria-labelledby="login-prompt-title"
        style={{ width: "min(460px, 100%)", gap: 16 }}>
        <div>
          <p className="kicker">Ứng tuyển</p>
          <h2 id="login-prompt-title" style={{ fontSize: 22, marginTop: 4 }}>Đăng nhập để ứng tuyển</h2>
        </div>
        <p className="muted">
          {jobTitle ? <>Bạn cần tài khoản ứng viên để nộp hồ sơ cho <strong>{jobTitle}</strong>.</> : "Bạn cần tài khoản ứng viên để nộp hồ sơ."}{" "}
          Đăng nhập nếu đã có tài khoản, hoặc đăng ký miễn phí.
        </p>
        <div className="row" style={{ justifyContent: "flex-end", gap: 10 }}>
          <Button variant="ghost" size="sm" onClick={onClose}>Đóng</Button>
          <Button variant="ghost" size="sm" to="/register">Đăng ký</Button>
          <Button variant="primary" size="sm" to={loginPath(redirect)}>Đăng nhập</Button>
        </div>
      </div>
    </div>
  );
}
