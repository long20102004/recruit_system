import { useEffect, useRef, useState } from "react";
import { Button, EmptyNote, Loading, Table } from "../../components/common";
import { questionBankApi, type QuestionImportResult } from "../../api/questionBank";

export function QuestionImportModal({ onClose, onImported }: { onClose: () => void; onImported: (count: number) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<QuestionImportResult | null>(null);
  const [approve, setApprove] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  const active = useRef(true);

  useEffect(() => {
    active.current = true;
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => { active.current = false; window.removeEventListener("keydown", onKey); };
  }, [onClose]);

  async function check(next: File | null) {
    setFile(next);
    setResult(null);
    setError("");
    if (!next) return;
    if (!next.name.toLowerCase().endsWith(".xlsx")) { setError("Chọn file .xlsx"); return; }
    if (next.size > 2 * 1024 * 1024) { setError("File tối đa 2 MB"); return; }
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    try {
      const data = await questionBankApi.importFile(next, true, false);
      if (active.current) setResult(data);
    } catch (err) {
      if (active.current) setError(err instanceof Error ? err.message : "Không kiểm tra được file");
    } finally {
      lock.current = false;
      if (active.current) setBusy(false);
    }
  }

  async function submit() {
    if (lock.current || !file || !result || result.errors.length || !result.total) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      const data = await questionBankApi.importFile(file, false, approve);
      if (data.errors.length) { if (active.current) setResult(data); }
      else onImported(data.imported);
    } catch (err) {
      if (active.current) setError(err instanceof Error ? err.message : "Không nhập được câu hỏi");
    } finally {
      lock.current = false;
      if (active.current) setBusy(false);
    }
  }

  async function download() {
    try { await questionBankApi.downloadTemplate(); }
    catch (err) { if (active.current) setError(err instanceof Error ? err.message : "Không tải được file mẫu"); }
  }

  return (
    <div style={{ position: "fixed", inset: 0, zIndex: 100, display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }}>
      <div className="scrim" onClick={onClose} />
      <div className="modal stack" role="dialog" aria-modal="true" aria-labelledby="question-import-title" style={{ gap: 16, width: "100%", maxWidth: 720, maxHeight: "90vh", overflowY: "auto" }}>
        <h2 id="question-import-title">Nhập câu hỏi từ Excel</h2>
        <div><Button variant="soft" onClick={() => void download()}>Tải file mẫu</Button></div>
        <label className="field"><span className="lbl">File .xlsx (tối đa 2 MB)</span>
          <input className="input" type="file" accept=".xlsx" disabled={busy}
            /* Xoá giá trị cũ để chọn lại đúng file vừa sửa vẫn kiểm tra lại. */
            onClick={(event) => { event.currentTarget.value = ""; }} onChange={(event) => void check(event.target.files?.[0] ?? null)} />
        </label>
        {busy ? <Loading label="Đang xử lý…" /> : null}
        {error ? <p className="note note-warn small" role="alert">{error}</p> : null}
        {result ? <>
          <p className="small">Đã kiểm tra {result.total} câu · {result.errors.length} lỗi</p>
          {result.errors.length ? <Table style={{ minWidth: 520 }}>
            <thead><tr><th>Sheet</th><th>Dòng</th><th>Cột</th><th>Lỗi</th></tr></thead>
            <tbody>{result.errors.map((item, index) => <tr key={index}><td>{item.sheet}</td><td>{item.row ?? "—"}</td><td>{item.column}</td><td>{item.message}</td></tr>)}</tbody>
          </Table> : <EmptyNote>Không có lỗi.</EmptyNote>}
        </> : null}
        <label className="row" style={{ gap: 8 }}><input type="checkbox" checked={approve} disabled={busy} onChange={(event) => setApprove(event.target.checked)} /> Duyệt luôn</label>
        <div className="row" style={{ justifyContent: "flex-end", gap: 8 }}>
          <Button variant="soft" onClick={onClose}>Huỷ</Button>
          <Button variant="primary" disabled={busy || !file || !result || result.errors.length > 0 || result.total === 0} onClick={() => void submit()}>Nhập {result?.total ?? 0} câu</Button>
        </div>
      </div>
    </div>
  );
}
