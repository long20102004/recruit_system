import { useEffect, useState } from "react";
import { cvsApi, type CvDocumentDto, type CvPreviewDto } from "../api/client";

type Props = {
  cv: CvDocumentDto;
  busy: boolean;
  onOpen: () => void;
  onGenerate: () => void;
};

export function CvPreviewThumb({ cv, busy, onOpen, onGenerate }: Props) {
  const hasPdf = cv.fileName ? /\.pdf$/i.test(cv.fileName) : !!cv.hasGeneratedPdf;
  const [preview, setPreview] = useState<CvPreviewDto | null>(null);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (!hasPdf) return;
    let active = true;
    cvsApi.preview(cv.id).then(
      (result) => { if (active) setPreview(result); },
      () => { if (active) setError(true); },
    );
    return () => { active = false; };
  }, [cv.id, hasPdf, retry]);

  if (!hasPdf) {
    return (
      <div className="cv-preview-empty">
        <svg aria-hidden="true" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <path d="M6 2h8l4 4v16H6z" /><path d="M14 2v5h4M9 12h6M9 16h6" />
        </svg>
        <span>{cv.fileName ? (/\.docx$/i.test(cv.fileName) ? "Word (.docx) · chưa hỗ trợ xem trước" : "Không hỗ trợ xem trước") : "Chưa có bản xem trước"}</span>
        {!cv.fileName && (
          <button type="button" className="btn btn-g btn-sm" disabled={busy} onClick={onGenerate}>
            {busy ? "Đang tạo PDF…" : "Tạo PDF từ mẫu"}
          </button>
        )}
      </div>
    );
  }

  if (error) return <div className="cv-preview-empty">Không tải được bản xem trước</div>;
  if (!preview) return <div className="cv-preview-skeleton" role="status" aria-label="Đang tải bản xem trước" />;

  return (
    <button type="button" className="cv-preview" aria-label={`Xem toàn bộ CV ${cv.title}`} onClick={onOpen}>
      <span className="cv-preview-paper">
        <img
          src={preview.url}
          alt=""
          onError={() => {
            if (retry === 0) {
              setPreview(null);
              setRetry(1);
            } else {
              setError(true);
            }
          }}
        />
      </span>
      <span className="cv-preview-overlay">Xem toàn bộ CV</span>
      <span className="cv-preview-label">PDF · {preview.pageCount} trang</span>
    </button>
  );
}
