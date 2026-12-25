import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { Job, MatchResult } from "../../types";
import { pct } from "../../utils/format";
import { blockedNote } from "../../utils/match";
import { Button } from "./Button";
import { BandBadge, MatchExplain } from "./MatchExplain";

interface MatchItemProps {
  job: Job;
  match: MatchResult;
  actionHref?: string;
  actionLabel?: string;
  /** Có thì nút chính là "Ứng tuyển" (mở modal C05) thay cho actionHref. */
  onApply?: () => void;
}

function gapLine(match: MatchResult): string | null {
  const gaps: string[] = [];
  if (match.partialSkills && match.partialSkills.length > 0) {
    gaps.push("mới chỉ nhắc tới " + match.partialSkills.join(", ") + ", chưa thấy dùng trong công việc");
  }
  // engine cũ: lý do dạng câu; cvmatch: chi tiết nằm trong "Vì sao?"
  const lowExperience = match.band
    ? undefined
    : match.reasons.find((reason) => /thấp hơn/i.test(reason));
  if (lowExperience) {
    gaps.push(lowExperience.charAt(0).toLowerCase() + lowExperience.slice(1));
  }
  if (gaps.length === 0) {
    // hồ sơ bị xếp sau, còn thiếu kỹ năng (đã nêu ở dòng trên), hoặc chưa so được kỹ năng nào: không khẳng định là đã phù hợp
    if (match.capApplied || match.missingSkills.length || !match.matchedSkills.length) return null;
    return "CV đã thể hiện đủ các kỹ năng tin yêu cầu.";
  }
  return "Cần bổ sung: " + gaps.join("; ") + ".";
}

export function MatchItem({
  job,
  match,
  actionHref = "/candidate/matching",
  actionLabel = "Xem chi tiết",
  onApply,
}: MatchItemProps) {
  const parts: [string, number][] = match.band
    ? []
    : [
        ["Kỹ năng", match.skillOverlap],
        ["Ngữ nghĩa", match.semanticSimilarity],
        ["Từ khoá", match.tfidfSimilarity],
      ];
  const gap = gapLine(match);
  const blocked = blockedNote(match);
  return (
    <article className="card" style={{ display: "flex", gap: 24, flexWrap: "wrap", alignItems: "flex-start" }}>
      <div style={{ flex: "0 0 96px", textAlign: "center", paddingTop: 4 }}>
        {match.band ? (
          // cvmatch: ứng viên thấy mức khớp, không thấy điểm (plan Q-B)
          <BandBadge band={match.band} />
        ) : (
          <>
            <p className="disp" style={{ fontSize: 36, color: "var(--brand)" }}>{pct(match.score)}%</p>
            <p className="tiny muted">phù hợp</p>
          </>
        )}
        {match.rank ? <p className="tiny muted" style={{ marginTop: 6 }}>Hạng #{match.rank}</p> : null}
      </div>
      <div style={{ flex: "1 1 380px", minWidth: 0, display: "flex", flexDirection: "column", gap: 8 }}>
        <Link to={actionHref} className="disp" style={{ fontSize: 20 }}>{job.title}</Link>
        <p className="small muted">{job.company} · {job.location} · {job.salary}</p>
        {parts.length ? (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 12, marginTop: 4 }}>
            {parts.map(([n, v]) => (
              <div key={n}>
                <div className="between tiny" style={{ marginBottom: 4 }}>
                  <span className="muted">{n}</span>
                  <strong>{pct(v)}%</strong>
                </div>
                <div className="meter"><span style={{ width: `${pct(v)}%` }} /></div>
              </div>
            ))}
          </div>
        ) : null}
        <p className="small">
          {match.matchedSkills.length ? (
            <span style={{ color: "var(--ok)", fontWeight: 600 }}>Có: {match.matchedSkills.join(", ")}</span>
          ) : null}
          {match.matchedSkills.length && match.missingSkills.length ? " · " : null}
          {match.missingSkills.length ? (
            <span style={{ color: "var(--warn)", fontWeight: 600 }}>Thiếu: {match.missingSkills.join(", ")}</span>
          ) : null}
        </p>
        {gap ? <p className="help">{gap}</p> : null}
        {blocked ? <p className="help" style={{ color: "var(--warn)" }}>{blocked}</p> : null}
        <MatchExplain matchId={match.id} available={Boolean(match.band)} />
      </div>
      <div style={{ flex: "0 0 auto", display: "flex", flexDirection: "column", gap: 8 }}>
        {onApply ? (
          <Button variant="primary" size="sm" onClick={onApply}>Ứng tuyển</Button>
        ) : (
          <Button variant="primary" size="sm" to={actionHref}>{actionLabel}</Button>
        )}
        <Button variant="ghost" size="sm" to={`/candidate/interview?jobId=${job.id}`}>Luyện phỏng vấn</Button>
      </div>
    </article>
  );
}

interface MatchBadgeProps {
  children: ReactNode;
}

export function MatchBadge({ children }: MatchBadgeProps) {
  return <div className="match-badge">{children}</div>;
}
