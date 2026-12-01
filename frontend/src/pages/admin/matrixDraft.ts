import type { ActionCode, MatrixDto, MatrixRow } from "../../api/client";

/** Ô đang tick theo màn hình. */
export type MatrixDraft = Record<number, ActionCode[]>;

export function toDraft(m: MatrixDto): MatrixDraft {
  return Object.fromEntries(m.rows.map((r) => [r.screenId, r.actions]));
}

export function toRows(m: MatrixDto, draft: MatrixDraft): MatrixRow[] {
  return m.screens.map((s) => ({ screenId: s.id, actions: draft[s.id] ?? [] })).filter((r) => r.actions.length > 0);
}

export function isDirty(m: MatrixDto, draft: MatrixDraft): boolean {
  return m.rows.some((r) => [...r.actions].sort().join() !== [...(draft[r.screenId] ?? [])].sort().join());
}
