import { useEffect, useMemo, useState } from "react";
import { cvImportsApi, type MatchBand } from "../../api/client";
import { BandBadge, Button, EmptyNote, MatchExplain, Loading } from "../../components/common";
import { useToast } from "../../context/ToastContext";
import type { CvImportBatchDetailDto, CvImportJobSummaryDto, CvImportMatchDto } from "../../types";

type CvImportResultsProps = {
  batch: CvImportBatchDetailDto;
  canEdit: boolean;
  reload: () => Promise<void>;
};

const pageSize = 100;
const defaultBands: MatchBand[] = ["high", "mid"];
const allBands: MatchBand[] = [...defaultBands, "low"];
const runLabels = { RUNNING: "Đang chạy matching", DONE: "Hoàn tất", PARTIAL: "Hoàn tất một phần", FAILED: "Lượt ghép thất bại" };
const bandColors = { high: "b-ok", mid: "b-gold", low: "b-danger" };

function errorMessage(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}

function searchText(value: string) {
  return value.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d");
}

function LoadError({ message, retry }: { message: string; retry: () => void }) {
  return <div className="cv-import-toolbar cv-import-result-bar">
    <p role="alert">{message}</p><Button variant="soft" onClick={retry}>Thử tải lại</Button>
  </div>;
}

function StaleBadge() {
  return <span className="badge b-gold">Kết quả cũ</span>;
}

// Mỗi bộ lọc/lượt ghép có một bảng riêng (key). Khi bảng bị tháo,
// API hiện tại không nhận AbortSignal nên bỏ phản hồi muộn và ngừng tải các trang tiếp theo.
function useMatches(id: number, jobId?: number, includeLow = false) {
  const [rows, setRows] = useState<CvImportMatchDto[]>([]);
  const [request, setRequest] = useState({ page: 0 });
  const [nextPage, setNextPage] = useState<number>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      const items: CvImportMatchDto[] = [];
      const band = includeLow ? allBands : defaultBands;
      let page = request.page;
      try {
        while (active) {
          const result = await cvImportsApi.matches(id, { jobId, band, page, size: pageSize });
          if (!active) return;
          items.push(...result.content);
          page++;
          if (result.last || page >= result.totalPages || jobId != null) {
            setRows((prev) => request.page === 0 ? items : [...prev, ...items]);
            setNextPage(jobId != null && !result.last && page < result.totalPages ? page : undefined);
            return;
          }
        }
      } catch (err) {
        if (active) setError(errorMessage(err, "Không tải được kết quả matching."));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => { active = false; };
  }, [id, jobId, includeLow, request]);

  function loadPage(page: number) {
    if (loading) return;
    setLoading(true);
    setError("");
    setRequest({ page });
  }

  return { rows, loading, error, nextPage, loadPage, retry: () => loadPage(request.page) };
}

function JobRanks({ id, jobId, includeLow }: { id: number; jobId: number; includeLow: boolean }) {
  const { rows, loading, error, nextPage, loadPage, retry } = useMatches(id, jobId, includeLow);
  return <>
    {rows.length > 0 && <div className="tbl-box cv-import-scroll cv-import-ranks" tabIndex={0} role="region" aria-label="Bảng xếp hạng ứng viên">
      <table className="tbl">
        <thead><tr>
          <th scope="col">#</th><th scope="col">Ứng viên</th><th scope="col">Điểm</th>
          <th scope="col">Thiếu</th><th scope="col" className="cv-import-row-actions">Giải thích</th>
        </tr></thead>
        <tbody>{rows.map((row, index) => {
          const missing = row.missing.join(", ");
          return <tr key={row.id}>
            <td className="muted">{index + 1}</td>
            <td><strong>{row.fullName || row.fileName}</strong>{row.stale && <StaleBadge />}</td>
            <td><div className="cv-import-result-score">
              <strong>{row.score}</strong>
              <span className="cv-import-result-meter" aria-hidden="true"><span style={{ width: `${row.score}%` }} /></span>
              <BandBadge band={row.band} />
              {row.capApplied && <span className="badge b-danger">Chưa đạt yêu cầu bắt buộc</span>}
            </div></td>
            <td className="cv-import-result-missing" title={missing || undefined}>{missing || "—"}</td>
            <td className="cv-import-row-actions"><MatchExplain matchId={row.id} load={cvImportsApi.explanation} /></td>
          </tr>;
        })}</tbody>
      </table>
    </div>}
    {loading && <p className="cv-import-result-bar" role="status">Đang tải kết quả…</p>}
    {error && <LoadError message={error} retry={retry} />}
    {!loading && !error && rows.length === 0 && <EmptyNote>Không có kết quả ở các mức đang xem.</EmptyNote>}
    {nextPage != null && !error && <div className="cv-import-result-bar cv-import-result-more">
      <Button variant="soft" disabled={loading} onClick={() => loadPage(nextPage)}>Tải thêm</Button>
    </div>}
  </>;
}

function CvRanks({ id }: { id: number }) {
  const { rows, loading, error, retry } = useMatches(id);
  const [query, setQuery] = useState("");
  const { toast } = useToast();
  const cvs = useMemo(() => {
    const byItem = new Map<number, CvImportMatchDto[]>();
    // API xếp CV đạt yêu cầu bắt buộc trước, rồi điểm giảm dần; nhóm theo dòng đầu tiên của từng CV.
    for (const row of rows) {
      const top = byItem.get(row.itemId);
      if (!top) byItem.set(row.itemId, [row]);
      else if (top.length < 3) top.push(row);
    }
    return [...byItem.values()];
  }, [rows]);
  const term = searchText(query.trim());
  const shown = cvs.filter(([first]) => [first.fullName, first.fileName].some((value) => value && searchText(value).includes(term)));

  async function openFile(itemId: number) {
    try {
      const { url } = await cvImportsApi.fileLink(itemId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      toast(errorMessage(err, "Không mở được CV."));
    }
  }

  return <section className="cv-import-result-panel" aria-label="Kết quả theo CV">
    <div className="cv-import-toolbar cv-import-result-bar">
      <span>{loading || error ? "Kết quả theo CV" : `${cvs.length} CV · đạt yêu cầu bắt buộc trước, rồi theo điểm`}</span>
      <input className="input cv-import-result-search" type="search" aria-label="Tìm ứng viên" placeholder="Tìm ứng viên" value={query} onChange={(event) => setQuery(event.target.value)} />
    </div>
    {loading ? <p className="cv-import-result-bar" role="status">Đang tải kết quả…</p> : error ? <LoadError message={error} retry={retry} /> : shown.length === 0 ?
      <EmptyNote>{term ? "Không tìm thấy ứng viên phù hợp." : "Chưa có CV ở mức cao hoặc trung bình."}</EmptyNote> :
      <div className="tbl-box cv-import-scroll cv-import-cv-ranks" tabIndex={0} role="region" aria-label="Bảng kết quả theo CV">
        <table className="tbl">
          <thead><tr><th scope="col">Ứng viên</th><th scope="col">Tin hợp nhất</th><th scope="col" className="cv-import-row-actions">Thao tác</th></tr></thead>
          <tbody>{shown.map((top) => {
            const { itemId, fullName, fileName } = top[0];
            return <tr key={itemId}>
              <td><strong>{fullName || fileName}</strong></td>
              <td><div className="cv-import-result-chips">{top.map((row) => <span className="cv-import-result-chips" key={row.id}>
                <span className={`badge ${bandColors[row.band]}`}><strong>{row.score}</strong> {row.jobTitle}</span>
                {row.stale && <StaleBadge />}
              </span>)}</div></td>
              <td className="cv-import-row-actions"><Button variant="soft" className="cv-import-open-result" onClick={() => void openFile(itemId)}>Mở CV ↗</Button></td>
            </tr>;
          })}</tbody>
        </table>
      </div>}
  </section>;
}

function ResultTables({ id, byCv }: { id: number; byCv: boolean }) {
  const [jobs, setJobs] = useState<CvImportJobSummaryDto[]>();
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [jobId, setJobId] = useState<number>();
  const [includeLow, setIncludeLow] = useState(false);

  useEffect(() => {
    let active = true;
    cvImportsApi.matchSummary(id)
      .then((data) => { if (active) setJobs(data); })
      .catch((err: unknown) => { if (active) setError(errorMessage(err, "Không tải được danh sách tin.")); });
    return () => { active = false; };
  }, [id, attempt]);

  if (byCv) return <CvRanks id={id} />;
  if (error) return <LoadError message={error} retry={() => { setError(""); setAttempt((n) => n + 1); }} />;
  if (!jobs) return <Loading label="Đang tải danh sách tin…" />;
  const job = jobs.find((item) => item.jobId === jobId) ?? jobs[0];
  if (!job) return <EmptyNote>Chưa có kết quả matching cho tin đang mở.</EmptyNote>;

  return <div className="cv-import-result-layout">
    <nav className="cv-import-result-panel cv-import-result-jobs" aria-label="Tin tuyển dụng">
      {jobs.map((item) => <button type="button" key={item.jobId} aria-pressed={item.jobId === job.jobId} onClick={() => setJobId(item.jobId)}>
        <strong>{item.jobTitle}</strong>
        <span className="small muted">{item.high} cao · {item.mid} trung bình</span>
        {item.stale && <StaleBadge />}
      </button>)}
    </nav>
    <section className="cv-import-result-panel" aria-label="Kết quả theo tin">
      <div className="cv-import-toolbar cv-import-result-bar">
        <strong>{job.jobTitle} · {job.high + job.mid} CV hợp</strong>
        <label className="cv-import-result-low"><input type="checkbox" checked={includeLow} onChange={(event) => setIncludeLow(event.target.checked)} /> Hiện cả mức thấp ({job.low})</label>
      </div>
      <JobRanks key={`${job.jobId}:${includeLow}`} id={id} jobId={job.jobId} includeLow={includeLow} />
    </section>
  </div>;
}

export function CvImportResults({ batch, canEdit, reload }: CvImportResultsProps) {
  const [byCv, setByCv] = useState(false);
  const [starting, setStarting] = useState(false);
  const { toast } = useToast();
  const run = batch.latestRun;
  const finished = run && run.status !== "RUNNING" ? run : null;
  const matchedCount = batch.items.filter((item) => item.inLatestRun).length;

  async function startMatching() {
    setStarting(true);
    try {
      await cvImportsApi.match(batch.id);
      await reload();
    } catch (err) {
      toast(errorMessage(err, "Không chạy được matching."));
    } finally {
      setStarting(false);
    }
  }

  const action = canEdit && batch.readyCount > 0 && <Button disabled={starting} onClick={() => void startMatching()}>
    {starting ? "Đang khởi chạy…" : run ? "Chạy lại matching" : "Chạy matching"}
  </Button>;

  return <section className="cv-import-results" aria-labelledby="cv-import-results-title">
    <header className="cv-import-toolbar">
      <h2 id="cv-import-results-title">Kết quả matching</h2>
      {finished && <div className="cv-import-actions">
        <span className={`badge ${finished.status === "DONE" ? "b-ok" : finished.status === "PARTIAL" ? "b-gold" : "b-danger"}`}>
          {runLabels[finished.status]} · {matchedCount} CV × {finished.totalJobs} tin
          {finished.finishedAt && <> · <time dateTime={finished.finishedAt}>{new Date(finished.finishedAt).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}</time></>}
        </span>
        <div className="cv-import-result-modes" role="group" aria-label="Cách xem">
          <Button variant={byCv ? "soft" : "primary"} aria-pressed={!byCv} onClick={() => setByCv(false)}>Theo tin</Button>
          <Button variant={byCv ? "primary" : "soft"} aria-pressed={byCv} onClick={() => setByCv(true)}>Theo CV</Button>
        </div>
      </div>}
    </header>
    {!run ? <div className="cv-import-toolbar cv-import-result-panel cv-import-result-bar">
      <p>Chưa có lượt matching. {batch.readyCount > 0 ? "Chạy matching để xem CV phù hợp với các tin đang mở." : "Cần ít nhất một CV sẵn sàng để chạy matching."}</p>
      {action}
    </div> : !finished ? <div className="cv-import-result-panel cv-import-result-bar">
      <p role="status">{runLabels[run.status]} · {run.doneJobs}/{run.totalJobs} tin</p>
      <progress className="cv-import-result-progress" aria-label="Tiến độ matching" value={run.doneJobs} max={run.totalJobs || 1} />
    </div> : <>
      {(batch.unmatchedReadyCount > 0 || action) && <div className={`cv-import-toolbar cv-import-result-bar ${batch.unmatchedReadyCount > 0 ? "cv-import-result-warning" : "cv-import-result-more"}`}>
        {batch.unmatchedReadyCount > 0 && <p role="status"><strong>{batch.unmatchedReadyCount} CV chưa được ghép</strong> trong lượt này.</p>}
        {action}
      </div>}
      <ResultTables key={`${batch.id}:${finished.id}:${finished.status}`} id={batch.id} byCv={byCv} />
    </>}
  </section>;
}
