import { useEffect, useId, useRef, type ReactNode } from "react";

/** Popup chứa form thêm / sửa. Bấm ra ngoài không đóng để tránh mất dữ liệu đang nhập. */
export function FormDialog({ title, error, busy, onClose, onSubmit, children }: {
  title: string;
  error: string | null;
  busy: boolean;
  onClose: () => void;
  onSubmit: () => void;
  children: ReactNode;
}) {
  const titleId = useId();
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const opener = document.activeElement;
    formRef.current?.querySelector<HTMLElement>("input:not(:disabled), select:not(:disabled)")?.focus();
    return () => {
      if (opener instanceof HTMLElement) opener.focus();
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onClose]);

  return (
    <div className="cvt-dialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
      <div className="scrim" style={{ position: "fixed" }} />
      <form ref={formRef} className="modal stack cvt-modal-md" style={{ gap: 16 }}
        onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
        <div className="between" style={{ alignItems: "flex-start", flexWrap: "nowrap" }}>
          <h2 id={titleId} style={{ fontSize: 24 }}>{title}</h2>
          <button type="button" className="icon-btn" aria-label="Đóng" disabled={busy} onClick={onClose}>×</button>
        </div>
        {children}
        {error ? <div className="note note-warn small" role="alert">{error}</div> : null}
        <div className="row" style={{ gap: 8, justifyContent: "flex-end" }}>
          <button type="button" className="btn btn-g" disabled={busy} onClick={onClose}>Huỷ</button>
          <button type="submit" className="btn btn-p" disabled={busy}>{busy ? "Đang lưu…" : "Lưu"}</button>
        </div>
      </form>
    </div>
  );
}
