import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ApiError, cvImportsApi } from "../../api/client";
import { Button, Chip, EmptyNote, PageHead, Panel, RecruiterLayout, Loading } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import type { CvImportBatchDetailDto, CvImportErrorCode, CvImportItemDto, CvImportItemStatus } from "../../types";
import { CvImportResults } from "./CvImportResults";

const errorLabels: Record<CvImportErrorCode, string> = {
  NOT_PDF: "Không phải file PDF hợp lệ",
  TOO_LARGE: "File vượt quá 10MB",
  TOO_MANY_PAGES: "File vượt quá 10 trang",
  NO_TEXT: "Không đọc được chữ (cần OCR)",
  TOO_LONG: "Nội dung CV quá dài",
  AI_BUSY: "Hệ thống AI đang bận",
  AI_ERROR: "Không trích xuất được nội dung CV",
  STORAGE_ERROR: "Lỗi lưu trữ file",
};
const statusLabels: Record<CvImportItemStatus, string> = {
  QUEUED: "Đang chờ", EXTRACTING: "Đang đọc", READY: "Sẵn sàng", FAILED: "Lỗi", DELETING: "Đang xoá",
};
type Upload = { id: number; file: File; status: "waiting" | "uploading" | "done" | "error"; message?: string; retryable?: boolean };
const uploadLabels: Record<Upload["status"], string> = { waiting: "Đang chờ", uploading: "Đang gửi", done: "Xong", error: "Lỗi" };
const fullMessage = "Đợt đã đủ 50 CV, hãy tạo đợt mới";
const listPath = "/recruiter/cv-imports";
const maxItems = 50;
const pageSize = 20;
const filters = [
  { key: "todo", label: "Cần xử lý" }, { key: "ready", label: "Sẵn sàng" },
  { key: "failed", label: "Lỗi" }, { key: "all", label: "Tất cả" },
] as const;
type Filter = typeof filters[number]["key"];
type ItemAction = "retry" | "remove";

function canRetry(item: CvImportItemDto) {
  return item.status === "FAILED" && item.errorCode !== "NOT_PDF" && item.errorCode !== "TOO_MANY_PAGES";
}

function searchText(value: string) {
  return value.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d");
}

export function RecruiterCvImportDetailPage() {
  const { id } = useParams();
  return <Detail key={id} id={Number(id)} />;
}

function Detail({ id }: { id: number }) {
  const { can } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const showResults = params.get("view") === "results";
  const canEdit = can("COM_CV_IMPORT:EDIT");
  const canDelete = can("COM_CV_IMPORT:DELETE");
  const [batch, setBatch] = useState<CvImportBatchDetailDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [notFound, setNotFound] = useState(false);
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [busyItems, setBusyItems] = useState<number[]>([]);
  const [bulkBusy, setBulkBusy] = useState(false);
  const [deletingBatch, setDeletingBatch] = useState(false);
  const [starting, setStarting] = useState(false);
  const [filter, setFilter] = useState<Filter>("todo");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<number[]>([]);
  const fileInput = useRef<HTMLInputElement>(null);
  const batchRef = useRef<CvImportBatchDetailDto | null>(null);
  const uploadsRef = useRef<Upload[]>([]);
  const nextId = useRef(0);
  const active = useRef(true);
  const requestId = useRef(0);
  const running = useRef(0);

  const updateUploads = useCallback((items: Upload[]) => {
    uploadsRef.current = items;
    if (active.current) setUploads(items);
  }, []);

  const loadDetail = useCallback(async () => {
    const request = ++requestId.current;
    try {
      const result = await cvImportsApi.detail(id);
      if (!active.current || request !== requestId.current) return;
      batchRef.current = result;
      setBatch(result);
      setNotFound(false);
      setLoadError("");
    } catch (error) {
      if (!active.current || request !== requestId.current) return;
      if (error instanceof ApiError && error.status === 404) {
        setNotFound(true);
        setBatch(null);
        batchRef.current = null;
      } else {
        setLoadError(error instanceof Error ? error.message : "Không tải được đợt nhập CV.");
      }
    } finally {
      if (active.current && request === requestId.current) setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    active.current = true;
    void Promise.resolve().then(() => { if (active.current) void loadDetail(); });
    return () => { active.current = false; };
  }, [loadDetail]);

  const needsPolling = batch?.items.some((item) => item.status === "QUEUED" || item.status === "EXTRACTING") || batch?.latestRun?.status === "RUNNING";
  useEffect(() => {
    if (!needsPolling) return;
    const timer = window.setInterval(() => void loadDetail(), 3000);
    return () => window.clearInterval(timer);
  }, [loadDetail, needsPolling]);

  const pump = useCallback(function pumpQueue() {
    while (active.current && running.current < 3) {
      const next = uploadsRef.current.find((entry) => entry.status === "waiting");
      if (!next) break;
      running.current++;
      updateUploads(uploadsRef.current.map((entry) => entry.id === next.id ? { ...entry, status: "uploading" } : entry));
      void (async () => {
        try {
          const item = await cvImportsApi.upload(id, next.file);
          if (!active.current) return;
          // Reserve the newly created slot immediately, before refreshing the batch.
          if (item.duplicateOfBatchId == null && batchRef.current) {
            batchRef.current = { ...batchRef.current, itemCount: batchRef.current.itemCount + 1 };
          }
          updateUploads(uploadsRef.current.map((entry) => entry.id === next.id ? {
            ...entry, status: "done", message: item.duplicateOfBatchId != null ? `Đã có ở đợt ${item.duplicateOfBatchName ?? item.duplicateOfBatchId}` : undefined,
          } : entry));
          await loadDetail();
        } catch (error) {
          if (!active.current) return;
          const retryable = !(error instanceof ApiError) || error.status === 409 || error.status >= 500;
          updateUploads(uploadsRef.current.map((entry) => entry.id === next.id ? {
            ...entry, status: "error", retryable,
            message: error instanceof ApiError ? error.message : "Không kết nối được máy chủ.",
          } : entry));
          if (error instanceof ApiError && error.status === 422) void loadDetail();
        } finally {
          running.current--;
          if (active.current) pumpQueue();
        }
      })();
    }
  }, [id, loadDetail, updateUploads]);

  const addFiles = useCallback((files: FileList | File[]) => {
    if (!batchRef.current || !canEdit) return;
    let slots = Math.max(0, maxItems - batchRef.current.itemCount - uploadsRef.current.filter((entry) => entry.status === "waiting" || entry.status === "uploading").length);
    const added: Upload[] = Array.from(files, (file) => {
      let message = "";
      if (!/\.pdf$/i.test(file.name)) message = "Chỉ chấp nhận file PDF (.pdf).";
      else if (file.size > 10 * 1024 * 1024) message = "File vượt quá 10MB.";
      else if (slots <= 0) message = fullMessage;
      else slots--;
      return { id: ++nextId.current, file, status: message ? "error" : "waiting", message };
    });
    updateUploads([...uploadsRef.current, ...added]);
    pump();
  }, [canEdit, pump, updateUploads]);

  const full = (batch?.itemCount ?? 0) >= maxItems;
  const acceptsDrop = Boolean(batch && canEdit && !full && !deletingBatch);
  useEffect(() => {
    function onDragOver(event: DragEvent) {
      if (!event.dataTransfer?.types.includes("Files")) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = acceptsDrop ? "copy" : "none";
    }
    function onDrop(event: DragEvent) {
      const files = event.dataTransfer?.files;
      if (!files?.length) return;
      event.preventDefault();
      if (acceptsDrop) addFiles(files);
    }
    window.addEventListener("dragover", onDragOver);
    window.addEventListener("drop", onDrop);
    return () => {
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("drop", onDrop);
    };
  }, [acceptsDrop, addFiles]);

  const pendingUploads = uploads.filter((entry) => entry.status === "waiting" || entry.status === "uploading").length;
  const failedUploads = uploads.filter((entry) => entry.status === "error").length;
  useEffect(() => {
    if (!uploads.length || pendingUploads || failedUploads) return;
    const timer = window.setTimeout(() => {
      if (uploadsRef.current === uploads) updateUploads([]);
    }, 8000);
    return () => window.clearTimeout(timer);
  }, [failedUploads, pendingUploads, updateUploads, uploads]);

  function retryUpload(upload: Upload) {
    const pending = uploadsRef.current.filter((entry) => entry.status === "waiting" || entry.status === "uploading").length;
    if (!batchRef.current || batchRef.current.itemCount + pending >= maxItems) {
      updateUploads(uploadsRef.current.map((entry) => entry.id === upload.id ? { ...entry, message: fullMessage } : entry));
      return;
    }
    updateUploads(uploadsRef.current.map((entry) => entry.id === upload.id ? { ...entry, status: "waiting", message: undefined } : entry));
    pump();
  }

  async function actOnItems(ids: number[], action: ItemAction, bulk = false) {
    if (!ids.length || bulkBusy || deletingBatch) return;
    if (bulk) setBulkBusy(true);
    setBusyItems((items) => [...items, ...ids]);
    const succeeded: number[] = [];
    try {
      for (const itemId of ids) {
        try {
          if (action === "retry") await cvImportsApi.retry(id, itemId);
          else await cvImportsApi.removeItem(id, itemId);
          succeeded.push(itemId);
        } catch (error) {
          if (active.current && !bulk) toast(error instanceof Error ? error.message : "Không thực hiện được thao tác.");
        }
      }
      if (!active.current) return;
      if (action === "remove") setSelected((items) => items.filter((itemId) => !succeeded.includes(itemId)));
      if (succeeded.length || bulk) await loadDetail();
      if (active.current && bulk) {
        toast(`${action === "remove" ? "Xoá" : "Thử lại"}: ${succeeded.length} thành công · ${ids.length - succeeded.length} lỗi.`);
      }
    } finally {
      if (active.current) {
        setBusyItems((items) => items.filter((itemId) => !ids.includes(itemId)));
        if (bulk) setBulkBusy(false);
      }
    }
  }

  function changeView(results: boolean) {
    const next = new URLSearchParams(params);
    if (results) next.set("view", "results");
    else next.delete("view");
    setParams(next);
  }

  async function startMatching() {
    setStarting(true);
    try {
      await cvImportsApi.match(id);
      await loadDetail();
      if (active.current && batchRef.current) changeView(true);
    } catch (error) {
      toast(error instanceof Error ? error.message : "Không chạy được matching.");
    } finally {
      if (active.current) setStarting(false);
    }
  }

  async function removeBatch() {
    if (!batch || !window.confirm(`Xoá đợt “${batch.name}” và toàn bộ CV trong đợt?`)) return;
    setDeletingBatch(true);
    try {
      await cvImportsApi.remove(id);
      if (active.current) navigate(listPath, { replace: true });
    } catch (error) {
      toast(error instanceof Error ? error.message : "Không xoá được đợt nhập CV.");
    } finally {
      if (active.current) setDeletingBatch(false);
    }
  }

  async function openFile(itemId: number) {
    try {
      const link = await cvImportsApi.fileLink(itemId);
      window.open(link.url, "_blank", "noopener,noreferrer");
    } catch (error) {
      toast(error instanceof Error ? error.message : "Không mở được file.");
    }
  }

  const runId = batch?.latestRun?.id;
  const runStatus = batch?.latestRun?.status;
  const [jobSummary, setJobSummary] = useState<{ runId: number; runStatus: string; count: number }>();
  useEffect(() => {
    if (runId == null || !runStatus || runStatus === "RUNNING") return;
    let alive = true;
    cvImportsApi.matchSummary(id)
      .then((jobs) => { if (alive) setJobSummary({ runId, runStatus, count: jobs.length }); })
      .catch(() => { if (alive) setJobSummary(undefined); });
    return () => { alive = false; };
  }, [id, runId, runStatus]);
  const jobCount = jobSummary && jobSummary.runId === runId && jobSummary.runStatus === runStatus ? jobSummary.count : 0;

  const items = batch?.items ?? [];
  const byFilter = {
    todo: items.filter((item) => item.status !== "READY"),
    ready: items.filter((item) => item.status === "READY"),
    failed: items.filter((item) => item.status === "FAILED"),
    all: items,
  };
  const query = searchText(search.trim());
  const filtered = byFilter[filter].filter((item) => [item.fullName, item.fileName, item.email]
    .some((value) => value != null && searchText(value).includes(query)));
  const lastPage = Math.max(0, Math.ceil(filtered.length / pageSize) - 1);
  const currentPage = Math.min(page, lastPage);
  const offset = currentPage * pageSize;
  const rows = filtered.slice(offset, offset + pageSize);
  const selectedIds = items.filter((item) => selected.includes(item.id)).map((item) => item.id);
  const pageIds = rows.map((item) => item.id);
  const allOnPageSelected = pageIds.length > 0 && pageIds.every((itemId) => selectedIds.includes(itemId));
  const someOnPageSelected = pageIds.some((itemId) => selectedIds.includes(itemId));
  // Chỉ thử lại hàng loạt lỗi hệ thống; các lỗi nội dung cần HR xem từng CV.
  const retryable = byFilter.failed.filter(({ errorCode }) => errorCode === "AI_BUSY" || errorCode === "AI_ERROR" || errorCode === "STORAGE_ERROR");
  const errors = new Map<CvImportErrorCode | null, number>();
  for (const item of byFilter.failed) errors.set(item.errorCode, (errors.get(item.errorCode) ?? 0) + 1);
  const itemActionsLocked = bulkBusy || deletingBatch;

  return <RecruiterLayout active="cvImport">
    <div className="cv-import-detail">
      <Link className="cv-import-back" to={listPath}>← Tất cả đợt nhập</Link>
      <PageHead
        title={batch?.name ?? "Chi tiết đợt nhập CV"}
        description={batch && <>{batch.createdByName ?? `Người dùng #${batch.createdById}`} · {new Date(batch.createdAt).toLocaleString("vi-VN")} · CV tự xoá sau 90 ngày kể từ ngày tải</>}
        actions={batch && canDelete && <Button variant="soft" className="btn-d" disabled={itemActionsLocked || busyItems.length > 0 || pendingUploads > 0 || starting} onClick={() => void removeBatch()}>{deletingBatch ? "Đang xoá…" : "Xoá đợt"}</Button>}
      />
      {loading && <Loading label="Đang tải đợt nhập CV…" />}
      {notFound && <p role="alert">Không tìm thấy đợt</p>}
      {loadError && <div role="alert"><p>{loadError}</p><Button variant="soft" onClick={() => void loadDetail()}>Thử tải lại</Button></div>}
      {batch && !notFound && <>
        <Panel as="section" aria-label="Tóm tắt đợt" className="cv-import-summary">
          <div className="cv-import-usage">
            <div className="cv-import-usage-head">
              <strong>{batch.itemCount} / {maxItems} CV</strong>
              {full ? <span className="muted">Đợt đã đủ — tạo đợt mới để thêm CV</span> : canEdit && <span className="muted">Kéo thả PDF vào trang · tối đa 10 MB/file</span>}
            </div>
            <div className="cv-import-meter" aria-hidden="true">
              <span className="cv-import-ready" style={{ width: `${batch.readyCount / maxItems * 100}%` }} />
              <span className="cv-import-reading" style={{ width: `${batch.processingCount / maxItems * 100}%` }} />
              <span className="cv-import-failed" style={{ width: `${batch.failedCount / maxItems * 100}%` }} />
            </div>
            <div className="cv-import-counts">
              <span><strong className="cv-import-ready">{batch.readyCount}</strong> sẵn sàng</span>
              <span><strong className="cv-import-reading">{batch.processingCount}</strong> đang đọc</span>
              <span><strong className="cv-import-failed">{batch.failedCount}</strong> lỗi</span>
            </div>
          </div>
          {canEdit && <div className="cv-import-actions">
            <input ref={fileInput} hidden type="file" accept=".pdf,application/pdf" multiple onChange={(event) => { if (event.target.files) addFiles(event.target.files); event.target.value = ""; }} />
            <Button variant="soft" className="cv-import-add" disabled={full || deletingBatch} onClick={() => fileInput.current?.click()}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5M4 16v4h16v-4" /></svg>
              Thêm CV
            </Button>
            <Button disabled={starting || deletingBatch || batch.readyCount === 0 || runStatus === "RUNNING"} onClick={() => void startMatching()}>
              {starting ? "Đang khởi chạy…" : runStatus === "RUNNING" ? "Đang chạy matching…" : `Chạy matching · ${batch.readyCount} CV${jobCount > 0 ? ` × ${jobCount} tin` : ""}`}
            </Button>
          </div>}
        </Panel>
        {uploads.length > 0 && <Panel as="section" aria-label="Hàng đợi gửi CV" className="cv-import-queue">
          <div className="cv-import-toolbar">
            <strong role="status">Gửi CV · {pendingUploads ? `${pendingUploads} đang chờ/gửi` : "Đã xử lý hàng đợi"}{failedUploads > 0 ? ` · ${failedUploads} lỗi` : ""}</strong>
            {!pendingUploads && <Button variant="soft" onClick={() => updateUploads([])}>Đóng hàng đợi</Button>}
          </div>
          <ul>{uploads.map((upload) => <li key={upload.id}>
            {upload.file.name} · {uploadLabels[upload.status]}{upload.message ? ` · ${upload.message}` : ""}
            {upload.status === "error" && upload.retryable && canEdit && <Button variant="soft" disabled={full || deletingBatch} onClick={() => retryUpload(upload)}>Thử lại</Button>}
          </li>)}</ul>
        </Panel>}
        <nav className="tabs cv-import-views" aria-label="Nội dung đợt nhập CV">
          <button type="button" className={`tab${showResults ? "" : " tab-on"}`} aria-current={!showResults ? "page" : undefined} onClick={() => changeView(false)}>CV trong đợt</button>
          <button type="button" className={`tab${showResults ? " tab-on" : ""}`} aria-current={showResults ? "page" : undefined} onClick={() => changeView(true)}>Kết quả matching</button>
        </nav>
        {showResults ? <CvImportResults batch={batch} canEdit={canEdit} reload={loadDetail} /> : <section className="cv-import-list" aria-label="Danh sách CV">
          <div className="cv-import-toolbar">
            <div className="cv-import-actions" role="group" aria-label="Lọc CV theo trạng thái">
              {filters.map(({ key, label }) => <Button key={key} variant="soft" aria-pressed={filter === key} onClick={() => { setFilter(key); setPage(0); }}>{label} {byFilter[key].length}</Button>)}
            </div>
            <label className="cv-import-search">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
              <input className="input" type="search" aria-label="Tìm CV" placeholder="Tìm tên ứng viên, file, email" value={search} onChange={(event) => { setSearch(event.target.value); setPage(0); }} />
            </label>
          </div>
          {(filter === "todo" || filter === "failed") && errors.size > 0 && <div className="cv-import-errors cv-import-toolbar">
            <span>{byFilter.failed.length} lỗi: {Array.from(errors, ([code, count], index) => <span key={code ?? "unknown"}>
              {index > 0 ? " · " : ""}<strong>{count}</strong> {code ? errorLabels[code] : "Không rõ nguyên nhân"}
            </span>)}</span>
            {canEdit && retryable.length > 0 && <Button variant="soft" className="btn-d" disabled={itemActionsLocked || retryable.some((item) => busyItems.includes(item.id))} onClick={() => void actOnItems(retryable.map((item) => item.id), "retry", true)}>Thử lại {retryable.length} CV thử lại được</Button>}
          </div>}
          {rows.length === 0 ? <EmptyNote>{items.length ? "Không có CV phù hợp." : "Chưa có file nào trong đợt."}</EmptyNote> :
            <div className="tbl-box cv-import-scroll" tabIndex={0} role="region" aria-label="Bảng CV trong đợt">
              <table className="tbl">
                <thead><tr>
                  {canDelete && <th scope="col"><input type="checkbox" aria-label="Chọn tất cả CV trên trang này" disabled={itemActionsLocked} checked={allOnPageSelected}
                    ref={(input) => { if (input) input.indeterminate = someOnPageSelected && !allOnPageSelected; }}
                    onChange={(event) => {
                      const checked = event.target.checked;
                      setSelected((ids) => checked ? [...new Set([...ids, ...pageIds])] : ids.filter((itemId) => !pageIds.includes(itemId)));
                    }} /></th>}
                  <th scope="col">Ứng viên · file</th><th scope="col">Trạng thái</th><th scope="col">Hạn lưu</th>
                  {(canEdit || canDelete) && <th scope="col" className="cv-import-row-actions">Thao tác</th>}
                </tr></thead>
                <tbody>{rows.map((item) => {
                  const busy = itemActionsLocked || busyItems.includes(item.id);
                  const reason = item.errorCode ? errorLabels[item.errorCode] : item.status === "READY" ? (item.inLatestRun ? "Đã ghép" : "Chưa ghép") : null;
                  return <tr key={item.id}>
                    {canDelete && <td><input type="checkbox" aria-label={`Chọn ${item.fileName}`} disabled={itemActionsLocked} checked={selectedIds.includes(item.id)} onChange={(event) => {
                      const checked = event.target.checked;
                      setSelected((ids) => checked ? [...ids, item.id] : ids.filter((itemId) => itemId !== item.id));
                    }} /></td>}
                    <td><div className="cv-import-file" title={[item.fullName, item.fileName, item.email].filter(Boolean).join(" · ")}>
                      <strong>{item.fullName ?? "—"}</strong>{" "}
                      <Button variant="soft" className="cv-import-file-link" onClick={() => void openFile(item.id)}>{item.fileName}</Button>
                    </div></td>
                    <td>{item.status === "READY" ? <Chip tone="ok">{statusLabels[item.status]}</Chip> :
                      <span className={`badge b-plain ${item.status === "FAILED" ? "b-danger" : "b-gold"}`}>{statusLabels[item.status]}</span>}
                      {reason && <span className="cv-import-reason muted">{reason}</span>}</td>
                    <td>{item.expiresAt ? <time dateTime={item.expiresAt}>{new Date(item.expiresAt).toLocaleDateString("vi-VN")}</time> : "—"}</td>
                    {(canEdit || canDelete) && <td className="cv-import-row-actions">
                      {canEdit && canRetry(item) && <Button variant="soft" disabled={busy} onClick={() => void actOnItems([item.id], "retry")}>Thử lại</Button>}
                      {canDelete && <Button variant="soft" className="btn-d cv-import-icon" aria-label={`Xoá ${item.fileName}`} disabled={busy} onClick={() => { if (window.confirm(`Xoá file ${item.fileName} khỏi đợt?`)) void actOnItems([item.id], "remove"); }}>
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" /></svg>
                      </Button>}
                    </td>}
                  </tr>;
                })}</tbody>
              </table>
            </div>}
          <footer className="cv-import-toolbar cv-import-footer">
            {canDelete && <div className="cv-import-actions">
              <span>Đã chọn {selectedIds.length} ·</span>
              <Button variant="soft" className="btn-d" disabled={itemActionsLocked || !selectedIds.length || selectedIds.some((itemId) => busyItems.includes(itemId))} onClick={() => {
                if (window.confirm(`Xoá ${selectedIds.length} CV đã chọn khỏi đợt?`)) void actOnItems(selectedIds, "remove", true);
              }}>Xoá đã chọn</Button>
            </div>}
            <div className="cv-import-actions cv-import-pager">
              <span aria-live="polite">{filtered.length ? `${offset + 1}–${offset + rows.length}` : "0"} / {filtered.length}</span>
              <Button variant="soft" className="cv-import-icon" aria-label="Trang trước" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>‹</Button>
              <Button variant="soft" className="cv-import-icon" aria-label="Trang sau" disabled={currentPage === lastPage} onClick={() => setPage(currentPage + 1)}>›</Button>
            </div>
          </footer>
        </section>}
      </>}
    </div>
  </RecruiterLayout>;
}
