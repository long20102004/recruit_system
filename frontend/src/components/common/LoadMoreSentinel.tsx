import { useEffect, useRef } from "react";

/** Mốc cuối danh sách: lọt vào khung nhìn (trước 400px) thì gọi tải tiếp, kiểu lướt bảng tin. */
export function LoadMoreSentinel({ hasMore, loading, onLoadMore }: { hasMore: boolean; loading: boolean; onLoadMore: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || !hasMore || loading) return;
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) onLoadMore();
    }, { rootMargin: "400px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [hasMore, loading, onLoadMore]);
  if (!hasMore && !loading) return null;
  return (
    <div ref={ref} className="small muted" style={{ textAlign: "center", padding: "12px 0" }} aria-live="polite">
      {loading ? "Đang tải thêm việc làm…" : (
        <button type="button" className="btn btn-g btn-sm" onClick={onLoadMore}>Xem thêm việc làm</button>
      )}
    </div>
  );
}
