import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ApplyModal,
  Button,
  EmptyNote,
  MatchItem,
  SiteHeader,
  type ApplyTarget,
} from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import {
  accountApi,
  ApiError,
  MAX_PAGE_SIZE,
  cvsApi,
  jobsApi,
  matchingApi,
  type JobDto,
  type MatchDto,
} from "../../api/client";
import { useToast } from "../../context/ToastContext";
import type { MatchResult } from "../../types";
import { mapJob, mapMatch } from "../../utils/mappers";
import { byRank, matchLabel } from "../../utils/match";
import { locationSummary, type WorkLocation } from "../../utils/workLocations";
import { useJobFilters } from "../../utils/useJobFilters";

// Tin phù hợp theo địa điểm có thể nằm ngoài trang đầu của danh sách chung.
async function jobsForMatches(matches: MatchDto[], jobs: JobDto[]) {
  const known = new Set(jobs.map((job) => job.id));
  const missing = matches.filter((match) => !known.has(match.jobId));
  const extra = await Promise.all(missing.map((match) => jobsApi.get(match.jobId).catch(() => null)));
  return [...jobs, ...extra.filter((job): job is JobDto => job !== null)];
}

// Việc bị chặn bởi yêu cầu bắt buộc không tính là phù hợp cao. Engine cũ không có mức nên suy từ điểm.
const isHigh = (m: MatchResult) => !m.capApplied && (m.band ? m.band === "high" : m.score >= 0.8);
const isMid = (m: MatchResult) => (m.band ? m.band === "mid" : m.score >= 0.6 && m.score < 0.8);

export function CandidateMatchingPage() {
  const filters = useJobFilters();
  const { toast } = useToast();
  const [alertCutoff] = useState(() => Date.now() - 7 * 86_400_000);
  const [alertsEnabled, setAlertsEnabled] = useState(false);
  const [matches, setMatches] = useState<MatchDto[]>([]);
  const [locations, setLocations] = useState<WorkLocation[] | null>(null);
  const [jobs, setJobs] = useState<JobDto[]>([]);
  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [applying, setApplying] = useState<ApplyTarget | null>(null);
  const { can } = useAuth();
  const [scoreError, setScoreError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [form, jobList, stored, preferences] = await Promise.all([
      cvsApi.mine(),
      jobsApi.list({ size: MAX_PAGE_SIZE }).then((page) => page.content),
      matchingApi.mine({ size: MAX_PAGE_SIZE }).then((page) => page.content).catch((): MatchDto[] => []),
      cvsApi.workLocations().catch(() => null),
    ]);
    setReady(form.analyzed);
    setLocations(preferences?.locations ?? null);
    setJobs(form.analyzed ? await jobsForMatches(stored, jobList) : []);
    setMatches(form.analyzed ? stored : []);
    setScoreError(null);
  }, []);

  useEffect(() => {
    load()
      .catch((e) => toast(e instanceof Error ? e.message : "Không tải được việc phù hợp"))
      .finally(() => setLoading(false));
  }, [load, toast]);

  useEffect(() => {
    let active = true;
    accountApi.notifications().then(({ items }) => {
      if (active) setAlertsEnabled(items.find((item) => item.type === "JOB_ALERT")?.inApp ?? true);
    }).catch(() => { if (active) setAlertsEnabled(false); });
    return () => { active = false; };
  }, []);

  async function rematch() {
    setBusy(true);
    try {
      // Tin mới đăng từ lúc mở trang cũng có thể được chấm; không lấy được thì dùng danh sách đang có.
      const [scored, jobList, preferences] = await Promise.all([
        matchingApi.refreshMine(),
        jobsApi.list({ size: MAX_PAGE_SIZE }).then((page) => page.content).catch(() => jobs),
        cvsApi.workLocations().catch(() => null),
      ]);
      setLocations(preferences?.locations ?? null);
      setJobs(await jobsForMatches(scored, jobList));
      setMatches(scored);
      setScoreError(null);
      toast("Đã cập nhật việc phù hợp theo CV");
    } catch (e) {
      if (e instanceof ApiError && e.status === 400) {
        // CV không còn dùng được (ví dụ vừa xoá ở tab khác): hiện lại đúng trạng thái.
        toast(e.message);
        await load().catch(() => {});
      } else if (matches.length > 0) {
        toast("Giữ điểm đã lưu. Service chấm điểm đang không chạy.");
      } else {
        setScoreError(e instanceof Error ? e.message : "Không chấm được mức phù hợp");
        toast("Chưa thể cập nhật việc phù hợp. Vui lòng thử lại sau.");
      }
    } finally {
      setBusy(false);
    }
  }

  const ranked = matches.map(mapMatch).sort(byRank);

  const jobsById = new Map(jobs.map((job) => [job.id, job]));
  const alerts = alertsEnabled ? ranked.flatMap((match) => {
    const job = jobsById.get(Number(match.jobId));
    const published = job?.postedAt ? Date.parse(job.postedAt) : 0;
    return job && isHigh(match) && published >= alertCutoff ? [{ job, match }] : [];
  }).slice(0, 5) : [];

  const [band, setBand] = useState<"all" | "high" | "mid">("all");
  const shown = ranked.filter((r) => band === "all" || (band === "high" ? isHigh(r) : isMid(r)));

  return (
    <>
      <SiteHeader active="matching" mode="candidate" />
      <div className="wrap" style={{ paddingTop: 32, paddingBottom: 64, display: "flex", flexDirection: "column", gap: 22 }}>
        <div className="page-head" style={{ marginBottom: 0 }}>
          <div>
            <p className="kicker">Gợi ý việc làm bằng AI</p>
            <h1 style={{ fontSize: 34, marginTop: 6 }}>Việc phù hợp với CV của bạn</h1>
            <p className="small" style={{ marginTop: 10 }}>
              {locations && <>Nơi muốn làm việc · {locationSummary(locations, filters?.locations)} · </>}
              <Link to="/candidate/profile#work-locations" style={{ color: "var(--brand)", fontWeight: 600 }}>Chọn địa điểm</Link>
            </p>
          </div>
          {ready ? (
            <button type="button" className="btn btn-g" onClick={rematch} disabled={busy}>
              {busy ? "Đang tính lại…" : "Tính lại"}
            </button>
          ) : null}
        </div>

        <section className="card" style={{ display: "flex", gap: 28, flexWrap: "wrap", alignItems: "center",
          background: "var(--brand-soft)", borderColor: "#cdd6f0" }}>
          <div style={{ flex: "1 1 320px", display: "flex", flexDirection: "column", gap: 6 }}>
            <h3>Cách xếp mức phù hợp</h3>
            <p className="small" style={{ color: "var(--brand-deep)" }}>
              So khớp kỹ năng, kinh nghiệm và nội dung CV với từng tin đang mở. Bấm “Tính lại” sau khi sửa CV.
            </p>
          </div>
          <div className="row" style={{ gap: 24 }}>
            <div><p className="disp" style={{ fontSize: 28, color: "var(--brand)" }}>{ranked.length > 0 ? `TOP ${ranked.length}` : 0}</p><p className="tiny" style={{ color: "var(--brand-deep)" }}>công việc có kết quả phù hợp cao nhất</p></div>
          </div>
        </section>

        {alerts.length > 0 && (
          <section className="card stack">
            <h2 style={{ fontSize: 18 }}>Việc mới phù hợp trong 7 ngày qua</h2>
            {alerts.map(({ job, match }) => (
              <Link key={job.id} to={`/candidate/jobs/${job.id}`}>{job.title} · {matchLabel(match)}</Link>
            ))}
          </section>
        )}

        {ready && ranked.length > 0 ? (
          <div className="row" style={{ gap: 8 }}>
            {([["all", "Tất cả"], ["high", "Phù hợp cao"], ["mid", "Cân nhắc"]] as const).map(([k, label]) => (
              <button key={k} type="button" className={band === k ? "tag tag-on" : "tag"} onClick={() => setBand(k)}>
                {label}
              </button>
            ))}
          </div>
        ) : null}

        <section style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {loading ? (
            <EmptyNote>Đang kiểm tra hồ sơ…</EmptyNote>
          ) : !ready ? (
            <div className="note note-warn small">
              Bạn chưa có CV sẵn sàng. Tải lên hoặc tạo CV để xem việc phù hợp.{" "}
              <Link to="/candidate/cv" style={{ fontWeight: 700, textDecoration: "underline" }}>Tải CV</Link>
            </div>
          ) : ranked.length === 0 && locations?.length !== 0 ? (
            <EmptyNote>
              {scoreError || "Chưa có gợi ý. Bấm “Tính lại” hoặc thay đổi nơi muốn làm việc."}{" "}
              <Link to="/candidate/profile#work-locations">Xem địa điểm</Link>
            </EmptyNote>
          ) : ranked.length === 0 && jobs.length === 0 ? (
            <EmptyNote>CV đã được phân tích nhưng chưa có tin tuyển dụng để so khớp.</EmptyNote>
          ) : ranked.length === 0 ? (
            <>
              <div className="note small">
                {scoreError
                  ? `Chưa chấm được mức phù hợp (${scoreError}). Các tin đang mở:`
                  : "Chưa có điểm phù hợp. Các tin đang mở:"}
              </div>
              {jobs.map((job) => {
                const mapped = mapJob(job);
                return (
                  <article key={job.id} className="card between">
                    <div style={{ minWidth: 0 }}>
                      <h3>{mapped.title}</h3>
                      <p className="small muted">{mapped.company} · {mapped.location} · {mapped.salary}</p>
                      <p className="help" style={{ marginTop: 6 }}>
                        Kỹ năng yêu cầu: {mapped.requiredSkills.join(", ") || "Chưa khai báo"}
                      </p>
                    </div>
                    <Button variant="ghost" size="sm" to={`/candidate/jobs/${job.id}`}>Xem chi tiết</Button>
                  </article>
                );
              })}
            </>
          ) : shown.length === 0 ? (
            <EmptyNote>Không có tin ở mức này.</EmptyNote>
          ) : (
            shown.map((r, idx) => {
              const job = jobsById.get(Number(r.jobId));
              if (!job) return null;
              const mapped = mapJob(job);
              const match = r.rank ? r : { ...r, rank: idx + 1 };
              return (
                <MatchItem key={r.id} job={mapped} match={match}
                  actionHref={`/candidate/jobs/${job.id}`} actionLabel="Xem chi tiết"
                  onApply={can("CAN_APPLICATIONS:EDIT") ? () => setApplying({ id: job.id, title: mapped.title,
                    company: mapped.company, location: mapped.location, matchLabel: matchLabel(r) }) : undefined} />
              );
            })
          )}
        </section>
      </div>
      {applying ? (
        <ApplyModal job={applying} onClose={() => setApplying(null)}
          onApplied={() => { setApplying(null); toast("Đã gửi đơn. Nhà tuyển dụng sẽ nhận được thông báo."); }} />
      ) : null}
    </>
  );
}
