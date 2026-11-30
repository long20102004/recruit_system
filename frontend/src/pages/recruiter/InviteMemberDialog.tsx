import { useEffect, useState } from "react";
import { companyMemberApi, companyRoleApi, type InvitationDto, type RbacRoleDto } from "../../api/client";
import { FormDialog } from "../admin/FormDialog";
import { RolePicker } from "../admin/RolePicker";
import { errorText } from "../admin/rbacLabels";

/** Popup mời thành viên qua email, chọn một hoặc nhiều vai trò. */
export function InviteMemberDialog({ onClose, onSaved }: { onClose: () => void; onSaved: (invitation: InvitationDto) => void }) {
  const [email, setEmail] = useState("");
  const [roles, setRoles] = useState<RbacRoleDto[] | null>(null);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    companyRoleApi.list()
      .then((list) => { if (active) setRoles(list.filter((r) => r.status === "ACTIVE")); })
      .catch((e) => { if (active) setError(errorText(e, "Không tải được vai trò")); });
    return () => { active = false; };
  }, []);

  async function submit() {
    if (picked.size === 0) { setError("Chọn ít nhất một vai trò"); return; }
    setBusy(true);
    setError(null);
    try {
      onSaved(await companyMemberApi.invite(email.trim(), [...picked]));
    } catch (e) {
      setError(errorText(e, "Không gửi được lời mời"));
      setBusy(false);
    }
  }

  return (
    <FormDialog title="Mời thành viên" error={error} busy={busy || !roles} onClose={onClose} onSubmit={() => void submit()}>
      <label className="small">Email
        <input className="input" type="email" required maxLength={255} placeholder="ten@congty.vn" value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <p className="small muted">Lời mời có hiệu lực 7 ngày. Email chưa có tài khoản sẽ được hướng dẫn đăng ký; tài khoản ứng viên hoặc thuộc công ty khác không mời được.</p>
      <RolePicker roles={roles} picked={picked} onChange={(next) => { setPicked(next); setError(null); }} />
    </FormDialog>
  );
}
