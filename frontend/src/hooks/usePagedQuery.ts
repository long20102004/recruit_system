import { useEffect, useRef, useState } from "react";
import type { PageDto } from "../api/client";
import { useToast } from "../context/ToastContext";

export function usePagedQuery<T>(fetcher: (page: number) => Promise<PageDto<T>>, deps: unknown[]) {
  const [data, setData] = useState<PageDto<T> | null>(null);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(0);
  const [version, setVersion] = useState(0);
  const requestId = useRef(0);
  const previousDeps = useRef(deps);
  const fetcherRef = useRef(fetcher);
  const { toast } = useToast();
  useEffect(() => { fetcherRef.current = fetcher; });

  useEffect(() => {
    const changed = previousDeps.current.length !== deps.length || deps.some((dep, i) => !Object.is(dep, previousDeps.current[i]));
    previousDeps.current = deps;
    if (changed && page !== 0) {
      setPage(0);
      return;
    }
    const id = ++requestId.current;
    setLoading(true);
    Promise.resolve().then(() => fetcherRef.current(page)).then((result) => {
      if (requestId.current === id) setData(result);
    }).catch((error: unknown) => {
      if (requestId.current === id) toast(error instanceof Error ? error.message : "Không thể tải danh sách");
    }).finally(() => {
      if (requestId.current === id) setLoading(false);
    });
    const requests = requestId;
    return () => { requests.current++; };
  // deps là các bộ lọc do nơi gọi cung cấp; fetcher được cập nhật qua ref.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, version, toast, ...deps]);

  return { data, loading, page, setPage, reload: () => setVersion((value) => value + 1) };
}
