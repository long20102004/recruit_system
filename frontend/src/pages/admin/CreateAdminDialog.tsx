import { useState } from "react";
import { adminApi, type AdminUserDto } from "../../api/client";
import { FormDialog } from "./FormDialog";
import { errorText } from "./rbacLabels";

/** Popup thêm quản trị viên nền tảng (specs/012). */
export function CreateAdminDialog({ onClose, onSaved }: { onClose: () => void; onSaved: (user: AdminUserDto) => void }) {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onSaved(await adminApi.createAdmin(fullName.trim(), email.trim()));
    } catch (e) {
      setError(errorText(e, "Không thêm được quản trị viên"));
      setBusy(false);
    }
  }

  return (
    <FormDialog title="Thêm quản trị viên" error={error} busy={busy} onClose={onClose} onSubmit={() => void save()}>
      <div className="note small">
        Người này sẽ có toàn bộ quyền quản trị nền tảng. Dùng email riêng chưa có tài khoản HireLens; hệ thống gửi liên kết để họ tự đặt mật khẩu.
      </div>
      <label className="small">Họ tên
        <input className="input" required maxLength={255} value={fullName} onChange={(e) => setFullName(e.target.value)} />
      </label>
      <label className="small">Email
        <input className="input" type="email" required maxLength={255} value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
    </FormDialog>
  );
}
