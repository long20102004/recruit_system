import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { accountPath } from "../utils/account";

/** Đường dẫn không tồn tại: báo rõ thay vì chuyển lặng về trang chủ. */
export function NotFoundPage() {
  const { user } = useAuth();
  return (
    <main className="wrap page-hl" style={{ minHeight: "60vh", display: "grid", placeItems: "center", textAlign: "center" }}>
      <div className="stack" style={{ alignItems: "center", gap: 14 }}>
        <p className="disp" style={{ fontSize: 64, color: "var(--brand)" }}>404</p>
        <h1 style={{ fontSize: 28 }}>Không tìm thấy trang</h1>
        <p className="muted">Đường dẫn không tồn tại hoặc đã bị thay đổi.</p>
        <div className="row" style={{ gap: 10, justifyContent: "center" }}>
          <Link to={user ? accountPath(user) : "/"} className="btn btn-p">Về trang chủ</Link>
          <Link to="/jobs" className="btn btn-g">Xem việc làm</Link>
        </div>
      </div>
    </main>
  );
}
