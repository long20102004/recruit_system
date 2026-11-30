import { useEffect, useState } from "react";
import type { UserRolesDto } from "../../api/client";
import { FormDialog } from "./FormDialog";
import { RolePicker } from "./RolePicker";
import { errorText } from "./rbacLabels";

/** Popup gán nhiều vai trò cho một tài khoản; quyền là hợp các vai trò (specs/012). */
export function AssignRolesDialog({ user, load, save, onClose, onSaved }: {
  user: { id: number; fullName: string; email: string };
  load: (userId: number) => Promise<UserRolesDto>;
  save: (userId: number, roleIds: number[]) => Promise<unknown>;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [data, setData] = useState<UserRolesDto | null>(null);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    load(user.id)
      .then((d) => { if (active) { setData(d); setPicked(new Set(d.assignedIds)); } })
      .catch((e) => { if (active) setError(errorText(e, "Không tải được vai trò")); });
    return () => { active = false; };
  }, [user.id, load]);

  async function submit() {
    if (picked.size === 0) { setError("Chọn ít nhất một vai trò"); return; }
    setBusy(true);
    setError(null);
    try {
      await save(user.id, [...picked]);
      onSaved();
    } catch (e) {
      setError(errorText(e, "Không gán được quyền"));
      setBusy(false);
    }
  }

  return (
    <FormDialog title="Gán quyền" error={error} busy={busy || !data} onClose={onClose} onSubmit={() => void submit()}>
      <p className="small muted">{user.fullName} · {user.email}. Quyền của tài khoản là tổng quyền của các vai trò được chọn.</p>
      <RolePicker roles={data?.roles ?? null} picked={picked} onChange={(next) => { setPicked(next); setError(null); }} />
    </FormDialog>
  );
}
