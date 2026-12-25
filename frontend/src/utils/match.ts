import type { MatchBand } from "../api/client";
import type { MatchResult } from "../types";
import { pct } from "./format";

export const BAND_LABEL: Record<MatchBand, string> = {
  high: "Phù hợp cao",
  mid: "Cân nhắc",
  low: "Phù hợp thấp",
};

/** Nhãn cho ứng viên: mức khớp của cvmatch, không hiện điểm; engine cũ không có mức nên hiện %. */
export function matchLabel(match: Pick<MatchResult, "band" | "score">): string {
  return match.band ? BAND_LABEL[match.band] : `${pct(match.score)}% phù hợp`;
}

/** Thứ tự server đã xếp (hồ sơ chưa đạt yêu cầu bắt buộc nằm sau dù điểm cao); chưa có hạng thì theo điểm. */
export function byRank(a: Pick<MatchResult, "rank" | "score">, b: Pick<MatchResult, "rank" | "score">): number {
  return (a.rank || Infinity) - (b.rank || Infinity) || b.score - a.score;
}

/** Lý do hồ sơ bị xếp sau, hoặc null. */
export function blockedNote(match: { capApplied?: boolean | null; blockedBy?: string[] }): string | null {
  if (!match.capApplied) return null;
  const names = (match.blockedBy ?? []).map((text) => `“${text.replace(/[.\s]+$/, "")}”`).join(", ");
  return names ? `Bị xếp sau vì chưa đạt yêu cầu bắt buộc: ${names}.` : "Bị xếp sau vì chưa đạt yêu cầu bắt buộc.";
}
