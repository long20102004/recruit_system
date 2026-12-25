import type { JobFiltersDto } from "../api/client";

export type WorkLocation = string;
export interface LocationOption { code: WorkLocation; label: string }

export function locationKey(value: string) {
  const key = value.trim().toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d")
    .replace(/^(?:thanh pho|tp|tinh)[.\s]+/, "").replace(/[^a-z0-9]/g, "");
  return ["hcm", "tphcm", "hcmc", "saigon"].includes(key) ? "hochiminh" : key;
}

export function locationLabels(filters: JobFiltersDto | null, extra: string[] = []) {
  const labels = filters?.locations?.map(({ label }) => label) ?? [];
  return [...new Set([...labels, ...extra].filter(Boolean))].sort((a, b) => a.localeCompare(b, "vi"));
}

export function locationSummary(selected: WorkLocation[], options?: LocationOption[]) {
  if (!selected.length) return "Toàn quốc, gồm cả Remote";
  if (!options) return `${selected.length} địa điểm`;
  const labels = selected.map((code) => options.find((option) => option.code === code)?.label ?? code);
  return labels.slice(0, 3).join(", ") + (labels.length > 3 ? ` và ${labels.length - 3} nơi khác` : "");
}
