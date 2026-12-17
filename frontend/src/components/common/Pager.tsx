import type { RefObject } from "react";
import type { PageDto } from "../../api/client";

export function Pager({ data, onPage, loading = false, scrollTo }: {
  data: PageDto<unknown> | null;
  onPage: (page: number) => void;
  loading?: boolean;
  scrollTo?: RefObject<HTMLElement | null>;
}) {
  if (!data || data.totalPages <= 1) return null;
  const page = data.pageNumber;
  const total = data.totalPages;
  const start = Math.max(1, Math.min(page - 1, total - 5));
  const pages = Array.from(new Set([0, ...Array.from({ length: Math.min(5, total - 2) }, (_, i) => start + i), total - 1])).sort((a, b) => a - b);

  function goTo(next: number) {
    onPage(next);
    if (scrollTo?.current) {
      const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      scrollTo.current.scrollIntoView({ block: "start", behavior: reduced ? "instant" : "smooth" });
    } else {
      window.scrollTo({ top: 0 });
    }
  }

  return (
    <nav className="row" aria-label="Phân trang" style={{ justifyContent: "center", gap: 8 }}>
      <button type="button" className="btn btn-g btn-sm" aria-label="Trang trước" disabled={loading || page === 0} onClick={() => goTo(page - 1)}>‹</button>
      {pages.map((number, i) => (
        <span key={number} className="row" style={{ gap: 8 }}>
          {i > 0 && number - pages[i - 1] > 1 ? <span aria-hidden="true">…</span> : null}
          <button type="button" className={`btn btn-sm ${number === page ? "btn-p" : "btn-g"}`} aria-label={`Trang ${number + 1}`} aria-current={number === page ? "page" : undefined} disabled={loading || number === page} onClick={() => goTo(number)}>{number + 1}</button>
        </span>
      ))}
      <button type="button" className="btn btn-g btn-sm" aria-label="Trang sau" disabled={loading || page >= total - 1} onClick={() => goTo(page + 1)}>›</button>
      <span className="small muted">Trang {page + 1}/{total} · {data.totalElements} mục</span>
    </nav>
  );
}
