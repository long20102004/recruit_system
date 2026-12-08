import { useEffect, useState } from "react";
import { cvsApi, type CvDocumentDto } from "../api/client";

type Props = {
  cv: CvDocumentDto;
  onClose: () => void;
  onDownload: () => void;
};

export function CvViewerModal({ cv, onClose, onDownload }: Props) {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    cvsApi.fileLink(cv.id, true).then(
      (link) => { if (active) setUrl(link.url); },
      () => { if (active) setError(true); },
    );
    return () => { active = false; };
  }, [cv.id]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="cv-viewer-title" className="cvt-dialog">
      <div className="scrim" onClick={onClose} />
      <div className="modal cv-viewer-modal">
        <div className="cv-viewer-header">
          <h2 id="cv-viewer-title">{cv.title}</h2>
          <div className="row">
            <button type="button" className="btn btn-g btn-sm" onClick={onDownload}>Tải file</button>
            {url && <a className="btn btn-g btn-sm" href={url} target="_blank" rel="noopener noreferrer">Mở trong tab mới</a>}
            <button type="button" className="btn btn-g btn-sm" onClick={onClose}>Đóng</button>
          </div>
        </div>
        {url ? <iframe className="cv-viewer-frame" src={url} title={`CV ${cv.title}`} /> :
          <p className="muted">{error ? "Không tải được file CV" : "Đang tải CV…"}</p>}
      </div>
    </div>
  );
}
