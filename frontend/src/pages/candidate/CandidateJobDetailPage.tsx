import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApplyModal, BandBadge, Button, Can, EmptyNote, JobLogo, LoginPromptModal, MatchExplain, SiteHeader, Loading } from "../../components/common";
import { MAX_PAGE_SIZE, jobsApi, matchingApi } from "../../api/client";
import { savedJobsMock } from "../../api/mock/candidateMock";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { mapJob, mapMatch } from "../../utils/mappers";
import { pct } from "../../utils/format";
import { blockedNote, matchLabel } from "../../utils/match";
import { parseJobText } from "../../utils/jobText";
import type { Job, MatchResult } from "../../types";

function TextBlock({ text, title, splitCommas = false }: { text: string; title?: string; splitCommas?: boolean }) {
  const blocks = parseJobText(text, { title, splitCommas });
  return (
    <div className="jd-rich">
      {blocks.map((b, i) =>
        b.type === "heading" ? (
          b.level === 1 ? <h4 key={i} className="jd-h1">{b.text}</h4> : <p key={i} className="jd-h2">{b.text}</p>
        ) : b.type === "paragraph" ? (
          <p key={i}>{b.text}</p>
        ) : (
          <ul key={i}>
            {b.items.map((item, j) => (
              <li key={j}>
                {item.text}
                {item.sub.length ? <ul>{item.sub.map((x, k) => <li key={k}>{x}</li>)}</ul> : null}
              </li>
            ))}
          </ul>
        ),
      )}
    </div>
  );
}

export function CandidateJobDetailPage() {
  const { jobId } = useParams();
  const { user, can } = useAuth();
  const { toast } = useToast();
  const canReadMatch = can("CAN_MATCHING:VIEW");
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [match, setMatch] = useState<MatchResult | null>(null);
  const [applying, setApplying] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveBusy, setSaveBusy] = useState(false);
  const [similar, setSimilar] = useState<Job[]>([]);
  const [loginPrompt, setLoginPrompt] = useState(false);
  /** Khách và tài khoản không phải ứng viên xem bản công khai (/jobs/:id). */
  const isCandidate = user?.accountType === "CANDIDATE";
  const detailBase = isCandidate ? "/candidate/jobs" : "/jobs";

  useEffect(() => {
    if (!job) return;
    const skills = new Set(job.requiredSkills.map((x) => x.toLowerCase()));
    jobsApi.list({ size: MAX_PAGE_SIZE })
      .then((p) => setSimilar(p.content.map(mapJob)
        .filter((j) => j.id !== job.id)
        .map((j) => ({ j, n: j.requiredSkills.filter((x) => skills.has(x.toLowerCase())).length }))
        .filter((x) => x.n > 0)
        .sort((a, b) => b.n - a.n)
        .slice(0, 4)
        .map((x) => x.j)))
      .catch(() => setSimilar([]));
  }, [job]);

  useEffect(() => {
    const id = Number(jobId);
    if (!Number.isFinite(id)) {
      setLoading(false);
      return;
    }
    jobsApi
      .get(id)
      .then((dto) => setJob(mapJob(dto)))
      .catch((e) => toast(e instanceof Error ? e.message : "Không tải được tin tuyển dụng"))
      .finally(() => setLoading(false));
  }, [jobId, toast]);

  useEffect(() => {
    if (!canReadMatch) return;
    matchingApi
      .mine({ size: MAX_PAGE_SIZE })
      .then((page) => setMatch(page.content.map(mapMatch).find((m) => m.jobId === String(jobId)) ?? null))
      .catch(() => setMatch(null));
  }, [jobId, canReadMatch]);

  useEffect(() => {
    const numericId = Number(jobId);
    if (!Number.isFinite(numericId) || user?.accountType !== "CANDIDATE") return;
    savedJobsMock
      .list()
      .then((items) => setSaved(items.some((x) => x.jobId === numericId)))
      .catch(() => setSaved(false));
  }, [jobId, user]);

  const id = Number(jobId);

  function apply() {
    setApplying(true);
  }

  async function toggleSave() {
    if (!Number.isFinite(id)) return;
    setSaveBusy(true);
    try {
      if (saved) {
        await savedJobsMock.unsave(id);
        setSaved(false);
        toast("Đã bỏ lưu tin tuyển dụng.");
      } else {
        await savedJobsMock.save(id);
        setSaved(true);
        toast("Đã lưu tin tuyển dụng.");
      }
    } catch (e) {
      toast(e instanceof Error ? e.message : "Không thể cập nhật trạng thái lưu tin");
    } finally {
      setSaveBusy(false);
    }
  }

  const blocked = match ? blockedNote(match) : null;
  const have = new Set((match?.matchedSkills ?? []).map((x) => x.toLowerCase()));
  const sections: { title: string; text: string; commas?: boolean }[] = job
    ? [
        { title: "Mô tả công việc", text: job.description },
        { title: "Yêu cầu", text: job.requirements, commas: true },
        { title: "Trách nhiệm", text: job.responsibilities, commas: true },
      ].filter((x) => x.text && x.text.trim())
    : [];

  return (
    <>
      <SiteHeader active={isCandidate ? "home" : "jobs"} mode={isCandidate ? "candidate" : "public"} />
      <div className="wrap" style={{ paddingTop: 20, paddingBottom: 64, display: "flex", flexDirection: "column", gap: 20 }}>
        <nav aria-label="Breadcrumb" className="small muted row" style={{ gap: 6 }}>
          {isCandidate ? (
            <>
              <Link to="/candidate">Tổng quan</Link>
              <span>/</span>
              <Link to="/candidate/matching">Việc phù hợp</Link>
            </>
          ) : (
            <Link to="/jobs">Việc làm IT</Link>
          )}
          <span>/</span>
          <span style={{ color: "var(--ink)" }}>{job?.title ?? "Chi tiết"}</span>
        </nav>

        {loading ? (
          <Loading variant="block" label="Đang tải tin tuyển dụng…" />
        ) : !job ? (
          <EmptyNote>Không tìm thấy tin tuyển dụng này.</EmptyNote>
        ) : (
          <div style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "flex-start" }}>
            <main style={{ flex: "999 1 560px", minWidth: 0, display: "flex", flexDirection: "column", gap: 20 }}>
              <section className="card" style={{ padding: 28, display: "flex", flexDirection: "column", gap: 16 }}>
                <div className="row" style={{ gap: 18, flexWrap: "nowrap", alignItems: "flex-start" }}>
                  <JobLogo initials={job.logo} className="logo-lg" />
                  <div style={{ minWidth: 0, display: "flex", flexDirection: "column", gap: 6 }}>
                    <div className="row" style={{ gap: 8 }}>
                      {job.hot ? <span className="badge b-hot">HOT</span> : null}
                      <span className="tiny muted">{job.postedAgo}</span>
                    </div>
                    <h1 style={{ fontSize: 32 }}>{job.title}</h1>
                    <span style={{ color: "var(--brand)", fontWeight: 650 }}>{job.company}</span>
                  </div>
                </div>
                <p className="salary-hl" style={{ fontSize: 20 }}>{job.salary}</p>
                <div className="row" style={{ gap: "8px 20px", fontSize: 14, color: "var(--ink-soft)" }}>
                  {[job.location, job.workType, job.level, job.minYears > 0 ? `${job.minYears}+ năm` : "Không yêu cầu kinh nghiệm"]
                    .filter(Boolean)
                    .map((x) => <span key={x}>{x}</span>)}
                </div>
                <div className="row" style={{ gap: 10 }}>
                  {!job.open ? (
                    <Button variant="primary" disabled style={{ flex: "1 1 240px" }}>Đã ngừng nhận hồ sơ</Button>
                  ) : user ? (
                    <Can perm="CAN_APPLICATIONS:EDIT">
                      <Button variant="primary" onClick={apply} style={{ flex: "1 1 240px" }}>Ứng tuyển ngay</Button>
                    </Can>
                  ) : (
                    <Button variant="primary" onClick={() => setLoginPrompt(true)} style={{ flex: "1 1 240px" }}>Ứng tuyển ngay</Button>
                  )}
                  {user?.accountType === "CANDIDATE" ? (
                    <Button variant="ghost" disabled={saveBusy} onClick={() => void toggleSave()}>
                      {saved ? "Đã lưu ✓" : "Lưu tin"}
                    </Button>
                  ) : null}
                  <Can perm="CAN_INTERVIEW:EDIT">
                    <Button variant="ghost"
                      to={Number.isFinite(id) ? `/candidate/interview?jobId=${id}` : "/candidate/interview"}>
                      Luyện phỏng vấn cho tin này
                    </Button>
                  </Can>
                </div>
              </section>

              {match ? (
                <section className="card" style={{ padding: 24, display: "flex", gap: 24, flexWrap: "wrap", alignItems: "center",
                  background: "var(--brand-soft)", borderColor: "#cdd6f0" }}>
                  <div style={{ flex: "0 0 auto", textAlign: "center" }}>
                    {match.band ? <BandBadge band={match.band} /> : (
                      <p className="disp" style={{ fontSize: 48, color: "var(--brand)" }}>{pct(match.score)}%</p>
                    )}
                    <p className="small" style={{ color: "var(--brand-deep)", fontWeight: 600, marginTop: 6 }}>{match.band ? "so với CV của bạn" : "phù hợp với CV của bạn"}</p>
                  </div>
                  <div style={{ flex: "1 1 420px", display: "flex", flexDirection: "column", gap: 10 }}>
                    {(match.band ? [] : [
                      ["Kỹ năng", match.skillOverlap],
                      ["Ngữ nghĩa", match.semanticSimilarity],
                    ]).map(([n, v]) => (
                      <div key={n as string} style={{ display: "grid", gridTemplateColumns: "110px 1fr 44px", gap: 12, alignItems: "center", fontSize: 13.5 }}>
                        <span style={{ fontWeight: 600 }}>{n}</span>
                        <div className="meter"><span style={{ width: `${pct(v as number)}%` }} /></div>
                        <span style={{ textAlign: "right", fontWeight: 650 }}>{pct(v as number)}</span>
                      </div>
                    ))}
                    <p className="small" style={{ color: "var(--brand-deep)" }}>
                      {match.matchedSkills.length ? `Đã có: ${match.matchedSkills.join(", ")}` : ""}
                      {match.missingSkills.length ? (
                        <>{match.matchedSkills.length ? " · " : ""}Còn thiếu: <strong>{match.missingSkills.join(", ")}</strong></>
                      ) : null}
                    </p>
                    {blocked ? <p className="small" style={{ color: "var(--warn)" }}>{blocked}</p> : null}
                    <MatchExplain matchId={match.id} available={Boolean(match.band)} />
                  </div>
                </section>
              ) : null}

              <article className="card" style={{ padding: 28, display: "flex", flexDirection: "column", gap: 22 }}>
                {sections.map((sec) => (
                  <section key={sec.title}>
                    <h3 style={{ marginBottom: 10 }}>{sec.title}</h3>
                    <TextBlock text={sec.text} title={sec.title} splitCommas={sec.commas} />
                  </section>
                ))}
                {job.requiredSkills.length + job.preferredSkills.length > 0 ? (
                  <section>
                    <h3 style={{ marginBottom: 10 }}>Kỹ năng</h3>
                    <div className="row" style={{ gap: 6 }}>
                      {[...job.requiredSkills, ...job.preferredSkills].map((skill) => (
                        <span key={skill} className={have.has(skill.toLowerCase()) ? "tag tag-on" : "tag"}>{skill}</span>
                      ))}
                    </div>
                    {match ? <p className="help" style={{ marginTop: 8 }}>Kỹ năng tô màu là kỹ năng đã có trong CV của bạn.</p> : null}
                  </section>
                ) : null}
              </article>
            </main>

            <aside style={{ flex: "1 1 320px", minWidth: 0, maxWidth: 400, display: "flex", flexDirection: "column", gap: 20 }}>
              <section className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <div className="row" style={{ gap: 12, flexWrap: "nowrap" }}>
                  <JobLogo initials={job.logo} />
                  <div><h4>{job.company}</h4><p className="small muted">{job.city}</p></div>
                </div>
                <dl style={{ margin: 0, display: "grid", gridTemplateColumns: "110px 1fr", gap: "8px 12px", fontSize: 14 }}>
                  <dt className="muted">Mức lương</dt><dd style={{ margin: 0 }}>{job.salary}</dd>
                  <dt className="muted">Hình thức</dt><dd style={{ margin: 0 }}>{job.workType}</dd>
                  <dt className="muted">Cấp bậc</dt><dd style={{ margin: 0 }}>{job.level}</dd>
                  <dt className="muted">Kinh nghiệm</dt>
                  <dd style={{ margin: 0 }}>{job.minYears > 0 ? `từ ${job.minYears} năm` : "không yêu cầu"}</dd>
                  <dt className="muted">Địa điểm</dt><dd style={{ margin: 0 }}>{job.location}</dd>
                </dl>
              </section>
              {similar.length ? (
                <section className="card stack" style={{ gap: 0 }}>
                  <h4 style={{ marginBottom: 6 }}>Việc làm tương tự</h4>
                  {similar.map((s) => (
                    <Link key={s.id} to={`${detailBase}/${s.id}`}
                      style={{ display: "flex", gap: 12, padding: "12px 0", borderTop: "1px solid var(--line)", color: "inherit" }}>
                      <span className="logo logo-sm">{s.logo}</span>
                      <div style={{ minWidth: 0 }}>
                        <p style={{ fontWeight: 650, fontSize: 14 }}>{s.title}</p>
                        <p className="tiny muted">{s.company} · {s.city}</p>
                        <p className="tiny" style={{ color: "var(--ok)", fontWeight: 650 }}>{s.salary}</p>
                      </div>
                    </Link>
                  ))}
                </section>
              ) : null}
              {isCandidate ? (
                <Link to="/candidate/matching" className="btn btn-g">← Quay lại việc phù hợp</Link>
              ) : (
                <Link to="/jobs" className="btn btn-g">← Quay lại danh sách việc làm</Link>
              )}
            </aside>
          </div>
        )}
      </div>
      {applying && job ? (
        <ApplyModal
          job={{ id: job.id, title: job.title, company: job.company, location: job.location,
            matchLabel: match ? matchLabel(match) : null }}
          onClose={() => setApplying(false)}
          onApplied={() => { setApplying(false); toast("Đã gửi đơn. Nhà tuyển dụng sẽ nhận được thông báo."); }}
        />
      ) : null}
      {loginPrompt && job ? (
        <LoginPromptModal jobTitle={job.title} redirect={`/candidate/jobs/${job.id}`} onClose={() => setLoginPrompt(false)} />
      ) : null}
    </>
  );
}
