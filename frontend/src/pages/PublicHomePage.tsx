import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ApplyModal, Button, EmptyNote, JobCard, JobLogo, LoadMoreSentinel, Loading, LoginPromptModal, SiteHeader } from "../components/common";
import { MAX_PAGE_SIZE, jobsApi, matchingApi, type JobDto, type MatchDto } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { mapJob, mapMatch } from "../utils/mappers";
import { jobById, matchForJob } from "../utils/jobs";
import { matchLabel } from "../utils/match";
import { accountPath } from "../utils/account";
import { cityValues, filterValues, useJobFilters } from "../utils/useJobFilters";

const PAGE_SIZE = 10;

interface ListState { items: JobDto[]; page: number; last: boolean; total: number; loading: boolean; loaded: boolean }
const EMPTY_LIST: ListState = { items: [], page: 0, last: false, total: 0, loading: false, loaded: false };

export function PublicHomePage() {
  const { toast } = useToast();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [keyword, setKeyword] = useState(() => searchParams.get("keyword") ?? "");
  const [city, setCity] = useState(() => searchParams.get("city") || "all");
  const [level, setLevel] = useState(() => searchParams.get("level") || "all");
  const [workType, setWorkType] = useState(() => searchParams.get("workType") || "all");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  // Lướt vô hạn như trang ứng viên: mỗi lần tải PAGE_SIZE việc, lọc ở server (mới nhất trước).
  const [list, setList] = useState<ListState>(EMPTY_LIST);
  const listReq = useRef(0);
  const [debouncedKeyword, setDebouncedKeyword] = useState(keyword);
  const filters = useJobFilters();
  const [matches, setMatches] = useState<ReturnType<typeof mapMatch>[]>([]);

  const queryString = searchParams.toString();

  useEffect(() => {
    const t = setTimeout(() => setDebouncedKeyword(keyword), 300);
    return () => clearTimeout(t);
  }, [keyword]);

  /** Tải trang `page` theo bộ lọc; page 0 thay danh sách, page > 0 nối thêm. */
  const loadPage = useCallback((page: number) => {
    const req = ++listReq.current;
    setList((s) => ({ ...(page === 0 ? EMPTY_LIST : s), loading: true }));
    jobsApi.list({ keyword: debouncedKeyword, city, level, workType, page, size: PAGE_SIZE })
      .then((p) => {
        if (req !== listReq.current) return;
        setList((s) => ({
          items: page === 0 ? p.content : [...s.items, ...p.content.filter((j) => !s.items.some((x) => x.id === j.id))],
          page, last: p.last, total: p.totalElements, loading: false, loaded: true,
        }));
      })
      .catch(() => {
        if (req !== listReq.current) return;
        setList((s) => ({ ...s, loading: false, loaded: true, last: true }));
        toast("Không tải được danh sách việc làm. Thử lại sau.");
      });
  }, [debouncedKeyword, city, level, workType, toast]);

  useEffect(() => { loadPage(0); }, [loadPage]);

  const loadMore = useCallback(() => {
    if (!list.loading && !list.last) loadPage(list.page + 1);
  }, [list.loading, list.last, list.page, loadPage]);

  useEffect(() => {
    if (!user || user.accountType !== "CANDIDATE") return;
    matchingApi
      .mine({ size: MAX_PAGE_SIZE })
      .then((page) => setMatches(page.content.map((m: MatchDto) => mapMatch(m))))
      .catch(() => undefined);
  }, [user]);

  const jobs = useMemo(() => list.items.map(mapJob), [list.items]);

  const isCandidate = user?.accountType === "CANDIDATE";
  const isRecruiter = user?.accountType === "COMPANY" || user?.accountType === "SYSTEM";

  const activeId =
    selectedId && jobs.some((j) => j.id === selectedId)
      ? selectedId
      : jobs[0]?.id ?? null;
  const selected = activeId ? jobById(jobs, activeId) : undefined;
  const match = activeId ? matchForJob(matches, activeId) : undefined;

  const popular = filters?.skills.map((s) => s.value) ?? [];
  const cities = cityValues(filters, jobs.map((j) => j.city), city);
  const levels = filterValues(filters?.levels, jobs.map((j) => j.level), level);
  const workTypes = filterValues(filters?.workTypes, jobs.map((j) => j.workType), workType);

  const hasActiveFilters = Boolean(keyword) || city !== "all" || level !== "all" || workType !== "all";

  function clearFilters() {
    setKeyword("");
    setCity("all");
    setLevel("all");
    setWorkType("all");
    if (queryString) {
      setSearchParams({}, { replace: true });
    }
  }

  const [applying, setApplying] = useState(false);
  const [loginPrompt, setLoginPrompt] = useState(false);

  /** Ứng viên: mở modal ứng tuyển (C05); khách: đăng nhập; recruiter/admin: về trang quản lý. */
  function goApply() {
    if (!user) {
      if (selected) setLoginPrompt(true);
      else navigate("/login");
      return;
    }
    if (isCandidate) {
      setApplying(true);
      return;
    }
    navigate(accountPath(user));
  }

  return (
    <>
      <SiteHeader active="jobs" mode="public" />

      <section style={{ padding: "56px 0 32px", borderBottom: "1px solid var(--line)" }}>
        <div className="wrap" style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <p className="kicker">{filters ? `${filters.total} việc làm` : "Việc làm"} IT đang tuyển</p>
          <h1 style={{ maxWidth: 820, fontSize: 52 }}>Việc làm IT hợp với bạn, xếp theo kỹ năng và CV.</h1>
          <p className="muted" style={{ maxWidth: 640, fontSize: 17 }}>
            Tìm theo vị trí, kỹ năng hoặc công ty. Tải CV lên để xem mức phù hợp và luyện phỏng vấn cho đúng tin bạn
            ứng tuyển.
          </p>
          <form className="search" role="search" style={{ marginTop: 8 }} onSubmit={(e) => e.preventDefault()}>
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
                {cities.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </label>
            <button type="submit" className="btn btn-p">Tìm việc</button>
          </form>
          <div className="row" style={{ gap: 8 }}>
            <select
              className="input"
              aria-label="Cấp bậc"
              style={{ height: 38, width: "auto", paddingRight: 28, fontSize: 13.5, fontWeight: 600, borderRadius: 19 }}
              value={level}
              onChange={(e) => setLevel(e.target.value)}
            >
              <option value="all">Cấp bậc: Tất cả</option>
              {levels.map((lv) => (
                <option key={lv} value={lv}>{lv}</option>
              ))}
            </select>
            <select
              className="input"
              aria-label="Hình thức"
              style={{ height: 38, width: "auto", paddingRight: 28, fontSize: 13.5, fontWeight: 600, borderRadius: 19 }}
              value={workType}
              onChange={(e) => setWorkType(e.target.value)}
            >
              <option value="all">Hình thức: Tất cả</option>
              {workTypes.map((wt) => (
                <option key={wt} value={wt}>{wt}</option>
              ))}
            </select>
            {city !== "all" ? (
              <button type="button" className="tag tag-on" onClick={() => setCity("all")}>
                {city} ×
              </button>
            ) : null}
            {level !== "all" ? (
              <button type="button" className="tag tag-on" onClick={() => setLevel("all")}>
                {level} ×
              </button>
            ) : null}
            {workType !== "all" ? (
              <button type="button" className="tag tag-on" onClick={() => setWorkType("all")}>
                {workType} ×
              </button>
            ) : null}
            {hasActiveFilters ? (
              <button type="button" className="btn btn-link small" style={{ marginLeft: 4 }} onClick={clearFilters}>
                Xóa lọc
              </button>
            ) : null}
          </div>
          {popular.length ? (
            <div className="row" style={{ gap: 8 }}>
              <span className="small muted" style={{ marginRight: 4 }}>Từ khóa phổ biến:</span>
              {popular.map((k) => (
                <button key={k} type="button" className={keyword === k ? "tag tag-on" : "tag"}
                  onClick={() => setKeyword(keyword === k ? "" : k)}>
                  {k}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </section>

      <section style={{ padding: "24px 0 56px" }}>
        <div className="wrap" style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "flex-start" }}>
          <div style={{ flex: "999 1 520px", minWidth: 0, display: "flex", flexDirection: "column", gap: 12 }}>
            <div className="between">
              <p>
                <strong className="disp" style={{ fontSize: 22 }}>{list.loaded ? list.total : "…"}</strong>{" "}
                <span className="muted">
                  việc làm{keyword ? ` "${keyword}"` : ""}{city !== "all" ? ` tại ${city}` : ""}
                </span>
              </p>
              <span className="small muted">Mới nhất trước</span>
            </div>
            {!user ? (
              <div className="note small">
                Đăng nhập và tải CV để xem % phù hợp trên từng tin.{" "}
                <Link to="/login" style={{ fontWeight: 700, textDecoration: "underline" }}>Đăng nhập</Link>
              </div>
            ) : null}
            {jobs.length === 0 && !list.loaded ? (
              <Loading variant="block" label="Đang tải việc làm…" />
            ) : jobs.length === 0 ? (
              <EmptyNote>Chưa có tin phù hợp với bộ lọc hiện tại. Thử đổi thành phố hoặc từ khóa.</EmptyNote>
            ) : (
              <>
              {jobs.map((job, i) => (
                <JobCard
                  key={job.id}
                  job={job}
                  match={matchForJob(matches, job.id)}
                  showMatch={isCandidate}
                  active={job.id === activeId}
                  delayMs={(i % PAGE_SIZE) * 40}
                  onClick={() => setSelectedId(job.id)}
                />
              ))}
              <LoadMoreSentinel hasMore={!list.last} loading={list.loading} onLoadMore={loadMore} />
              </>
            )}
          </div>

          <aside className="card" style={{ flex: "1 1 380px", minWidth: 0, maxWidth: 460, position: "sticky", top: 16,
            maxHeight: "calc(100vh - 32px)", overflowY: "auto" }}>
            {selected ? (
              <>
                <div className="row" style={{ gap: 14, flexWrap: "nowrap", alignItems: "flex-start" }}>
                  <JobLogo initials={selected.logo} />
                  <div style={{ minWidth: 0 }}>
                    <h3>{selected.title}</h3>
                    <p className="small" style={{ color: "var(--brand)", fontWeight: 600 }}>{selected.company}</p>
                  </div>
                </div>
                <p className="salary-hl" style={{ marginTop: 14, fontSize: 17 }}>{selected.salary}</p>
                {isCandidate && match ? (
                  <p className="match" style={{ marginTop: 6 }}>{matchLabel(match)} với CV của bạn</p>
                ) : null}
                <div className="row" style={{ marginTop: 14, gap: 8, flexWrap: "nowrap" }}>
                  <Button variant="primary" onClick={goApply} style={{ flex: 1 }}>
                    {isRecruiter ? "Trang tuyển dụng" : "Ứng tuyển"}
                  </Button>
                  {!user ? (
                    <Button variant="ghost" to={`/jobs/${selected.id}`}>Xem chi tiết</Button>
                  ) : null}
                </div>
                <dl style={{ margin: "18px 0 0", display: "grid", gridTemplateColumns: "120px 1fr", gap: "8px 12px", fontSize: 14 }}>
                  <dt className="muted">Địa điểm</dt><dd style={{ margin: 0 }}>{selected.location}</dd>
                  <dt className="muted">Hình thức</dt><dd style={{ margin: 0 }}>{selected.workType}</dd>
                  <dt className="muted">Cấp bậc</dt>
                  <dd style={{ margin: 0 }}>{selected.level}{selected.minYears ? ` · ${selected.minYears}+ năm` : ""}</dd>
                  <dt className="muted">Đăng</dt><dd style={{ margin: 0 }}>{selected.postedAgo}</dd>
                </dl>
                <div className="row" style={{ gap: 6, marginTop: 14 }}>
                  {selected.requiredSkills.map((s) => <span key={s} className="tag tag-on">{s}</span>)}
                  {selected.preferredSkills.map((s) => <span key={s} className="tag">{s}</span>)}
                </div>
                <hr className="hr" style={{ margin: "18px 0" }} />
                <h4>Mô tả công việc</h4>
                <p className="small job-sum-desc" style={{ marginTop: 8, color: "var(--ink-soft)", whiteSpace: "pre-line" }}>
                  {selected.description || "Nhà tuyển dụng chưa thêm mô tả."}
                </p>
                {isCandidate && match?.reasons[0] ? (
                  <div className="note small" style={{ marginTop: 14 }}>{match.reasons[0]}</div>
                ) : !user ? (
                  <div className="note small" style={{ marginTop: 14 }}>
                    Tạo tài khoản ứng viên và tải CV để xem mức phù hợp theo hồ sơ của bạn.
                  </div>
                ) : null}
              </>
            ) : (
              <>
                <h3>Chi tiết việc làm</h3>
                <p className="muted small" style={{ marginTop: 6 }}>Chọn một tin bên trái để xem mô tả, kỹ năng và mức lương.</p>
              </>
            )}
          </aside>
        </div>
      </section>
      {applying && selected ? (
        <ApplyModal
          job={{ id: selected.id, title: selected.title, company: selected.company, location: selected.location,
            matchLabel: match ? matchLabel(match) : null }}
          onClose={() => setApplying(false)}
          onApplied={() => { setApplying(false); toast("Đã gửi đơn. Nhà tuyển dụng sẽ nhận được thông báo."); }}
        />
      ) : null}
      {loginPrompt && selected ? (
        <LoginPromptModal jobTitle={selected.title} redirect={`/candidate/jobs/${selected.id}`} onClose={() => setLoginPrompt(false)} />
      ) : null}
    </>
  );
}
