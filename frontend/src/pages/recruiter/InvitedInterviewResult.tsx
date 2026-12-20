import { useEffect, useState } from "react";
import { applicationsApi, type ApplicationInterviewDto } from "../../api/client";
import { EmptyNote, Loading } from "../../components/common";
import { interviewScore } from "../../utils/format";

export function InvitedInterviewResult({ applicationId }: { applicationId: number }) {
  const [result, setResult] = useState<ApplicationInterviewDto | null>();
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    applicationsApi.recruiterInterview(applicationId).then(
      (data) => { if (active) setResult(data ?? null); },
      (e) => { if (active) setError(e instanceof Error ? e.message : "Không tải được kết quả phỏng vấn."); },
    );
    return () => { active = false; };
  }, [applicationId]);

  if (error) return <p role="alert">{error}</p>;
  if (result === undefined) return <Loading label="Đang tải kết quả phỏng vấn…" />;
  if (!result) return <EmptyNote>Chưa có phiên phỏng vấn hoàn thành theo lời mời của đơn này.</EmptyNote>;

  const topics = Object.entries(result.topicScores ?? {});
  return (
    <div className="stack" style={{ gap: 16, whiteSpace: "normal" }}>
      <div className="row" style={{ gap: 20, flexWrap: "wrap" }}>
        <strong className="disp" style={{ fontSize: 32, color: "var(--brand)" }}>
          {interviewScore(result.averageScore)}/10
        </strong>
        <div>
          <strong>Phiên theo lời mời #{result.sessionId} · {result.questionCount} câu</strong>
          <p className="small muted">Hoàn thành lúc {new Date(result.completedAt).toLocaleString("vi-VN")}</p>
        </div>
      </div>
      {topics.length > 0 && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 180px), 1fr))", gap: 12 }}>
          {topics.map(([name, score]) => (
            <div key={name}>
              <div className="between small" style={{ marginBottom: 4 }}>
                <span>{name}</span><strong>{interviewScore(score)}/10</strong>
              </div>
              <div className="meter"><span style={{ width: `${score * 10}%` }} /></div>
            </div>
          ))}
        </div>
      )}
      {result.questions?.map((q, i) => (
        <details key={q.questionId} style={{ borderTop: "1px solid var(--line)", paddingTop: 12 }}>
          <summary style={{ cursor: "pointer" }}>
            <strong>Câu {i + 1} · {interviewScore(q.score)}/10</strong> {q.questionText}
          </summary>
          <div className="stack small" style={{ gap: 6, marginTop: 10 }}>
            <p><strong>Ý đã đạt</strong> · {q.coveredPoints.join("; ") || "Chưa ghi nhận"}</p>
            <p><strong>Cần bổ sung</strong> · {q.missingPoints.join("; ") || "Không ghi nhận ý thiếu"}</p>
            {q.comment && <p className="muted">{q.comment}</p>}
          </div>
        </details>
      ))}
    </div>
  );
}
