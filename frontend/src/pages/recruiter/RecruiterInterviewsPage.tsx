import { useEffect, useMemo, useRef, useState } from "react";
import { EmptyNote, Pager, RecruiterLayout, Loading } from "../../components/common";
import { interviewsApi } from "../../api/client";
import { usePagedQuery } from "../../hooks/usePagedQuery";

/** Màn AD05 · Ngân hàng câu hỏi (design canvas QuestionBank.dc.html), chế độ chỉ xem. */

const DIFF_CLS: Record<string, string> = { Hard: "badge b-danger", Medium: "badge b-gold", Easy: "badge b-ok" };

export function RecruiterInterviewsPage() {
  const [q, setQ] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [topic, setTopic] = useState("");
  const [level, setLevel] = useState("");
  const [topics, setTopics] = useState<string[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQ(q.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [q]);

  const { data, loading, setPage } = usePagedQuery(
    (currentPage) => interviewsApi.questions({ q: debouncedQ, topic, level, page: currentPage, size: 10 }),
    [debouncedQ, topic, level],
  );

  useEffect(() => {
    let active = true;
    interviewsApi.questionTopics()
      .then((list) => { if (active) setTopics(list); })
      .catch(() => {});
    return () => { active = false; };
  }, []);

  const shown = useMemo(() => data?.content ?? [], [data]);
  const total = data?.totalElements ?? 0;
  const levels = useMemo(
    () => Array.from(new Set(["Easy", "Medium", "Hard", ...shown.map((x) => x.difficulty).filter((x): x is string => !!x)])),
    [shown],
  );

  const selected = shown.find((x) => x.id === selectedId) ?? shown[0] ?? null;

  return (
    <RecruiterLayout active="interviews">
      <div className="page-head" style={{ marginBottom: 0 }}>
        <div>
          <h1 style={{ fontSize: 32 }}>Ngân hàng câu hỏi</h1>
          <p className="muted">
            {data ? `${total} câu · ${topics.length} chủ đề. Dùng cho phiên luyện và đánh giá phỏng vấn. Nhà tuyển dụng chỉ xem.` : "Đang tải…"}
          </p>
        </div>
      </div>

      <div className="row">
        <input className="input" type="search" placeholder="Tìm nội dung câu hỏi" aria-label="Tìm câu hỏi"
          value={q} onChange={(e) => setQ(e.target.value)} style={{ flex: "1 1 240px", maxWidth: 320 }} />
        <select className="input" aria-label="Chủ đề" style={{ width: "auto" }} value={topic} onChange={(e) => setTopic(e.target.value)}>
          <option value="">Mọi chủ đề</option>
          {topics.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <select className="input" aria-label="Cấp độ" style={{ width: "auto" }} value={level} onChange={(e) => setLevel(e.target.value)}>
          <option value="">Mọi cấp độ</option>
          {levels.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
      </div>

      {data === null ? (
        <Loading label="Đang tải…" />
      ) : shown.length === 0 ? (
        <EmptyNote>{debouncedQ || topic || level ? "Không có câu hỏi khớp bộ lọc." : "Chưa có câu hỏi trong hệ thống."}</EmptyNote>
      ) : (
        <div style={{ display: "flex", gap: 20, flexWrap: "wrap", alignItems: "flex-start" }}>
          <div ref={listRef} style={{ flex: "1 1 480px", minWidth: 0, display: "flex", flexDirection: "column", gap: 12 }}>
            <div className={`tbl-box${loading ? " list-loading" : ""}`}>
              <table className="tbl" style={{ minWidth: 520 }}>
                <thead><tr><th>Câu hỏi</th><th>Chủ đề</th><th>Cấp</th></tr></thead>
                <tbody>
                  {shown.map((x) => (
                    <tr key={x.id} onClick={() => setSelectedId(x.id)} aria-selected={selected?.id === x.id}
                      style={{ cursor: "pointer", background: selected?.id === x.id ? "var(--brand-soft)" : undefined }}>
                      <td style={{ maxWidth: 320 }}>
                        <button type="button" onClick={() => setSelectedId(x.id)}
                          style={{ all: "unset", cursor: "pointer", fontWeight: 600, fontSize: 13.5 }}>
                          {x.questionText}
                        </button>
                        {x.skill ? <p className="tiny muted">{x.skill}</p> : null}
                      </td>
                      <td className="small">{x.topic ?? "—"}</td>
                      <td>{x.difficulty ? <span className={DIFF_CLS[x.difficulty] ?? "badge"}>{x.difficulty}</span> : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager data={data} onPage={setPage} loading={loading} scrollTo={listRef} />
          </div>

          {selected ? (
            <section className="card" style={{ flex: "1 1 420px", minWidth: 0, display: "flex", flexDirection: "column", gap: 14, padding: 24 }}>
              <div className="between">
                <h3 style={{ fontSize: 18 }}>Chi tiết câu hỏi</h3>
                {selected.difficulty ? <span className={DIFF_CLS[selected.difficulty] ?? "badge"}>{selected.difficulty}</span> : null}
              </div>
              <div>
                <p className="lbl">Nội dung câu hỏi</p>
                <p style={{ marginTop: 6 }}>{selected.questionText}</p>
              </div>
              <div className="row" style={{ gap: "6px 20px", fontSize: 14 }}>
                <span><span className="muted">Chủ đề:</span> {selected.topic ?? "—"}</span>
                {selected.skill ? <span><span className="muted">Kỹ năng:</span> {selected.skill}</span> : null}
              </div>
              {selected.referenceAnswer ? (
                <div>
                  <p className="lbl">Đáp án tham khảo</p>
                  <p className="small" style={{ marginTop: 6, color: "var(--ink-soft)", whiteSpace: "pre-line" }}>{selected.referenceAnswer}</p>
                </div>
              ) : null}
              {selected.rubricLabels.length ? (
                <div>
                  <p className="lbl">Rubric ({selected.rubricLabels.length} tiêu chí)</p>
                  <div style={{ display: "grid", gap: 8, marginTop: 8 }}>
                    {selected.rubricLabels.map((r) => (
                      <div key={r} style={{ border: "1px solid var(--line)", padding: "10px 14px", background: "var(--surface)", fontSize: 14 }}>{r}</div>
                    ))}
                  </div>
                </div>
              ) : null}
            </section>
          ) : null}
        </div>
      )}
    </RecruiterLayout>
  );
}
