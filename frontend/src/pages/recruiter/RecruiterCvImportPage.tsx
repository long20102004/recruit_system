import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { cvImportsApi } from "../../api/client";
import { Button, EmptyNote, PageHead, Panel, RecruiterLayout } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import type { CvImportBatchDto, CvImportRunStatus } from "../../types";

function dateLabel(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString("vi-VN") : "Chưa có";
}

function runStatusLabel(status: CvImportRunStatus, doneJobs: number, totalJobs: number) {
  return ({ RUNNING: `Đang ghép ${doneJobs}/${totalJobs} tin`, DONE: "Hoàn tất", PARTIAL: "Hoàn tất một phần", FAILED: "Lỗi" } as const)[status];
}

export function RecruiterCvImportPage() {
  const { can } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [batches, setBatches] = useState<CvImportBatchDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [name, setName] = useState("");
  const [consent, setConsent] = useState(false);
  const [creating, setCreating] = useState(false);
  const totals = batches.reduce((sum, batch) => ({
    ready: sum.ready + batch.readyCount,
    processing: sum.processing + batch.processingCount,
    failed: sum.failed + batch.failedCount,
  }), { ready: 0, processing: 0, failed: 0 });

  const loadBatches = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const page = await cvImportsApi.list({ page: 0, size: 100 });
      setBatches(page.content);
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : "Không tải được danh sách đợt.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadBatches(); }, [loadBatches]);

  async function createBatch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim() || !consent) return;
    setCreating(true);
    try {
      const batch = await cvImportsApi.create(name.trim(), consent);
      toast("Đã tạo đợt nhập CV.");
      navigate(`/recruiter/cv-imports/${batch.id}`);
    } catch (error) {
      toast(error instanceof Error ? error.message : "Không tạo được đợt nhập CV.");
    } finally {
      setCreating(false);
    }
  }

  return (
    <RecruiterLayout active="cvImport">
      <PageHead
        title="Nhập CV hàng loạt"
        description="Tải CV nhận qua email, hệ thống đọc và ghép với mọi tin đang mở của công ty."
        actions={can("COM_CV_IMPORT:EDIT") ? <Button variant="primary" onClick={() => setModalOpen(true)}>+ Tạo đợt mới</Button> : undefined}
      />
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 16, marginBottom: 28 }}>
        {[
          { label: "Đợt đã tải", value: batches.length, color: "var(--ink)" },
          { label: "CV sẵn sàng", value: totals.ready, color: "var(--ok)" },
          { label: "Đang xử lý", value: totals.processing, color: "var(--gold)" },
          { label: "CV lỗi cần xem", value: totals.failed, color: "var(--danger)" },
        ].map((stat) => (
          <div key={stat.label} className="card" style={{ padding: "16px 20px" }}>
            <div className="tiny muted" style={{ textTransform: "uppercase", letterSpacing: ".06em" }}>{stat.label}</div>
            <div style={{ font: "700 30px var(--font-display)", color: stat.color }}>{loading || loadError ? "—" : stat.value}</div>
          </div>
        ))}
      </div>
      {loading || loadError || batches.length === 0 ? <Panel>
        {loading ? <p className="muted" role="status">Đang tải danh sách đợt…</p> : null}
        {!loading && loadError ? (
          <div role="alert"><p>{loadError}</p><Button variant="soft" onClick={() => void loadBatches()}>Thử tải lại</Button></div>
        ) : null}
        {!loading && !loadError && batches.length === 0 ? <EmptyNote>Chưa có đợt nhập CV nào.</EmptyNote> : null}
      </Panel> : null}
        {!loading && !loadError && batches.length > 0 ? (
          <div className="tbl-box">
            <table className="tbl" style={{ minWidth: 860 }}>
              <thead><tr><th>Đợt nhập</th><th>Người tạo</th><th>Tình trạng CV</th><th>Lần ghép gần nhất</th><th style={{ textAlign: "right" }}>Thao tác</th></tr></thead>
              <tbody>{batches.map((batch) => (
                <tr key={batch.id}>
                  <td><Link to={`/recruiter/cv-imports/${batch.id}`} style={{ color: "var(--brand)", fontWeight: 650, fontSize: 15 }}>{batch.name}</Link><div className="small muted" style={{ marginTop: 4 }}>{batch.itemCount}/50 CV · tạo {dateLabel(batch.createdAt)}</div></td>
                  <td>{batch.createdByName ?? `Người dùng #${batch.createdById}`}</td>
                  <td style={{ minWidth: 240 }}>
                    <div aria-hidden="true" style={{ display: "flex", height: 6, width: 200, background: "var(--sky)", overflow: "hidden" }}>
                      {[{ count: batch.readyCount, color: "var(--ok)" }, { count: batch.processingCount, color: "var(--gold)" }, { count: batch.failedCount, color: "var(--danger)" }].map((part) => <div key={part.color} style={{ width: `${batch.itemCount ? part.count / batch.itemCount * 100 : 0}%`, background: part.color }} />)}
                    </div>
                    <div className="small" style={{ marginTop: 6, color: "var(--ink-soft)" }}>{batch.readyCount} sẵn sàng · {batch.failedCount} lỗi · {batch.processingCount} đang xử lý</div>
                  </td>
                  <td>
                    <span className={`badge b-plain ${batch.latestRun ? ({ RUNNING: "b-brand", DONE: "b-ok", PARTIAL: "b-gold", FAILED: "b-danger" } as const)[batch.latestRun.status] : ""}`}>
                      {batch.latestRun ? runStatusLabel(batch.latestRun.status, batch.latestRun.doneJobs, batch.latestRun.totalJobs) : "Chưa chạy"}
                    </span>
                    {batch.latestRun ? <div className="small muted" style={{ marginTop: 4 }}>{batch.latestRun.status === "RUNNING" ? "Bắt đầu " : ""}{dateLabel(batch.latestRun.finishedAt ?? batch.latestRun.startedAt)}</div> : null}
                  </td>
                  <td style={{ textAlign: "right" }}><Link className="btn btn-g" to={`/recruiter/cv-imports/${batch.id}`}>Mở đợt →</Link></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : null}

      {modalOpen ? (
        <div style={{ position: "fixed", inset: 0, zIndex: 100, display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }}>
          <div className="scrim" onClick={() => !creating && setModalOpen(false)} />
          <form className="modal stack" role="dialog" aria-modal="true" aria-labelledby="cv-import-title" onSubmit={createBatch} style={{ gap: 18 }}>
            <h2 id="cv-import-title">Tạo đợt nhập CV</h2>
            <label className="field"><span className="lbl">Tên đợt</span>
              <input className="input" autoFocus required maxLength={255} value={name} onChange={(event) => setName(event.target.value)} placeholder="Ví dụ: Tuyển dụng tháng 12" />
            </label>
            <p className="small muted">Mỗi đợt nhận tối đa 50 file PDF, thêm dần được. CV tự xoá sau 90 ngày kể từ ngày tải. CV nhập không tạo tài khoản hay đơn ứng tuyển.</p>
            <label style={{ display: "flex", alignItems: "flex-start", gap: 10, padding: "12px 14px", background: "var(--gold-soft)", fontSize: 14 }}>
              <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} style={{ width: 18, height: 18, marginTop: 2, flex: "0 0 auto" }} />
              <span>Tôi xác nhận các ứng viên trong đợt này đã đồng ý để công ty lưu và đánh giá CV của họ.</span>
            </label>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
              <Button type="button" variant="soft" disabled={creating} onClick={() => setModalOpen(false)}>Hủy</Button>
              <Button type="submit" variant="primary" disabled={creating || !name.trim() || !consent}>{creating ? "Đang tạo…" : "Tạo và tải CV"}</Button>
            </div>
          </form>
        </div>
      ) : null}
    </RecruiterLayout>
  );
}
