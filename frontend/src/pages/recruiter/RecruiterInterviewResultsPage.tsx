import { Fragment, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { applicationsApi, type ApplicationDto, type PageDto } from "../../api/client";
import { EmptyNote, Pager, RecruiterLayout, Table, Loading } from "../../components/common";
import { useAuth } from "../../context/AuthContext";
import { interviewScore } from "../../utils/format";
import { InvitedInterviewResult } from "./InvitedInterviewResult";

export function RecruiterInterviewResultsPage() {
  const { can } = useAuth();
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [page, setPage] = useState(0);
  const [results, setResults] = useState<PageDto<ApplicationDto> | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    applicationsApi.recruiter({ page, resultsOnly: true }).then(
      (data) => {
        if (active) { setResults(data); setError(""); }
      },
      (failure) => {
        if (active) { setResults(null); setError(failure instanceof Error ? failure.message : "Không tải được kết quả"); }
      },
    );
    return () => { active = false; };
  }, [page]);

  return (
    <RecruiterLayout active="interviewResults">
      <h1>Kết quả phỏng vấn</h1>
      <p className="muted">Mỗi đơn hiển thị phiên theo lời mời hoàn thành gần nhất. Các phiên tự luyện được giữ riêng tư.</p>
      {error ? <p role="alert">{error}</p> : results == null ? (
        <Loading label="Đang tải kết quả…" />
      ) : results.totalElements === 0 ? (
        <EmptyNote>Chưa có đơn ứng tuyển nào có kết quả phỏng vấn.</EmptyNote>
      ) : (
        <>
          <Table>
            <thead><tr><th>Ứng viên</th><th>Vị trí</th><th>Điểm phỏng vấn</th><th /></tr></thead>
            <tbody>
              {results.content.map((item) => (
                <Fragment key={item.id}>
                  <tr>
                    <td>{can("COM_APPLICATIONS:VIEW")
                      ? <Link to={`/recruiter/candidates/${item.id}?tab=interview`}>{item.candidateName}</Link>
                      : item.candidateName}</td>
                    <td>{item.jobTitle}</td>
                    <td>{interviewScore(item.interviewScore)}/10</td>
                    <td>
                      <button type="button" className="btn btn-link" aria-expanded={expandedId === item.id}
                        onClick={() => setExpandedId(expandedId === item.id ? null : item.id)}>
                        {expandedId === item.id ? "Thu gọn" : "Xem phiên"}
                      </button>
                    </td>
                  </tr>
                  {expandedId === item.id && (
                    <tr><td colSpan={4}><InvitedInterviewResult applicationId={item.id} /></td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </Table>
          <Pager data={results} onPage={(next) => { setResults(null); setPage(next); }} />
        </>
      )}
    </RecruiterLayout>
  );
}
