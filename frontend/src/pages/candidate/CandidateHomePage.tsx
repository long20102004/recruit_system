import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApplyModal, Button, EmptyNote, JobCard, JobLogo, SiteHeader, type ApplyTarget, Loading } from "../../components/common";
import {
  MAX_PAGE_SIZE,
  applicationsApi,
  cvsApi,
  jobsApi,
  matchingApi,
  type ApplicationDto,
  type JobDto,
  type MatchDto,
} from "../../api/client";
import { savedJobsMock } from "../../api/mock/candidateMock";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { mapJob, mapMatch } from "../../utils/mappers";
import { matchForJob } from "../../utils/jobs";
import { applicationBadge, pct, shortDate } from "../../utils/format";
import { Link, useSearchParams } from "react-router-dom";
import type { Job } from "../../types";

const PAGE_SIZE = 10;
const CITY_OPTIONS = ["TP. Hồ Chí Minh", "Hà Nội", "Đà Nẵng", "Remote"] as const;
const LEVEL_OPTIONS = ["Intern", "Fresher", "Junior", "Middle", "Senior", "Lead", "Manager"] as const;
const WORK_TYPE_OPTIONS = ["Hybrid", "Tại văn phòng", "Remote", "Toàn thời gian"] as const;

interface NearState { items: JobDto[]; page: number; last: boolean; total: number; loading: boolean; loaded: boolean }
const EMPTY_NEAR: NearState = { items: [], page: 0, last: false, total: 0, loading: false, loaded: false };

/** Mốc cuối danh sách: lọt vào khung nhìn (trước 400px) thì gọi tải tiếp, kiểu lướt bảng tin. */
function LoadMoreSentinel({ hasMore, loading, onLoadMore }: { hasMore: boolean; loading: boolean; onLoadMore: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || !hasMore || loading) return;
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) onLoadMore();
    }, { rootMargin: "400px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [hasMore, loading, onLoadMore]);
  if (!hasMore && !loading) return null;
  return (
    <div ref={ref} className="small muted" style={{ textAlign: "center", padding: "12px 0" }} aria-live="polite">
      {loading ? "Đang tải thêm việc làm…" : (
        <button type="button" className="btn btn-g btn-sm" onClick={onLoadMore}>Xem thêm việc làm</button>
      )}
    </div>
  );
}

export function CandidateHomePage() {
  const { user, can } = useAuth();
  const { toast } = useToast();
  const [searchParams] = useSearchParams();
  // Trang này gộp "Tổng quan" và "Việc làm IT" (specs: bỏ trang /jobs riêng cho ứng viên).
  const [keyword, setKeyword] = useState(() => searchParams.get("keyword") ?? "");
  const [city, setCity] = useState(() => searchParams.get("city") || "all");
  const [level, setLevel] = useState("all");
  const [workType, setWorkType] = useState("all");
  const [mode, setMode] = useState<"near" | "match">("near");
  // Lướt vô hạn: mỗi lần tải PAGE_SIZE việc, cuộn gần cuối danh sách thì tải trang tiếp.
  const [near, setNear] = useState<NearState>(EMPTY_NEAR);
  const nearReq = useRef(0);
  const [debouncedKeyword, setDebouncedKeyword] = useState(keyword);
  const [matchJobs, setMatchJobs] = useState<JobDto[]>([]);
  const [matchLoaded, setMatchLoaded] = useState(0);
  const [matchLoading, setMatchLoading] = useState(false);
  const [matches, setMatches] = useState<MatchDto[]>([]);
  const [cvReady, setCvReady] = useState(false);
  const [apps, setApps] = useState<ApplicationDto[]>([]);
  const [applying, setApplying] = useState<ApplyTarget | null>(null);
  const [savedCount, setSavedCount] = useState(0);

  useEffect(() => {
    // Dữ liệu mẫu (C07) cho tới khi có API việc đã lưu.
    savedJobsMock.list().then((xs) => setSavedCount(xs.length)).catch(() => setSavedCount(0));
  }, []);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [today] = useState(() =>
    new Date().toLocaleDateString("vi-VN", { weekday: "long", day: "2-digit", month: "2-digit", year: "numeric" })
  );

  useEffect(() => {
    applicationsApi.mine({ size: MAX_PAGE_SIZE }).then((p) => setApps(p.content)).catch(() => setApps([]));
    cvsApi
      .mine()
      .then(async (form) => {
        const ready = form.analyzed;
        setCvReady(ready);
        if (!ready) {
          setMatches([]);
          return;
        }
        setMatches((await matchingApi.mine({ size: MAX_PAGE_SIZE })).content);
      })
      .catch(() => {
        setCvReady(false);
        setMatches([]);
      });
  }, [toast]);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedKeyword(keyword), 300);
    return () => clearTimeout(t);
  }, [keyword]);

  /** Tải trang `page` của danh sách việc theo bộ lọc; page 0 thay danh sách, page > 0 nối thêm. */
  const loadNear = useCallback((page: number) => {
    const req = ++nearReq.current;
    setNear((s) => ({ ...(page === 0 ? EMPTY_NEAR : s), loading: true }));
    jobsApi.list({ keyword: debouncedKeyword, city, level, workType, page, size: PAGE_SIZE })
      .then((p) => {
        if (req !== nearReq.current) return;
        setNear((s) => ({
          items: page === 0 ? p.content : [...s.items, ...p.content.filter((j) => !s.items.some((x) => x.id === j.id))],
          page, last: p.last, total: p.totalElements, loading: false, loaded: true,
        }));
      })
      .catch((e) => {
        if (req !== nearReq.current) return;
        setNear((s) => ({ ...s, loading: false, loaded: true, last: true }));
        toast(e instanceof Error ? e.message : "Không tải được danh sách việc làm");
      });
  }, [debouncedKeyword, city, level, workType, toast]);

  useEffect(() => { loadNear(0); }, [loadNear]);

  const matchResults = useMemo(() => matches.map(mapMatch), [matches]);
  const rankedMatches = useMemo(() => [...matchResults].sort((a, b) => b.score - a.score), [matchResults]);

  /** Tab "Phù hợp CV": lấy chi tiết thêm PAGE_SIZE việc theo thứ tự điểm (tin đã đóng thì bỏ qua). */
  // Ref giữ tiến độ thật (state có thể cũ trong closure, StrictMode chạy effect hai lần).
  const matchProgress = useRef({ list: rankedMatches, loaded: 0, busy: false });
  const loadMoreMatches = useCallback(() => {
    const prog = matchProgress.current;
    if (prog.list !== rankedMatches) {
      // Danh sách gợi ý đổi (tải lại CV…): bắt đầu lại từ đầu.
      matchProgress.current = { list: rankedMatches, loaded: 0, busy: false };
      setMatchJobs([]);
      setMatchLoaded(0);
    }
    const cur = matchProgress.current;
    if (cur.busy || cur.loaded >= rankedMatches.length) return;
    const slice = rankedMatches.slice(cur.loaded, cur.loaded + PAGE_SIZE);
    cur.busy = true;
    cur.loaded += slice.length;
    setMatchLoading(true);
    Promise.all(slice.map((m) => jobsApi.get(Number(m.jobId)).catch(() => null)))
      .then((dtos) => {
        if (matchProgress.current !== cur) return;
        setMatchJobs((xs) => [...xs, ...dtos.filter((d): d is JobDto => d != null && !xs.some((x) => x.id === d.id))]);
        setMatchLoaded(cur.loaded);
      })
      .finally(() => {
        cur.busy = false;
        if (matchProgress.current === cur) setMatchLoading(false);
      });
  }, [rankedMatches]);

  // Luôn tải lô gợi ý đầu tiên để có việc hợp nhất cho thẻ tổng quan.
  useEffect(() => {
    if (rankedMatches.length > 0 && (matchProgress.current.list !== rankedMatches || matchProgress.current.loaded === 0)) {
      loadMoreMatches();
    }
  }, [rankedMatches, loadMoreMatches]);

  const nearJobs = useMemo(() => near.items.map(mapJob), [near.items]);
  const matchedJobs = useMemo(() => matchJobs.map(mapJob), [matchJobs]);
  const knownJobs = useMemo(() => {
    const byId = new Map<string, Job>();
    [...nearJobs, ...matchedJobs].forEach((j) => byId.set(j.id, j));
    return byId;
  }, [nearJobs, matchedJobs]);

  // CV đã phân tích nhưng chưa có gợi ý nào thì tab "Phù hợp CV" hiện danh sách chung như trước.
  const matchModeUsesNear = mode === "match" && cvReady && rankedMatches.length === 0;
  const showingMatches = mode === "match" && !matchModeUsesNear;
  const list = showingMatches ? (cvReady ? matchedJobs : []) : nearJobs;
  const hasMore = showingMatches ? matchLoaded < rankedMatches.length : !near.last;
  const loadingMore = showingMatches ? matchLoading : near.loading;
  const loadMore = useCallback(() => {
    if (showingMatches) loadMoreMatches();
    else if (!near.loading && !near.last) loadNear(near.page + 1);
  }, [showingMatches, loadMoreMatches, near.loading, near.last, near.page, loadNear]);

  // Lựa chọn trong ô lọc: danh sách cố định + giá trị gặp trong các việc đã tải.
  const options = (base: readonly string[], pick: (j: Job) => string) =>
    [...new Set([...base, ...nearJobs.map(pick).filter(Boolean)])].sort((a, b) => a.localeCompare(b, "vi"));

  const top = rankedMatches[0];
  const topJob = top ? knownJobs.get(top.jobId) : undefined;
  const firstName = user?.fullName?.split(" ").slice(-1)[0] ?? "bạn";
  // Bấm thẻ việc chỉ đổi khung tóm tắt bên phải; nút "Chi tiết" mới mở trang chi tiết.
  const activeId =
    selectedId && list.some((job) => job.id === selectedId)
      ? selectedId
      : list[0]?.id ?? null;
  const selected = activeId ? knownJobs.get(activeId) : undefined;
  const selectedMatch = activeId ? matchForJob(matchResults, activeId) : undefined;

  function apply(jobId: string) {
    const job = knownJobs.get(jobId);
    if (!job) return;
    const m = cvReady ? matchForJob(matchResults, jobId) : undefined;
    setApplying({ id: job.id, title: job.title, company: job.company, location: job.location,
      matchPct: m ? pct(m.score) : null });
  }

  function onApplied() {
    setApplying(null);
    toast("Đã gửi đơn. Nhà tuyển dụng sẽ nhận được thông báo.");
    applicationsApi.mine({ size: MAX_PAGE_SIZE }).then((p) => setApps(p.content)).catch(() => undefined);
  }

  const countBy = (st: string) => apps.filter((a) => a.status === st).length;
  const recentApps = [...apps].sort((a, b) => (b.appliedAt ?? "").localeCompare(a.appliedAt ?? "")).slice(0, 4);

  return (
    <>
      <SiteHeader active="home" mode="candidate" />
      <div className="wrap" style={{ paddingTop: 32, paddingBottom: 64, display: "flex", flexDirection: "column", gap: 28 }}>
        <section className="between" style={{ alignItems: "flex-end" }}>
          <div>
            <p className="kicker">{today}</p>
            <h1 style={{ fontSize: 36, marginTop: 6 }}>
              Chào {firstName}
              {cvReady && matchResults.length > 0
                ? `, có ${matchResults.length} việc hợp với CV của bạn.`
                : ", tải CV để xem việc hợp với bạn."}
            </h1>
          </div>
        </section>

        <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 260px), 1fr))", gap: 16 }}>
          {top && topJob ? (
            <Link to={`/candidate/jobs/${topJob.id}`} className="card"
              style={{ background: "var(--ink)", borderColor: "var(--ink)", color: "#e9e2d7", display: "flex", flexDirection: "column", gap: 10 }}>
              <span className="badge b-gold" style={{ alignSelf: "flex-start" }}>Phù hợp nhất · {pct(top.score)}%</span>
              <p className="disp" style={{ fontSize: 19, color: "#fbf8f3" }}>{topJob.title}</p>
              <p className="small">{topJob.company} · {topJob.location}</p>
              <span className="small" style={{ color: "#b8c5f0", fontWeight: 650 }}>Xem chi tiết →</span>
            </Link>
          ) : (
            <Link to="/candidate/interview" className="card"
              style={{ background: "var(--ink)", borderColor: "var(--ink)", color: "#e9e2d7", display: "flex", flexDirection: "column", gap: 10 }}>
              <span className="badge b-gold" style={{ alignSelf: "flex-start" }}>Luyện phỏng vấn</span>
              <p className="disp" style={{ fontSize: 19, color: "#fbf8f3" }}>Ôn tập theo kỹ năng của bạn</p>
              <p className="small">Trả lời câu hỏi, AI chấm điểm và chỉ ra ý còn thiếu.</p>
              <span className="small" style={{ color: "#b8c5f0", fontWeight: 650 }}>Bắt đầu phiên →</span>
            </Link>
          )}
          <div className="card stack" style={{ gap: 10 }}>
            <div className="between">
              <h4>Hồ sơ của bạn</h4>
              <span className={cvReady ? "badge b-ok" : "badge b-warn"}>{cvReady ? "Đã phân tích" : "Chưa có CV"}</span>
            </div>
            <div className="meter"><span style={{ width: cvReady ? "100%" : "15%" }} /></div>
            <p className="small">
              {cvReady
                ? "CV đang được dùng để xếp hạng việc làm. Cập nhật CV khi có kinh nghiệm hoặc dự án mới."
                : "Tải CV (PDF/DOCX), AI sẽ điền sẵn kỹ năng, kinh nghiệm, học vấn."}
            </p>
            <Button variant="ghost" size="sm" to={cvReady ? "/candidate/cv/edit" : "/candidate/cv"} style={{ alignSelf: "flex-start" }}>
              {cvReady ? "Cập nhật CV" : "Tải CV"}
            </Button>
          </div>
          <Link to="/candidate/applications" className="card" style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 14, color: "inherit" }}>
            <h4 style={{ gridColumn: "1 / -1" }}>Đơn ứng tuyển</h4>
            <div className="stat"><p className="l">Đã nộp</p><p className="v">{apps.length}</p></div>
            <div className="stat"><p className="l">Đang xem xét</p><p className="v">{countBy("REVIEWING")}</p></div>
            <div className="stat"><p className="l">Phỏng vấn</p><p className="v">{countBy("INTERVIEW")}</p></div>
            <div className="stat"><p className="l">Việc đã lưu</p><p className="v">{savedCount}</p></div>
          </Link>
        </section>

        <section style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "flex-start" }}>
          <div style={{ flex: "999 1 560px", minWidth: 0, display: "flex", flexDirection: "column", gap: 12 }}>
            <div className="between">
              <div>
                <p className="kicker">{mode === "match" ? "Gợi ý theo CV" : city === "all" ? "Tất cả khu vực" : city}</p>
                <h2>{mode === "match" ? "Việc làm dành cho bạn" : "Việc làm IT đang tuyển"}</h2>
              </div>
              <div className="tabs" role="tablist" style={{ borderBottom: 0, overflow: "visible", flexShrink: 0 }}>
                <button type="button" role="tab" aria-selected={mode === "near"}
                  className={mode === "near" ? "tab tab-on" : "tab"} onClick={() => setMode("near")}>
                  Theo khu vực
                </button>
                <button type="button" role="tab" aria-selected={mode === "match"}
                  className={mode === "match" ? "tab tab-on" : "tab"} onClick={() => setMode("match")}>
                  Phù hợp CV
                </button>
              </div>
            </div>
            {mode === "near" ? (
              <>
                <form className="search" role="search" onSubmit={(e) => e.preventDefault()}>
                  <label className="seg" style={{ flex: "3 1 320px" }}>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--muted)" strokeWidth="2" aria-hidden="true">
                      <circle cx="11" cy="11" r="7" />
                      <path d="m20 20-3.5-3.5" />
                    </svg>
                    <input type="search" placeholder="Vị trí, kỹ năng, công ty…" aria-label="Từ khóa"
                      value={keyword} onChange={(e) => setKeyword(e.target.value)} />
                  </label>
                  <label className="seg" style={{ flex: "1 1 200px" }}>
                    <select aria-label="Thành phố" value={city} onChange={(e) => setCity(e.target.value)}>
                      <option value="all">Tất cả thành phố</option>
                      {options(CITY_OPTIONS, (j) => j.city).map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                  </label>
                  <button type="submit" className="btn btn-p">Tìm việc</button>
                </form>
                <div className="row small" style={{ gap: 8 }}>
                  <select className="input" aria-label="Cấp bậc" style={{ height: 38, width: "auto", paddingRight: 28, fontSize: 13.5, fontWeight: 600, borderRadius: 19 }} value={level} onChange={(e) => setLevel(e.target.value)}>
                    <option value="all">Cấp bậc: Tất cả</option>
                    {options(LEVEL_OPTIONS, (j) => j.level).map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <select className="input" aria-label="Hình thức" style={{ height: 38, width: "auto", paddingRight: 28, fontSize: 13.5, fontWeight: 600, borderRadius: 19 }} value={workType} onChange={(e) => setWorkType(e.target.value)}>
                    <option value="all">Hình thức: Tất cả</option>
                    {options(WORK_TYPE_OPTIONS, (j) => j.workType).map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  {keyword || city !== "all" || level !== "all" || workType !== "all" ? (
                    <button type="button" className="btn btn-link small"
                      onClick={() => { setKeyword(""); setCity("all"); setLevel("all"); setWorkType("all"); }}>
                      Xoá bộ lọc
                    </button>
                  ) : null}
                  <span className="muted" style={{ marginLeft: "auto" }}>{near.loaded ? `${near.total} việc` : "…"}</span>
                </div>
              </>
            ) : (
              <p className="help">Xếp theo mức phù hợp với CV hiện tại. <Link to="/candidate/matching" style={{ color: "var(--brand)", fontWeight: 600 }}>Xem giải thích điểm →</Link></p>
            )}
            {mode === "match" && !cvReady ? (
              <EmptyNote>
                Tải CV để hệ thống phân tích hồ sơ. Việc phù hợp chỉ hiện sau khi CV đã được đọc.
                <div style={{ marginTop: 14 }}>
                  <Button variant="primary" size="sm" to="/candidate/cv">Tải CV</Button>
                </div>
              </EmptyNote>
            ) : list.length === 0 && (loadingMore || (!showingMatches && !near.loaded)) ? (
              <Loading variant="block" label="Đang tải việc làm…" />
            ) : list.length === 0 ? (
              <EmptyNote>Chưa có tin phù hợp.</EmptyNote>
            ) : (
              <>
              {list.map((job, i) => (
                <JobCard
                  key={job.id}
                  job={job}
                  match={cvReady ? matchForJob(matchResults, job.id) : undefined}
                  showMatch={cvReady && matchResults.length > 0}
                  active={job.id === activeId}
                  delayMs={(i % PAGE_SIZE) * 40}
                  onClick={() => setSelectedId(job.id)}
                  onApply={can("CAN_APPLICATIONS:EDIT") ? apply : undefined}
                />
              ))}
              <LoadMoreSentinel hasMore={hasMore} loading={loadingMore} onLoadMore={loadMore} />
              </>
            )}
          </div>

          {/* Không cuộn riêng (tránh hai thanh cuộn): khối phụ cuộn theo trang, khung tóm tắt dính ở mép trên. */}
          <aside style={{ flex: "1 1 300px", minWidth: 0, maxWidth: 400, display: "flex", flexDirection: "column", gap: 20,
            alignSelf: "stretch" }}>
            <section className="card stack" style={{ gap: 4 }}>
              <div className="between" style={{ marginBottom: 6 }}>
                <h4>Đơn gần đây</h4>
                <Link to="/candidate/applications" className="small" style={{ color: "var(--brand)", fontWeight: 650 }}>Tất cả</Link>
              </div>
              {recentApps.length === 0 ? (
                <p className="small muted">Bạn chưa nộp đơn nào.</p>
              ) : (
                recentApps.map((a) => {
                  const b = applicationBadge(a.status);
                  return (
                    <div key={a.id} style={{ padding: "10px 0", borderTop: "1px solid var(--line)", display: "flex", flexDirection: "column", gap: 4 }}>
                      <p style={{ fontWeight: 650, fontSize: 14 }}>{a.jobTitle}</p>
                      <div className="between">
                        <span className="tiny muted">{a.companyName} · {shortDate(a.appliedAt)}</span>
                        <span className={b.cls}>{b.label}</span>
                      </div>
                    </div>
                  );
                })
              )}
            </section>
            <section className="card stack" style={{ gap: 10, background: "var(--brand-soft)", borderColor: "#cdd6f0" }}>
              <h4>Cảnh báo việc làm</h4>
              <p className="small" style={{ color: "var(--brand-deep)" }}>Nhận thông báo khi có việc mới khớp kỹ năng và khu vực bạn quan tâm.</p>
              <Link to="/candidate/alerts" className="btn btn-p btn-sm" style={{ alignSelf: "flex-start" }}>Quản lý cảnh báo việc làm</Link>
            </section>
            {selected ? (
              <div style={{ position: "sticky", top: 16 }}>
                <section className="card stack" style={{ gap: 12 }}>
                  <div className="row" style={{ gap: 12, flexWrap: "nowrap", alignItems: "flex-start" }}>
                    <JobLogo initials={selected.logo} />
                    <div style={{ minWidth: 0 }}>
                      <h4>{selected.title}</h4>
                      <p className="small muted">{selected.company} · {selected.location}</p>
                    </div>
                  </div>
                  <p className="salary-hl">{selected.salary}</p>
                  {cvReady && selectedMatch ? <p className="match">{pct(selectedMatch.score)}% phù hợp</p> : null}
                  {/* Nút đặt trước mô tả để luôn thấy mà không phải cuộn; mô tả chỉ hiện vài dòng đầu. */}
                  <div className="row" style={{ gap: 8 }}>
                    <Button variant="primary" size="sm" onClick={() => apply(selected.id)}>Ứng tuyển</Button>
                    <Button variant="ghost" size="sm" to={`/candidate/jobs/${selected.id}`}>Chi tiết</Button>
                  </div>
                  {selected.description ? (
                    <div className="stack" style={{ gap: 4 }}>
                      <p className="small job-sum-desc" style={{ color: "var(--ink-soft)" }}>{selected.description}</p>
                      <Link to={`/candidate/jobs/${selected.id}`} className="small" style={{ fontWeight: 600 }}>Xem mô tả đầy đủ →</Link>
                    </div>
                  ) : null}
                  <div className="row" style={{ gap: 6 }}>
                    {selected.requiredSkills.map((s) => <span key={s} className="tag tag-on">{s}</span>)}
                    {selected.preferredSkills.map((s) => <span key={s} className="tag">{s}</span>)}
                  </div>
                </section>
              </div>
            ) : null}
          </aside>
        </section>
      </div>
      {applying ? <ApplyModal job={applying} onClose={() => setApplying(null)} onApplied={onApplied} /> : null}
    </>
  );
}
