import { api, apiBlob, type PageDto } from "./client";

export type QuestionType = "Kiến thức" | "Áp dụng" | "Tình huống";
export const QUESTION_TYPES: QuestionType[] = ["Kiến thức", "Áp dụng", "Tình huống"];
export const QUESTION_LEVELS = ["Intern", "Junior", "Middle", "Senior"];

export interface RubricCriterion {
  name: string;
  /** Trọng số phần trăm; tổng các tiêu chí nên bằng 100. */
  weight: number;
  points: string;
  keywords: string;
  misconceptions: string;
}

export interface BankQuestion {
  id: number;
  questionText: string;
  topic: string;
  level: string;
  type: QuestionType;
  referenceAnswer: string;
  rubric: RubricCriterion[];
  approved: boolean;
  enabled: boolean;
}

export type BankQuestionInput = Omit<BankQuestion, "id" | "approved" | "enabled">;

export interface QuestionBankListParams {
  q?: string;
  topic?: string;
  level?: string;
  review?: "" | "pending" | "approved";
  page?: number;
  size?: number;
}

export interface QuestionImportResult {
  total: number;
  imported: number;
  errors: { sheet: string; row: number | null; column: string; message: string }[];
}

const base = "/interviews/admin/questions";

export const questionBankApi = {
  async downloadTemplate() {
    const blob = await apiBlob(`${base}/import/template`);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "mau-cau-hoi.xlsx";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
  importFile(file: File, dryRun: boolean, approve: boolean) {
    const form = new FormData();
    form.append("file", file);
    return api<QuestionImportResult>(`${base}/import?dryRun=${dryRun}&approve=${approve}`, { method: "POST", body: form });
  },
  list(params?: QuestionBankListParams) {
    const query = new URLSearchParams();
    const q = params?.q?.trim();
    if (q) query.set("q", q);
    if (params?.topic && params.topic !== "ALL") query.set("topic", params.topic);
    if (params?.level && params.level !== "ALL") query.set("level", params.level);
    if (params?.review) query.set("review", params.review);
    query.set("page", String(params?.page ?? 0));
    query.set("size", String(params?.size ?? 10));
    return api<PageDto<BankQuestion>>(`${base}?${query.toString()}`);
  },
  topics: () => api<string[]>(`${base}/topics`),
  create: (input: BankQuestionInput) =>
    api<BankQuestion>(base, { method: "POST", body: JSON.stringify(input) }),
  update: (id: number, input: BankQuestionInput) =>
    api<BankQuestion>(`${base}/${id}`, { method: "PUT", body: JSON.stringify(input) }),
  setEnabled: (id: number, enabled: boolean) =>
    api<BankQuestion>(`${base}/${id}`, { method: "PATCH", body: JSON.stringify({ enabled }) }),
  setApproved: (id: number, approved: boolean) =>
    api<BankQuestion>(`${base}/${id}`, { method: "PATCH", body: JSON.stringify({ approved }) }),
  archive: (id: number) => api<void>(`${base}/${id}`, { method: "DELETE" }),
};
