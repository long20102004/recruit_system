import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Button, EmptyNote, RecruiterLayout, Can, Loading } from "../../components/common";
import {
  MAX_PAGE_SIZE,
  applicationsApi,
  dashboardApi,
  jobsApi,
  type ApplicationDto,
  type JobDto,
  type RecruiterStatsDto,
} from "../../api/client";
import { getCompanyProfile, type CompanyVerificationStatus } from "../../api/mock/recruiterMock";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { applicationBadge, initials, jobBadge, shortDate } from "../../utils/format";

export function RecruiterHomePage() {
  const { toast } = useToast();
  const { can } = useAuth();
  const canReadJobs = can("COM_JOBS:VIEW");
  const canReadApps = can("COM_APPLICATIONS:VIEW");
  const [stats, setStats] = useState<RecruiterStatsDto | null>(null);
  const [jobs, setJobs] = useState<JobDto[]>([]);
  const [apps, setApps] = useState<ApplicationDto[]>([]);
  const [days, setDays] = useState(30);
  const [renewingId, setRenewingId] = useState<number | null>(null);
  const canReadCompany = can("COM_COMPANY:VIEW");
  const [companyStatus, setCompanyStatus] = useState<CompanyVerificationStatus | null>(null);
  const [now] = useState(() => Date.now());
  /** Chưa tải xong thì hiện "…" thay vì số 0 / "Chưa có", tránh hiểu nhầm. */
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    const [s, j, a] = await Promise.all([
      dashboardApi.recruiter(days),
      canReadJobs ? jobsApi.mine({ size: MAX_PAGE_SIZE }).then((p) => p.content) : Promise.resolve([]),
      canReadApps ? applicationsApi.recruiter({ size: MAX_PAGE_SIZE }).then((p) => p.content) : Promise.resolve([]),
    ]);
    setStats(s);
    setJobs(j);
    setApps(a);
  }, [days, canReadJobs, canReadApps]);

  useEffect(() => {
    load().catch((e) => toast(e instanceof Error ? e.message : "Không tải được dashboard")).finally(() => setLoaded(true));
  }, [load, toast]);

  useEffect(() => {
    if (!canReadCompany) return;
    let active = true;
    getCompanyProfile().then((c) => { if (active) setCompanyStatus(c.status); }).catch(() => undefined);
    return () => { active = false; };
  }, [canReadCompany]);

  async function handleRenew(jobId: number, title: string) {
    setRenewingId(jobId);
    try {
      await jobsApi.renew(jobId);
      toast(`Đã gia hạn tin “${title}” thêm 30 ngày.`);
      await load();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Gia hạn thất bại");
    } finally {
      setRenewingId(null);
    }
  }

  // Fallback khi dữ liệu backend chi tiết đang tải.
  const inRange = apps.filter((a) => a.appliedAt && now - Date.parse(a.appliedAt) <= days * 86_400_000);
  const count = (st: string) => stats?.funnel?.[st] ?? inRange.filter((a) => a.status === st).length;
  const drafts = stats?.draftJobsCount ?? jobs.filter((j) => j.status === "DRAFT").length;
  const newApps = stats?.newApplicationsCount ?? inRange.length;
  const submittedCount = stats?.funnel ? (stats.funnel.SUBMITTED ?? 0) : inRange.length;
  const company = jobs[0]?.company;
  const funnel: [string, number][] = [
    ["Đã nộp", submittedCount],
    ["Đang xem xét", count("REVIEWING")],
    ["Phỏng vấn", count("INTERVIEW")],
    ["Trúng tuyển", count("HIRED")],
    ["Từ chối", count("REJECTED")],
  ];
  const max = Math.max(1, ...funnel.map(([, v]) => v));
  const perJob = (jobId: number) => apps.filter((a) => a.jobId === jobId).length;
  const recent = [...apps].sort((x, y) => (y.appliedAt ?? "").localeCompare(x.appliedAt ?? "")).slice(0, 8);
  const expiringJobs = stats?.expiringJobs ?? [];

  return (
    <RecruiterLayout active="home">
      <div className="page-head" style={{ marginBottom: 0 }}>
        <div>
          <p className="kicker">{company ?? "Nhà tuyển dụng"}</p>
          <h1 style={{ fontSize: 32, marginTop: 4 }}>Tổng quan tuyển dụng</h1>
        </div>
        <div className="row">
          <select className="input" aria-label="Khoảng thời gian" style={{ width: "auto" }} value={days}
            onChange={(e) => setDays(Number(e.target.value))}>
            <option value={30}>30 ngày qua</option>
            <option value={7}>7 ngày qua</option>
          </select>
          <Can perm="COM_JOBS:EDIT">
            <Button variant="primary" to="/recruiter/jobs/new">+ Đăng tin mới</Button>
          </Can>
        </div>
      </div>

      {companyStatus === "DRAFT" || companyStatus === "REJECTED" ? (
        <div className="note note-warn">
          {companyStatus === "DRAFT" ? "Công ty chưa gửi duyệt nên chỉ soạn được tin nháp." : "Hồ sơ công ty bị từ chối."}{" "}
          <Can perm="COM_COMPANY:EDIT"><Link to="/recruiter/company/register" style={{ fontWeight: 650, textDecoration: "underline" }}>Hoàn tất hồ sơ để đăng tin</Link></Can>
        </div>
      ) : companyStatus === "PENDING" ? (
        <div className="note">Hồ sơ công ty đang chờ duyệt. Trong lúc chờ, bạn soạn được tin nháp.</div>
      ) : null}

      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 200px), 1fr))", gap: 20 }}>
        <div className="stat"><p className="l">Tin đang mở</p>
          <p className="v">{loaded ? stats?.openJobsCount ?? jobs.filter((j) => j.status === "PUBLISHED").length : "…"}</p>
          <p className="tiny muted">{drafts ? `${drafts} tin nháp` : "Hiển thị trên trang tìm việc"}</p></div>
        <div className="stat"><p className="l">Đơn mới ({days} ngày)</p>
          <p className="v">{loaded ? newApps : "…"}</p>
          <p className="tiny muted">
            Tổng {stats?.applicationsCount ?? apps.length} đơn
            {stats?.previousPeriodApplicationsCount != null ? ` · Kỳ trước: ${stats.previousPeriodApplicationsCount}` : ""}
          </p></div>
        <div className="stat"><p className="l">Chờ xử lý</p>
          <p className="v">{loaded ? stats?.pendingApplicationsCount ?? count("SUBMITTED") : "…"}</p>
          <p className="tiny muted">Đơn Đã nộp / Đang xem xét</p></div>
        <div className="stat"><p className="l">Phỏng vấn AI</p>
          <p className="v">{loaded ? stats?.completedInterviewsCount ?? 0 : "…"}</p>
          <p className="tiny muted">
            {stats?.averageInterviewScore != null
              ? `Điểm TB ${stats.averageInterviewScore.toFixed(1)}/10 · ${stats?.questionsCount ?? 0} câu hỏi`
              : `${stats?.questionsCount ?? 0} câu hỏi ngân hàng`}
          </p></div>
      </section>

      <section style={{ display: "flex", gap: 20, flexWrap: "wrap", alignItems: "flex-start" }}>
        <div className="card" style={{ flex: "1 1 360px", display: "flex", flexDirection: "column", gap: 12 }}>
          <h3 style={{ fontSize: 18 }}>Phễu ứng viên</h3>
          {funnel.map(([n, v]) => (
            <div key={n} style={{ display: "grid", gridTemplateColumns: "120px 1fr 40px", gap: 12, alignItems: "center", fontSize: 14 }}>
              <span>{n}</span>
              <div style={{ height: 22, background: "var(--sky)" }}>
                <div style={{ height: "100%", width: `${(v / max) * 100}%`, background: n === "Từ chối" ? "#cfc6ba" : "var(--brand)" }} />
              </div>
              <strong style={{ textAlign: "right" }}>{v}</strong>
            </div>
          ))}
        </div>
        <div className="card" style={{ flex: "1 1 360px", display: "flex", flexDirection: "column", gap: 4 }}>
          <div className="between" style={{ marginBottom: 8 }}>
            <h3 style={{ fontSize: 18 }}>Tin của bạn</h3>
            <Can perm="COM_JOBS:VIEW">
              <Link to="/recruiter/jobs" className="small" style={{ color: "var(--brand)", fontWeight: 650 }}>Tất cả tin</Link>
            </Can>
          </div>
          {!loaded ? <Loading label="Đang tải…" /> : jobs.length === 0 ? <p className="small muted">Chưa có tin. Hãy đăng vị trí mới.</p> : jobs.slice(0, 5).map((j) => {
            const b = jobBadge(j.status);
            return (
              <div key={j.id} className="between" style={{ padding: "10px 0", borderTop: "1px solid var(--line)" }}>
                <div>
                  <p style={{ fontWeight: 650, fontSize: 14 }}>{j.title}</p>
                  <p className="tiny muted">{perJob(j.id)} ứng viên</p>
                </div>
                <span className={b.cls}>{b.label}</span>
              </div>
            );
          })}
        </div>
      </section>

      {expiringJobs.length > 0 ? (
        <section className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <h3 style={{ fontSize: 18 }}>Tin sắp hết hạn</h3>
          {expiringJobs.map((ej) => (
            <div key={ej.id} className="between" style={{ padding: "8px 0", borderTop: "1px solid var(--line)" }}>
              <div>
                <p style={{ fontWeight: 650, fontSize: 14 }}>{ej.title}</p>
                <p className="tiny muted">Hết hạn: {shortDate(ej.deadline)} · {ej.applicantsCount} ứng viên</p>
              </div>
              <Button
                variant="ghost"
                size="sm"
                disabled={renewingId === ej.id}
                onClick={() => void handleRenew(ej.id, ej.title)}
              >
                {renewingId === ej.id ? "Đang gia hạn…" : "Gia hạn (+30 ngày)"}
              </Button>
            </div>
          ))}
        </section>
      ) : null}

      <section className="stack" style={{ gap: 12 }}>
        <div className="between">
          <h2 style={{ fontSize: 22 }}>Đơn ứng tuyển mới</h2>
          <Link to="/recruiter/candidates" className="btn btn-link">Quản lý đơn →</Link>
        </div>
        {!loaded ? (
          <Loading variant="block" label="Đang tải…" />
        ) : recent.length === 0 ? (
          <EmptyNote>Chưa có đơn ứng tuyển.</EmptyNote>
        ) : (
          <div className="tbl-box">
            <table className="tbl">
              <thead><tr><th>Ứng viên</th><th>Vị trí</th><th>Nộp</th><th>Trạng thái</th></tr></thead>
              <tbody>
                {recent.map((a) => {
                  const b = applicationBadge(a.status);
                  return (
                    <tr key={a.id}>
                      <td>
                        <div className="row" style={{ gap: 10, flexWrap: "nowrap" }}>
                          <span className="avatar">{initials(a.candidateName)}</span>
                          <span style={{ fontWeight: 650 }}>{a.candidateName}</span>
                        </div>
                      </td>
                      <td className="small">{a.jobTitle}</td>
                      <td className="small muted">{shortDate(a.appliedAt)}</td>
                      <td><span className={b.cls}>{b.label}</span></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </RecruiterLayout>
  );
}
