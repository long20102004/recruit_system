import { useEffect, useState, type ReactNode } from "react";
import {
  matchingApi,
  type CriterionState,
  type ExplainCriterion,
  type ExplainEvidence,
  type ExplanationDto,
  type MatchBand,
} from "../../api/client";
import { BAND_LABEL, blockedNote } from "../../utils/match";
import { Button } from "./Button";
import { Chip } from "./Chip";

const BAND_TONE: Record<MatchBand, "ok" | "near" | "warn"> = {
  high: "ok",
  mid: "near",
  low: "warn",
};

/** Nhãn mức khớp của cvmatch (high / mid / low). */
export function BandBadge({ band }: { band: MatchBand }) {
  return <Chip tone={BAND_TONE[band]}>{BAND_LABEL[band]}</Chip>;
}

interface MatchExplainProps {
  matchId?: number;
  /** false: kết quả của engine cũ, không có giải thích chi tiết. */
  available?: boolean;
  load?: (matchId: number) => Promise<ExplanationDto>;
}

/** Nút "Vì sao?" mở popup giải thích (lấy lười một lần, server lưu lại). */
export function MatchExplain({ matchId, available = true, load }: MatchExplainProps) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<ExplanationDto | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!matchId || !available) return null;

  async function show() {
    setOpen(true);
    if (data || loading) return;
    setLoading(true);
    setError(null);
    try {
      setData(await (load ?? matchingApi.explanation)(matchId as number));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không tải được giải thích");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="match-explain">
      <Button variant="ghost" size="sm" onClick={show}>Vì sao?</Button>
      {open ? (
        <ExplainModal onClose={() => setOpen(false)}>
          {loading ? (
            <p className="muted">Đang tải giải thích…</p>
          ) : error ? (
            <p className="mx-error">{error}</p>
          ) : data ? (
            <ExplainBody data={data} />
          ) : null}
        </ExplainModal>
      ) : null}
    </div>
  );
}

function ExplainModal({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="mx-overlay">
      <div className="scrim" style={{ position: "fixed" }} onClick={onClose} />
      <div className="modal mx-modal" role="dialog" aria-modal="true" aria-labelledby="mx-title">
        <div className="between mx-head">
          <div>
            <p className="kicker">Giải thích kết quả ghép</p>
            <h2 id="mx-title" className="mx-title">Vì sao có kết quả này?</h2>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose}>Đóng</Button>
        </div>
        {children}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------ nội dung

const KIND: Record<string, string> = {
  responsibility: "Công việc",
  skill_group: "Kỹ năng",
  experience_total: "Kinh nghiệm",
  experience_relevant: "Kinh nghiệm đúng nghề",
  skill_duration: "Thời gian dùng kỹ năng",
  context_duration: "Môi trường làm việc",
  title_level: "Chức danh, cấp bậc",
  education: "Học vấn",
  certification: "Chứng chỉ",
  language: "Ngoại ngữ",
  domain: "Lĩnh vực",
  project: "Dự án",
};

/** Tên yếu tố của mô hình xếp hạng, viết lại cho người tuyển dụng đọc. */
const FACTOR: Record<string, string> = {
  core_tech_evidence: "Kinh nghiệm với công nghệ chính của vị trí",
  required_skill_coverage: "Mức đáp ứng các kỹ năng bắt buộc",
  preferred_skill_coverage: "Mức đáp ứng các kỹ năng ưu tiên",
  required_skill_depth: "Thời gian dùng các kỹ năng bắt buộc, nhất là gần đây",
  responsibility_coverage: "CV đã làm những việc mà JD mô tả",
  responsibility_in_role: "Những việc đó được làm ở đúng vị trí nghề",
  criteria_coverage: "Nội dung CV khớp với các yêu cầu của JD",
  domain_match: "Kinh nghiệm trong cùng lĩnh vực",
  relevant_experience: "Thời gian làm đúng nghề",
  months_since_relevant: "Thời gian từ lần cuối làm đúng nghề",
  relevant_experience_kb: "Thời gian làm trong nhóm nghề liên quan",
  months_since_relevant_kb: "Thời gian từ lần cuối làm nhóm nghề liên quan",
  title_match: "Chức danh gần đây so với vị trí tuyển",
  level_fit: "Cấp bậc so với yêu cầu",
  document_similarity: "Độ giống tổng thể giữa CV và JD",
};

const isTask = (c: ExplainCriterion) => c.type === "responsibility";
const CLOSENESS: Record<CriterionState, number> = { met: 0, partial: 1, unknown: 2, not_met: 3 };

// Yêu cầu kiểm được trên hồ sơ (kỹ năng, học vấn, số năm, dự án...) thì kết luận đạt hay chưa.
// Phần việc của tin (trách nhiệm) thì không: hệ thống chỉ đo độ gần nghĩa, nên đưa câu gần nhất để người đọc đối chiếu.
const GROUPS: { key: string; title: string; note?: string; tone: string; has: (c: ExplainCriterion) => boolean }[] = [
  { key: "met", title: "Đã đáp ứng", tone: "ok", has: (c) => !isTask(c) && c.status === "met" },
  { key: "partial", title: "Đáp ứng một phần", tone: "near", has: (c) => !isTask(c) && c.status === "partial" },
  { key: "missing", title: "Chưa thấy trong CV hoặc chưa đạt", tone: "warn",
    has: (c) => !isTask(c) && (c.status === "not_met" || c.status === "unknown") },
  { key: "task-near", title: "Phần việc của tin và câu gần nhất trong CV", tone: "near",
    note: "Hệ thống chỉ tìm câu có nghĩa gần nhất, không kết luận đã làm được hay chưa. Hãy tự đối chiếu.",
    has: (c) => isTask(c) && c.evidence.length > 0 },
  { key: "task-none", title: "Phần việc chưa tìm thấy câu gần trong CV", tone: "warn",
    has: (c) => isTask(c) && !c.evidence.length },
];

const CEFR = ["", "A1", "A2", "B1", "B2", "C1", "C2"];

function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function months(m: number): string {
  const total = Math.round(m);
  if (total <= 0) return "chưa có";
  const y = Math.floor(total / 12);
  const r = total % 12;
  return [y ? `${y} năm` : "", r ? `${r} tháng` : ""].filter(Boolean).join(" ");
}

function ExplainBody({ data }: { data: ExplanationDto }) {
  const criteria = data.criteria ?? [];
  // Kết quả cũ chưa có dữ liệu theo tiêu chí: hiện văn bản gốc.
  if (!criteria.length) {
    return <p className="mx-plain">{data.text}</p>;
  }
  const hr = data.audience === "hr";
  const required = criteria.filter((c) => c.required && !isTask(c));
  const metRequired = required.filter((c) => c.status === "met").length;
  const sections = (data.sections ?? {}) as Record<string, unknown>;
  const otherRole = new Set(
    ((sections.other_role as { criterion_id: string }[] | undefined) ?? []).map((e) => e.criterion_id)
  );
  // HR nhận sẵn danh sách câu, ứng viên nhận cả dòng tiêu chí
  const blockedBy = (sections.blocked_by as string[] | undefined)
    ?? (sections.blocked as { text: string }[] | undefined)?.map((c) => c.text) ?? [];
  const offTopic = (sections.off_topic as { span_id: string; quote: string }[] | undefined) ?? [];

  return (
    <div className="mx-body">
      <div className="mx-summary">
        {data.band ? <BandBadge band={data.band} /> : null}
        {hr && data.score != null ? <strong className="mx-score">{data.score}/100 điểm</strong> : null}
        {required.length ? (
          <span className="muted">
            Đáp ứng {metRequired}/{required.length} yêu cầu bắt buộc
          </span>
        ) : null}
      </div>
      {data.capApplied ? (
        <p className="mx-alert">{blockedNote({ capApplied: true, blockedBy })}</p>
      ) : null}

      {hr && data.contributions ? <Factors pos={data.contributions.pos} neg={data.contributions.neg} /> : null}

      {GROUPS.map((g) => {
        const rows = criteria.filter(g.has)
          .sort((a, b) => (isTask(a) && isTask(b) ? CLOSENESS[a.status] - CLOSENESS[b.status] : 0));
        if (!rows.length) return null;
        return (
          <section key={g.key} className={`mx-group mx-${g.tone}`}>
            <h3 className="mx-group-title">
              {g.title} <span className="muted">({rows.length})</span>
            </h3>
            {g.note ? <p className="mx-note">{g.note}</p> : null}
            <ul className="mx-list">
              {rows.map((c) => (
                <CriterionItem key={c.criterion_id} c={c} hr={hr} otherRole={otherRole.has(c.criterion_id)} />
              ))}
            </ul>
          </section>
        );
      })}

      {offTopic.length ? (
        <details className="mx-group">
          <summary className="mx-group-title">Những dòng trong CV ít liên quan tới vị trí này ({offTopic.length})</summary>
          <ul className="mx-list">
            {offTopic.map((e) => (
              <li key={e.span_id} className="mx-quote">“{e.quote}”</li>
            ))}
          </ul>
        </details>
      ) : null}

      <p className="help">
        Kết quả do hệ thống tự đánh giá dựa trên nội dung CV và JD. “Chưa thấy trong CV” nghĩa là CV chưa nêu rõ,
        không có nghĩa ứng viên không có kỹ năng đó.
      </p>
    </div>
  );
}

function Factors({ pos, neg }: { pos: { feature: string }[]; neg: { feature: string }[] }) {
  const up = pos.map((f) => FACTOR[f.feature]).filter(Boolean);
  const down = neg.map((f) => FACTOR[f.feature]).filter(Boolean);
  if (!up.length && !down.length) return null;
  return (
    <div className="mx-factors">
      {up.length ? (
        <div>
          <p className="mx-factor-head mx-up">Giúp điểm cao hơn</p>
          <ul>{up.map((t) => <li key={t}>{t}</li>)}</ul>
        </div>
      ) : null}
      {down.length ? (
        <div>
          <p className="mx-factor-head mx-down">Kéo điểm xuống</p>
          <ul>{down.map((t) => <li key={t}>{t}</li>)}</ul>
        </div>
      ) : null}
    </div>
  );
}

function CriterionItem({ c, hr, otherRole }: { c: ExplainCriterion; hr: boolean; otherRole: boolean }) {
  const notes = details(c);
  const missingWords = !isTask(c) && c.status === "partial" ? (c.uncovered_jd_terms ?? []) : [];
  const evidence = c.evidence.slice(0, 2);
  return (
    <li className="mx-item">
      <p className="mx-req">{sentence(c.text)}</p>
      <div className="mx-tags">
        <span className="tag">{KIND[c.type] ?? "Yêu cầu"}</span>
        <span className="tag">{c.required ? "Bắt buộc" : "Ưu tiên"}</span>
        {c.critical ? <span className="badge b-hot">Điều kiện quyết định</span> : null}
      </div>
      {notes.map((n) => <p key={n} className="mx-note">{n}</p>)}
      {missingWords.length ? (
        <p className="mx-note">Chưa thấy trong CV phần: {missingWords.map((w) => `“${w}”`).join(", ")}</p>
      ) : null}
      {evidence.length ? (
        <div className="mx-evidence">
          <p className="mx-ev-label">{isTask(c) ? "Câu gần nhất trong CV:" : "Trong CV:"}</p>
          {evidence.map((e) => (
            <Quote key={e.span_id} e={e} weakRole={hr ? (e.job?.relevance ?? 1) < 0.5 : otherRole} />
          ))}
          {c.evidence.length > evidence.length ? (
            <p className="tiny muted">và {c.evidence.length - evidence.length} dòng khác</p>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

/** Viết hoa chữ đầu: vế tách ra từ một câu JD ("… và xử lý lỗi") vẫn đọc như một câu. */
function sentence(text: string): string {
  return text ? text.charAt(0).toLocaleUpperCase("vi") + text.slice(1) : text;
}

const ROLE_KIND: Record<string, string> = {
  job: "Công việc",
  intern: "Thực tập",
  project_personal: "Dự án",
  project: "Dự án",
};

/** Thông tin thêm theo loại yêu cầu (thời gian, trình độ ngoại ngữ...), viết bằng lời. */
function details(c: ExplainCriterion): string[] {
  const v = c.value ?? {};
  const out: string[] = [];
  const m = num(v.months);
  const need = num(v.threshold);
  if (c.type === "education" && v.studying && !v.equivalent) {
    const end = typeof v.expected_end_ym === "string" ? v.expected_end_ym.split("-").reverse().join("/") : "";
    out.push(`CV cho thấy bạn đang học đúng bậc và ngành${end ? `, dự kiến tốt nghiệp ${end}` : ""}; JD yêu cầu đã tốt nghiệp.`);
  }
  if (c.type === "title_level" && typeof v.role_group === "string" && c.status !== "unknown") {
    const kind = ROLE_KIND[String(v.kind)] ?? "Kinh nghiệm";
    const title = typeof v.title === "string" && v.title ? ` “${v.title}”` : "";
    out.push(`${kind}${title} thuộc nhóm nghề ${v.role_group}${c.status === "partial" ? ", gần với vị trí tuyển" : ""}.`);
  }
  if (c.type === "project") {
    const names = Array.isArray(v.projects) ? v.projects.map(String) : [];
    const list = names.length ? `: ${names.map((n) => `“${n}”`).join(", ")}` : "";
    out.push(c.status === "unknown" ? "Chưa thấy mục dự án trong CV."
      : `CV có dự án${list}${c.status === "partial" ? ", nhưng chưa rõ đúng nghề hoặc kỹ năng tin nêu" : ""}.`);
  }
  if ((isTask(c) || c.type === "title_level") && typeof v.missing_skill === "string") out.push(`CV chưa nhắc tới “${v.missing_skill}”.`);
  if (m != null && c.type !== "language" && !(c.type === "education" && !v.equivalent)) {
    out.push(`CV thể hiện ${months(m)}${need != null ? `, yêu cầu ${months(need)}` : ""}.`);
    if (v.has_undated) out.push("Có công việc không ghi thời gian nên chưa tính được đầy đủ.");
  }
  if (c.type === "language") {
    const got = num(v.cefr);
    const want = num(v.threshold);
    if (got != null) {
      out.push(`Trình độ trong CV khoảng ${CEFR[Math.round(got)] ?? ""}${want != null ? `, yêu cầu ${CEFR[want] ?? ""}` : ""}.`);
    }
  }
  if (c.type === "skill_group" && c.status === "unknown" && v.reason === "sparse") {
    out.push("CV có ít mô tả kinh nghiệm nên chưa đủ thông tin để đánh giá.");
  }
  if (c.type === "education" && v.equivalent) {
    out.push("Được tính tương đương nhờ đủ thời gian kinh nghiệm đúng nghề.");
  }
  return out;
}

function Quote({ e, weakRole }: { e: ExplainEvidence; weakRole: boolean }) {
  return (
    <div className="mx-quote">
      <span>“{marked(e.quote, e.highlight ?? [])}”</span>
      {e.job?.title ? (
        <span className="tiny muted">
          {" "}— {e.job.kind?.startsWith("project") ? "dự án" : "công việc"} “{e.job.title}”{weakRole ? " (khác nghề với vị trí tuyển)" : ""}
        </span>
      ) : weakRole ? (
        <span className="tiny muted"> — ở công việc khác nghề với vị trí tuyển</span>
      ) : null}
    </div>
  );
}

/** Tô đậm phần câu trong CV khớp với yêu cầu. */
function marked(text: string, ranges: [number, number][]): ReactNode {
  const spans = [...ranges].filter(([a, b]) => b > a).sort((x, y) => x[0] - y[0]);
  if (!spans.length) return text;
  const parts: ReactNode[] = [];
  let pos = 0;
  spans.forEach(([a, b], i) => {
    if (a < pos) return;
    if (a > pos) parts.push(text.slice(pos, a));
    parts.push(<mark key={i}>{text.slice(a, b)}</mark>);
    pos = b;
  });
  if (pos < text.length) parts.push(text.slice(pos));
  return parts;
}
