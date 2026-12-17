import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Button,
  Can,
  EmptyNote,
  PageHead,
  Pager,
  RecruiterLayout,
  Table,
  Loading,
} from "../../components/common";
import { jobsApi, type JobDto } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { usePagedQuery } from "../../hooks/usePagedQuery";
import { jobBadge, shortDate } from "../../utils/format";
import { mapJob } from "../../utils/mappers";

type JobStatusTab = "ALL" | "PUBLISHED" | "DRAFT" | "CLOSED" | "EXPIRED" | "LOCKED";

const STATUS_TABS: ReadonlyArray<{ key: JobStatusTab; label: string }> = [
  { key: "ALL", label: "Tất cả" },
  { key: "PUBLISHED", label: "Đang đăng" },
  { key: "DRAFT", label: "Nháp" },
  { key: "CLOSED", label: "Đã đóng" },
  { key: "EXPIRED", label: "Hết hạn" },
  { key: "LOCKED", label: "Bị khoá" },
];

export function RecruiterJobsPage() {
  const { toast } = useToast();
  const [tab, setTab] = useState<JobStatusTab>("ALL");
  const [keyword, setKeyword] = useState("");
  const [debouncedKeyword, setDebouncedKeyword] = useState("");
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [countsVersion, setCountsVersion] = useState(0);
  const [busyId, setBusyId] = useState<number | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const { can } = useAuth();
  const canReadApps = can("COM_APPLICATIONS:VIEW");

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedKeyword(keyword.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [keyword]);

  const { data, loading, page, setPage, reload } = usePagedQuery(
    (currentPage) => jobsApi.mine({ status: tab, keyword: debouncedKeyword, page: currentPage, size: 10 }),
    [tab, debouncedKeyword],
  );

  useEffect(() => {
    let active = true;
    jobsApi.mineCounts({ keyword: debouncedKeyword }).then((result) => {
      if (active) setCounts(result);
    }).catch((e) => {
      if (active) toast(e instanceof Error ? e.message : "Không tải được số lượng tin");
    });
    return () => { active = false; };
  }, [debouncedKeyword, countsVersion, toast]);

  useEffect(() => {
    if (!loading && data && data.content.length === 0 && page > 0 && data.pageNumber === page) {
      setPage(page - 1);
    }
  }, [data, loading, page, setPage]);

  function reloadJobs() {
    reload();
    setCountsVersion((v) => v + 1);
  }

  const jobs = data?.content ?? [];

  async function handleStatusChange(
    jobId: number,
    nextStatus: "CLOSED" | "PUBLISHED"
  ) {
    setBusyId(jobId);
    try {
      await jobsApi.updateStatus(jobId, nextStatus);
      toast(
        nextStatus === "CLOSED"
          ? "Đã đóng tin tuyển dụng"
          : "Đã mở lại tin tuyển dụng"
      );
      reloadJobs();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Cập nhật trạng thái thất bại");
    } finally {
      setBusyId(null);
    }
  }

  async function handleRenew(job: JobDto) {
    setBusyId(job.id);
    try {
      await jobsApi.renew(job.id);
      toast(`Đã gia hạn tin “${job.title}” thêm 30 ngày`);
      reloadJobs();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Gia hạn tin thất bại");
    } finally {
      setBusyId(null);
    }
  }

  async function handleDelete(job: JobDto) {
    setBusyId(job.id);
    try {
      await jobsApi.remove(job.id);
      toast(`Đã xoá tin nháp “${job.title}”`);
      reloadJobs();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Không xoá được tin nháp");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <RecruiterLayout active="jobs">
      <PageHead
        title="Tin tuyển dụng"
        description="Đăng, đóng và mở lại tin tuyển dụng của công ty."
        actions={
          <Can perm="COM_JOBS:EDIT">
            <Button variant="primary" to="/recruiter/jobs/new">
              + Đăng tin mới
            </Button>
          </Can>
        }
      />

      <div className="tabs" role="tablist" aria-label="Lọc theo trạng thái tin">
        {STATUS_TABS.map((t) => {
          const active = tab === t.key;
          return (
            <button
              key={t.key}
              type="button"
              role="tab"
              aria-selected={active}
              className={active ? "tab tab-on" : "tab"}
              onClick={() => setTab(t.key)}
            >
              {t.label}
              <span className="count">{counts[t.key] ?? 0}</span>
            </button>
          );
        })}
      </div>

      <div className="row">
        <div className="field" style={{ flex: "1 1 280px", maxWidth: 380 }}>
          <input
            className="input"
            type="search"
            placeholder="Tìm theo tiêu đề tin"
            aria-label="Tìm theo tiêu đề tin"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
        </div>
      </div>

      {data === null ? (
        <Loading variant="block" label="Đang tải…" />
      ) : (
        <div ref={listRef} className={loading ? "list-loading" : undefined}>
          {jobs.length === 0 ? (
            <EmptyNote>
              {tab === "ALL" && !debouncedKeyword
                ? "Chưa có tin tuyển dụng nào. Nhấn “+ Đăng tin mới” để bắt đầu."
                : "Không có tin nào khớp bộ lọc hiện tại."}
            </EmptyNote>
          ) : (
            <Table>
              <thead>
                <tr>
                  <th>Tin</th>
                  {canReadApps ? <th>Ứng viên</th> : null}
                  <th>Ngày đăng</th>
                  <th>Trạng thái</th>
                  <th style={{ textAlign: "right" }}>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => {
                  const badge = jobBadge(j.status);
                  const mapped = mapJob(j);
                  const status = (j.status ?? "").toUpperCase();
                  const isBusy = busyId === j.id;
                  return (
                    <tr key={j.id}>
                      <td>
                        <p style={{ fontWeight: 650 }}>{j.title}</p>
                        <p className="tiny muted">
                          {[mapped.location, mapped.salary].filter(Boolean).join(" · ")}
                          {j.deadline ? ` · Hạn ${shortDate(j.deadline)}` : ""}
                        </p>
                        {status === "LOCKED" && j.lockReason ? (
                          <p className="tiny" style={{ color: "var(--danger)", marginTop: 2 }}>
                            Khoá: {j.lockReason}{j.lockNote ? ` — ${j.lockNote}` : ""}
                          </p>
                        ) : null}
                      </td>
                      {canReadApps ? <td>{j.applicantsCount ?? 0}</td> : null}
                  <td className="small muted">{shortDate(j.postedAt) || "—"}</td>
                  <td>
                    <span className={badge.cls}>{badge.label}</span>
                  </td>
                  <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                    <Can perm="COM_JOBS:EDIT">
                      <div className="row" style={{ gap: 6, justifyContent: "flex-end" }}>
                        {status !== "LOCKED" ? (
                          <Link to={`/recruiter/jobs/${j.id}/edit`} className="btn btn-g btn-sm">
                            Sửa
                          </Link>
                        ) : null}
                        {status === "PUBLISHED" ? (
                          <Button
                            variant="ghost"
                            size="sm"
                            disabled={isBusy}
                            onClick={() => void handleStatusChange(j.id, "CLOSED")}
                          >
                            {isBusy ? "Đang xử lý…" : "Đóng tin"}
                          </Button>
                        ) : status === "DRAFT" ? (
                          <>
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={isBusy}
                              onClick={() => void handleStatusChange(j.id, "PUBLISHED")}
                            >
                              Đăng tin
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              style={{ color: "var(--danger)" }}
                              disabled={isBusy}
                              onClick={() => void handleDelete(j)}
                            >
                              Xoá
                            </Button>
                          </>
                        ) : status === "CLOSED" ? (
                          <>
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={isBusy}
                              onClick={() => void handleStatusChange(j.id, "PUBLISHED")}
                            >
                              Mở lại
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={isBusy}
                              onClick={() => void handleRenew(j)}
                            >
                              Gia hạn
                            </Button>
                          </>
                        ) : status === "EXPIRED" ? (
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={isBusy}
                            onClick={() => void handleRenew(j)}
                          >
                            Gia hạn (+30 ngày)
                          </Button>
                        ) : null}
                      </div>
                    </Can>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </Table>
          )}
        </div>
      )}
      <Pager data={data} onPage={setPage} loading={loading} scrollTo={listRef} />
    </RecruiterLayout>
  );
}
