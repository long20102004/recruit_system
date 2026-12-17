import { useEffect, useState } from "react";
import {
  BandBadge,
  Button,
  Chip,
  EmptyNote,
  Field,
  MatchExplain,
  PageHead,
  Panel,
  RecruiterLayout,
  TextSelect, Can,
  Loading,
} from "../../components/common";
import {
  MAX_PAGE_SIZE,
  jobsApi,
  matchingApi,
  type JobDto,
  type MatchDto,
} from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { pct } from "../../utils/format";

export function RecruiterMatchingPage() {
  const { toast } = useToast();
  const { can } = useAuth();
  const canReadOwnJobs = can("COM_MATCHING:VIEW");
  const [jobs, setJobs] = useState<JobDto[]>([]);
  const [jobId, setJobId] = useState<number | "">("");
  const [matches, setMatches] = useState<MatchDto[]>([]);
  const [busy, setBusy] = useState(false);
  const [jobsLoading, setJobsLoading] = useState(true);
  const [matchesLoading, setMatchesLoading] = useState(false);

  useEffect(() => {
    (canReadOwnJobs ? jobsApi.mine({ size: MAX_PAGE_SIZE }) : jobsApi.list({ size: MAX_PAGE_SIZE }))
      .then(({ content: list }) => {
        setJobs(list);
        if (list[0]) setJobId(list[0].id);
      })
      .catch((e) => toast(e.message))
      .finally(() => setJobsLoading(false));
  }, [toast, canReadOwnJobs]);

  useEffect(() => {
    if (!jobId) return;
    setMatchesLoading(true);
    matchingApi
      .forJob(Number(jobId), { size: MAX_PAGE_SIZE })
      .then((p) => setMatches(p.content))
      .catch(() => setMatches([]))
      .finally(() => setMatchesLoading(false));
  }, [jobId]);

  async function run() {
    if (!jobId) return;
    setBusy(true);
    try {
      // một lần gọi xếp hạng mọi ứng viên đã nộp đơn
      const ranked = await matchingApi.refreshJob(Number(jobId));
      setMatches(ranked);
      toast(ranked.length ? "Đã cập nhật xếp hạng ứng viên" : "Chưa có ứng viên nộp đơn có CV đã phân tích");
    } catch (e) {
      toast(e instanceof Error ? e.message : "Không xếp hạng được. Thử lại.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <RecruiterLayout active="matching">
        <PageHead
          title="Xếp hạng matching"
          description="Xếp hạng ứng viên theo kỹ năng và mức phù hợp với tin đã chọn."
          actions={
            <Can perm={["COM_MATCHING:EDIT", "SYS_DATA_ACCESS:EDIT"]}>
              <Button variant="primary" onClick={run} disabled={busy || !jobId}>
                {busy ? "Đang chạy…" : "Chạy matching"}
              </Button>
            </Can>
          }
        />

        <Panel>
          <Field label="Chọn tin tuyển dụng">
            <TextSelect
              value={jobId}
              disabled={jobsLoading}
              onChange={(e) =>
                setJobId(e.target.value ? Number(e.target.value) : "")
              }
            >
              {jobsLoading ? <option value="">Đang tải tin tuyển dụng…</option> : null}
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.title}
                </option>
              ))}
            </TextSelect>
          </Field>

          {jobsLoading || matchesLoading ? (
            <Loading variant="block" label="Đang tải kết quả matching…" />
          ) : matches.length === 0 ? (
            <EmptyNote>
              Chưa có kết quả. Bấm “Chạy matching” để ghép ứng viên với tin đã
              chọn.
            </EmptyNote>
          ) : (
            matches.map((m) => (
              <article
                key={m.id}
                className="match-item"
                style={{ marginTop: "1rem" }}
              >
                <div>
                  <h3 style={{ margin: "0 0 .35rem" }}>
                    {m.rankPosition ? `#${m.rankPosition} · ` : ""}
                    {m.candidateName} · {pct(Number(m.overallScore))}%{" "}
                    {m.band ? <BandBadge band={m.band} /> : null}
                  </h3>
                  {m.capApplied ? (
                    <p className="muted">Điểm bị giới hạn: thiếu kỹ năng bắt buộc.</p>
                  ) : null}
                  <div className="job-tags">
                    {(m.matchedSkills ?? []).map((s) => (
                      <Chip key={s} tone="ok">
                        {s}
                      </Chip>
                    ))}
                    {(m.partialSkills ?? []).map((s) => (
                      <Chip key={`p-${s}`} tone="near">
                        Gần đúng: {s}
                      </Chip>
                    ))}
                    {(m.missingSkills ?? []).map((s) => (
                      <Chip key={`x-${s}`} tone="warn">
                        Thiếu: {s}
                      </Chip>
                    ))}
                  </div>
                  {m.band ? (
                    <MatchExplain matchId={m.id} />
                  ) : (
                    <p className="muted">
                      {(m.reasons ?? []).join(" · ") || "—"}
                    </p>
                  )}
                </div>
              </article>
            ))
          )}
        </Panel>
    </RecruiterLayout>
  );
}
