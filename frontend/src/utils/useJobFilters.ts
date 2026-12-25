import { useEffect, useState } from "react";
import { jobsApi, type FilterOptionDto, type JobFiltersDto } from "../api/client";
import { locationLabels } from "./workLocations";

export function cityValues(filters: JobFiltersDto | null, fallback: string[], current: string) {
  return locationLabels(filters, filterValues(filters?.cities, fallback, current));
}

/** Giá trị lọc của mọi tin đang tuyển; null khi chưa tải xong hoặc API lỗi. */
export function useJobFilters(): JobFiltersDto | null {
  const [filters, setFilters] = useState<JobFiltersDto | null>(null);
  useEffect(() => {
    let active = true;
    jobsApi.filters().then((f) => { if (active) setFilters(f); }).catch(() => undefined);
    return () => { active = false; };
  }, []);
  return filters;
}

/** Lựa chọn của một ô lọc: giá trị từ server (nếu không có thì dùng `fallback`) kèm giá trị đang chọn. */
export function filterValues(fromServer: FilterOptionDto[] | undefined, fallback: string[], current: string): string[] {
  const values = fromServer ? fromServer.map((o) => o.value) : fallback;
  // Giá trị đang chọn có thể đến từ URL và không có trong danh sách.
  return [...new Set([...values, current === "all" ? "" : current].filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, "vi"));
}
