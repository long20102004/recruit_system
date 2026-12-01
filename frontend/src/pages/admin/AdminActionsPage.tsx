import { useEffect, useState } from "react";
import { EmptyNote, RecruiterLayout, Table } from "../../components/common";
import { rbacApi, type ActionDto } from "../../api/client";
import { useToast } from "../../context/ToastContext";
import { errorText } from "./rbacLabels";

const MEANING: Record<string, string> = {
  VIEW: "Mở màn hình và gọi mọi API xem của màn hình.",
  EDIT: "Gọi mọi API thêm và sửa của màn hình. Tự kèm quyền xem.",
  DELETE: "Gọi mọi API xoá của màn hình. Tự kèm quyền xem.",
};

/** Loại hành động cố định, chỉ xem (specs/012). */
export function AdminActionsPage() {
  const { toast } = useToast();
  const [items, setItems] = useState<ActionDto[] | null>(null);

  useEffect(() => {
    rbacApi.actions().then(setItems).catch((e) => toast(errorText(e, "Không tải được hành động")));
  }, [toast]);

  return (
    <RecruiterLayout active="actions">
      <div className="page-head">
        <div>
          <p className="kicker">Phân quyền</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Hành động</h1>
          <p className="muted">Ba loại hành động cố định, dùng chung cho mọi màn hình.</p>
        </div>
      </div>
      {!items ? <EmptyNote>Đang tải…</EmptyNote> : (
        <Table>
          <thead><tr><th style={{ width: 60 }}>STT</th><th>Mã</th><th>Tên</th><th>Ý nghĩa</th></tr></thead>
          <tbody>
            {items.map((a, i) => (
              <tr key={a.code}><td>{i + 1}</td><td><code>{a.code}</code></td><td>{a.name}</td><td className="small muted">{MEANING[a.code]}</td></tr>
            ))}
          </tbody>
        </Table>
      )}
    </RecruiterLayout>
  );
}
