import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { CvTemplateThumb } from "../../components/CvTemplateThumb";
import { CvPreviewThumb } from "../../components/CvPreviewThumb";
import { CvViewerModal } from "../../components/CvViewerModal";
import { SiteHeader } from "../../components/common";
import {
  MAX_CANDIDATE_CVS,
  cvTemplatesApi,
  cvsApi,
  type CandidateCvTemplateDto,
  type CvDocumentDto,
} from "../../api/client";
import { useToast } from "../../context/ToastContext";
import { shortDate } from "../../utils/format";

type CandidateCvItem = CvDocumentDto;

/** Màn C02 · Danh sách CV của tôi (design canvas CvList.dc.html). */

/** Cột title (cv_documents) dài 255; giới hạn ngắn hơn cho dễ đọc trên thẻ CV. */
const CV_TITLE_MAX = 120;

export function CandidateCvListPage() {
  const { toast } = useToast();
  const navigate = useNavigate();
  const [cvs, setCvs] = useState<CandidateCvItem[] | null>(null);
  const [renaming, setRenaming] = useState<{ cv: CandidateCvItem; title: string } | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<CandidateCvItem | null>(null);
  const [viewingCv, setViewingCv] = useState<CandidateCvItem | null>(null);
  const [previewVersions, setPreviewVersions] = useState<Record<number, number>>({});

  const [pickOpen, setPickOpen] = useState(false);
  const [templates, setTemplates] = useState<CandidateCvTemplateDto[] | null>(null);
  const [loadingTemplates, setLoadingTemplates] = useState(false);
  const [selectedTemplateId, setSelectedTemplateId] = useState<number | null>(null);

  useEffect(() => {
    cvsApi
      .documents()
      .then(setCvs)
      .catch((e) => {
        setCvs([]);
        toast(e instanceof Error ? e.message : "Không tải được danh sách CV");
      });
  }, [toast]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (confirmDelete) setConfirmDelete(null);
      else if (pickOpen) setPickOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [confirmDelete, pickOpen]);

  async function openTemplatePicker() {
    setPickOpen(true);
    if (templates !== null) {
      if (selectedTemplateId == null && templates.length > 0) {
        const def = templates.find((t) => t.isDefault) ?? templates[0];
        setSelectedTemplateId(def.id);
      }
      return;
    }
    setLoadingTemplates(true);
    try {
      const list = await cvTemplatesApi.listActive();
      setTemplates(list);
      const def = list.find((t) => t.isDefault) ?? list[0] ?? null;
      setSelectedTemplateId(def ? def.id : null);
    } catch (e) {
      setTemplates([]);
      toast(e instanceof Error ? e.message : "Không tải được danh sách mẫu CV");
    } finally {
      setLoadingTemplates(false);
    }
  }

  function onContinueWithTemplate() {
    setPickOpen(false);
    if (selectedTemplateId != null) {
      navigate(`/candidate/cv/edit?new=1&templateId=${selectedTemplateId}`);
    } else {
      navigate("/candidate/cv/edit?new=1");
    }
  }

  async function onSetMain(cv: CandidateCvItem) {
    setBusyId(cv.id);
    try {
      const updated = await cvsApi.setMain(cv.id);
      setCvs(updated);
      toast(`Đã đặt “${cv.title}” làm CV chính.`);
    } catch (e) {
      toast(e instanceof Error ? e.message : "Không thể cập nhật CV chính");
    } finally {
      setBusyId(null);
    }
  }

  async function onConfirmRemove() {
    if (!confirmDelete) return;
    const target = confirmDelete;
    setBusyId(target.id);
    try {
      await cvsApi.remove(target.id);
      const updated = await cvsApi.documents();
      setCvs(updated);
      setConfirmDelete(null);
      toast(`Đã xóa CV “${target.title}”.`);
    } catch (e) {
      setConfirmDelete(null);
      toast(e instanceof Error ? e.message : "Không thể xóa CV");
    } finally {
      setBusyId(null);
    }
  }

  async function onDownload(cv: CandidateCvItem) {
    try {
      await cvsApi.download(cv.id);
    } catch (e) {
      toast(e instanceof Error ? e.message : "Không tải được tệp CV");
    }
  }

  async function onGeneratePdf(cv: CandidateCvItem) {
    setBusyId(cv.id);
    try {
      await cvsApi.generatePdf(cv.id);
      const updated = await cvsApi.documents();
      setCvs(updated);
      setPreviewVersions((versions) => ({ ...versions, [cv.id]: (versions[cv.id] ?? 0) + 1 }));
    } catch (e) {
      toast(e instanceof Error ? e.message : "Không tạo được PDF");
    } finally {
      setBusyId(null);
    }
  }

  function onRename(cv: CandidateCvItem) {
    setRenaming({ cv, title: cv.title ?? "" });
  }

  async function submitRename(e: FormEvent) {
    e.preventDefault();
    if (!renaming) return;
    const { cv } = renaming;
    const title = renaming.title.trim();
    if (!title) return;
    if (title === cv.title) {
      setRenaming(null);
      return;
    }
    setBusyId(cv.id);
    try {
      const updated = await cvsApi.rename(cv.id, title);
      setCvs((list) => (list ?? []).map((item) => (item.id === updated.id ? updated : item)));
      setRenaming(null);
      toast("Đã đổi tên CV.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Không đổi được tên CV");
    } finally {
      setBusyId(null);
    }
  }

  useEffect(() => {
    if (!renaming) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setRenaming(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [renaming]);

  const count = cvs?.length ?? 0;
  const remaining = Math.max(0, MAX_CANDIDATE_CVS - count);

  return (
    <>
      <SiteHeader active="cv" mode="candidate" />
      <div
        className="wrap"
        style={{
          paddingTop: 32,
          paddingBottom: 64,
          display: "flex",
          flexDirection: "column",
          gap: 24,
        }}
      >
        <div className="page-head" style={{ marginBottom: 0 }}>
          <div>
            <h1 style={{ fontSize: 34 }}>CV của tôi</h1>
            <p className="muted">
              {count} / {MAX_CANDIDATE_CVS} CV · CV chính được dùng cho matching và gợi ý việc làm.
            </p>
          </div>
          <div className="row">
            {remaining > 0 ? (
              <Link to="/candidate/cv?new=1" className="btn btn-p">
                Tải CV lên
              </Link>
            ) : (
              <button type="button" className="btn btn-p" disabled title="Đã đủ số CV tối đa">
                Tải CV lên
              </button>
            )}
            <button
              type="button"
              className="btn btn-g"
              disabled={remaining === 0}
              title={remaining === 0 ? "Đã đủ số CV tối đa" : undefined}
              onClick={() => void openTemplatePicker()}
            >
              Tạo CV từ đầu
            </button>
          </div>
        </div>

        {cvs === null ? (
          <p className="muted">Đang tải…</p>
        ) : (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 340px), 1fr))",
              gap: 18,
            }}
          >
            {cvs.map((c) => {
              const canDownload = !!(c.fileName || c.hasGeneratedPdf);
              return (
                <article
                  key={c.id}
                  className="card"
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 12,
                    border: c.main ? "2px solid var(--brand)" : undefined,
                  }}
                >
                  <CvPreviewThumb
                    key={`${c.id}-${c.updatedAt}-${previewVersions[c.id] ?? 0}`}
                    cv={c}
                    busy={busyId === c.id}
                    onOpen={() => setViewingCv(c)}
                    onGenerate={() => void onGeneratePdf(c)}
                  />

                  <div className="between">
                    <h3 style={{ fontSize: 18 }}>{c.title}</h3>
                    {c.main ? <span className="badge b-brand">CV chính</span> : null}
                  </div>

                  <p className="small muted">
                    {c.fileName
                      ? `Tải lên ${c.fileName}`
                      : c.hasGeneratedPdf
                        ? "Tạo từ form · Đã có PDF"
                        : "Tạo từ form"}{" "}
                    · Cập nhật {shortDate(c.updatedAt)}
                  </p>

                  <div className="row" style={{ gap: 6 }}>
                    {c.skills.slice(0, 8).map((s) => (
                      <span key={s} className="tag">
                        {s}
                      </span>
                    ))}
                  </div>

                  <div
                    className="row"
                    style={{
                      gap: 8,
                      borderTop: "1px solid var(--line)",
                      paddingTop: 14,
                      marginTop: "auto",
                    }}
                  >
                    <Link to={`/candidate/cv/edit?cvId=${c.id}`} className="btn btn-g btn-sm">
                      Sửa
                    </Link>
                    <button
                      type="button"
                      className="btn btn-g btn-sm"
                      disabled={busyId === c.id}
                      onClick={() => onRename(c)}
                    >
                      Đổi tên
                    </button>
                    <button
                      type="button"
                      className="btn btn-g btn-sm"
                      disabled={!canDownload}
                      title={!canDownload ? "Lưu CV để tạo PDF hoặc tải file lên" : undefined}
                      onClick={() => onDownload(c)}
                    >
                      Tải file
                    </button>
                    {!c.main ? (
                      <button
                        type="button"
                        className="btn btn-g btn-sm"
                        disabled={busyId === c.id}
                        onClick={() => onSetMain(c)}
                      >
                        Đặt làm CV chính
                      </button>
                    ) : null}
                    <button
                      type="button"
                      className="btn btn-d btn-sm"
                      style={{ marginLeft: "auto" }}
                      disabled={busyId === c.id || c.inActiveApplication}
                      title={
                        c.inActiveApplication
                          ? "CV đang đính kèm trong đơn ứng tuyển chưa kết thúc"
                          : undefined
                      }
                      onClick={() => setConfirmDelete(c)}
                    >
                      Xóa
                    </button>
                  </div>
                </article>
              );
            })}

            {remaining > 0 ? (
              <Link
                to="/candidate/cv?new=1"
                className="card"
                style={{
                  borderStyle: "dashed",
                  borderColor: "var(--line-strong)",
                  background: "transparent",
                  display: "grid",
                  placeItems: "center",
                  minHeight: 360,
                  textAlign: "center",
                }}
              >
                <div className="stack" style={{ alignItems: "center", gap: 8 }}>
                  <span className="disp" style={{ fontSize: 40, color: "var(--brand)" }}>
                    +
                  </span>
                  <p style={{ fontWeight: 650 }}>Thêm CV</p>
                  <p className="small muted">Còn {remaining} chỗ trống</p>
                </div>
              </Link>
            ) : null}
          </div>
        )}

        {cvs?.some((c) => c.inActiveApplication) ? (
          <div className="note note-warn small">
            Không thể xóa CV đang đính kèm trong đơn ứng tuyển chưa kết thúc.
          </div>
        ) : null}
      </div>

      {viewingCv ? (
        <CvViewerModal cv={viewingCv} onClose={() => setViewingCv(null)} onDownload={() => void onDownload(viewingCv)} />
      ) : null}

      {pickOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="cv-pick-tpl-title"
          className="cvt-dialog"
        >
          <div className="scrim" onClick={() => setPickOpen(false)} />
          <div className="modal stack cvt-modal-md cvt-modal-pick" style={{ gap: 16 }}>
            <div className="between">
              <div>
                <h2 id="cv-pick-tpl-title" style={{ fontSize: 22 }}>
                  Chọn mẫu CV
                </h2>
                <p className="small muted">
                  Mẫu chỉ ảnh hưởng hình thức PDF xuất ra, không ảnh hưởng kết quả matching.
                </p>
              </div>
              <button
                type="button"
                className="btn btn-g btn-sm"
                onClick={() => setPickOpen(false)}
              >
                Đóng
              </button>
            </div>

            {loadingTemplates ? (
              <p className="muted">Đang tải danh sách mẫu CV…</p>
            ) : !templates || templates.length === 0 ? (
              <p className="note note-warn small">
                Hiện chưa có mẫu CV nào đang bật. Bạn vẫn có thể tiếp tục tạo CV.
              </p>
            ) : (
              <div className="cvt-tpl-grid">
                {templates.map((t) => {
                  const selected = t.id === selectedTemplateId;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => setSelectedTemplateId(t.id)}
                      className="card"
                      style={{
                        padding: 10,
                        textAlign: "left",
                        cursor: "pointer",
                        display: "flex",
                        flexDirection: "column",
                        gap: 8,
                        border: selected ? "2px solid var(--brand)" : undefined,
                        background: selected ? "var(--brand-soft)" : "var(--paper)",
                      }}
                    >
                      <CvTemplateThumb
                        name={t.name}
                        type={t.type}
                        config={t.config}
                        thumbnailUrl={t.thumbnailUrl}
                        height={140}
                      />
                      <div className="between" style={{ gap: 6 }}>
                        <span style={{ fontWeight: 650, fontSize: 14 }}>{t.name}</span>
                      </div>
                      <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
                        <span className="badge b-plain">
                          {t.type === "CONFIG" ? "Cấu hình" : "Word"}
                        </span>
                        {t.isDefault ? <span className="badge b-brand">Mặc định</span> : null}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            <div className="row" style={{ justifyContent: "flex-end", gap: 10 }}>
              <button type="button" className="btn btn-g btn-sm" onClick={() => setPickOpen(false)}>
                Hủy
              </button>
              <button
                type="button"
                className="btn btn-p btn-sm"
                disabled={loadingTemplates}
                onClick={onContinueWithTemplate}
              >
                Tiếp tục
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {renaming ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="cv-rename-title"
          style={{ position: "fixed", inset: 0, zIndex: 50, display: "grid", placeItems: "center", padding: 16 }}
        >
          <div className="scrim" onClick={() => setRenaming(null)} />
          <form className="modal stack" style={{ gap: 16, width: "min(480px, 100%)" }} onSubmit={submitRename}>
            <div>
              <h2 id="cv-rename-title" style={{ fontSize: 22 }}>Đổi tên CV</h2>
              {renaming.cv.fileName ? (
                <p className="small muted" style={{ marginTop: 4 }}>Tệp: {renaming.cv.fileName}</p>
              ) : null}
            </div>
            <div className="field">
              <label htmlFor="cv-rename-input">Tên CV</label>
              <input
                id="cv-rename-input"
                className="input"
                autoFocus
                onFocus={(e) => e.currentTarget.select()}
                maxLength={CV_TITLE_MAX}
                value={renaming.title}
                placeholder="Ví dụ: CV Backend Java"
                onChange={(e) => setRenaming({ ...renaming, title: e.target.value })}
                aria-invalid={!renaming.title.trim()}
                aria-describedby="cv-rename-help"
              />
              <p id="cv-rename-help" className="small muted" style={{ marginTop: 6, display: "flex", justifyContent: "space-between", gap: 12 }}>
                <span>{renaming.title.trim() ? "Tên chỉ để bạn phân biệt các CV, không ảnh hưởng kết quả matching." : <span style={{ color: "var(--danger)" }}>Tên CV không được để trống.</span>}</span>
                <span>{renaming.title.length}/{CV_TITLE_MAX}</span>
              </p>
            </div>
            <div className="row" style={{ justifyContent: "flex-end", gap: 10 }}>
              <button type="button" className="btn btn-g btn-sm" onClick={() => setRenaming(null)}>Hủy</button>
              <button
                type="submit"
                className="btn btn-p btn-sm"
                disabled={!renaming.title.trim() || busyId === renaming.cv.id}
              >
                {busyId === renaming.cv.id ? "Đang lưu…" : "Lưu"}
              </button>
            </div>
          </form>
        </div>
      ) : null}

      {confirmDelete ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="cv-del-title"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 50,
            display: "grid",
            placeItems: "center",
            padding: 16,
          }}
        >
          <div className="scrim" onClick={() => setConfirmDelete(null)} />
          <div className="modal stack" style={{ gap: 16 }}>
            <h2 id="cv-del-title" style={{ fontSize: 22 }}>
              Xác nhận xóa CV
            </h2>
            <p className="small" style={{ color: "var(--ink-soft)" }}>
              Bạn có chắc muốn xóa <strong>{confirmDelete.title}</strong>
              {confirmDelete.fileName ? ` (${confirmDelete.fileName})` : ""}?
              Thao tác này không thể hoàn tác.
            </p>
            {confirmDelete.inActiveApplication ? (
              <p className="note note-warn small">
                CV này đang đính kèm trong một đơn ứng tuyển chưa kết thúc.
              </p>
            ) : null}
            <div className="row" style={{ justifyContent: "flex-end", gap: 10 }}>
              <button
                type="button"
                className="btn btn-g btn-sm"
                disabled={busyId === confirmDelete.id}
                onClick={() => setConfirmDelete(null)}
              >
                Hủy
              </button>
              <button
                type="button"
                className="btn btn-d btn-sm"
                disabled={busyId === confirmDelete.id}
                onClick={onConfirmRemove}
              >
                {busyId === confirmDelete.id ? "Đang xóa…" : "Xóa CV"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}
