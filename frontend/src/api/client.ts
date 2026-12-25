import type {
  CvImportBatchDetailDto,
  CvImportBatchDto,
  CvImportItemDto,
  CvImportJobSummaryDto,
  CvImportMatchDto,
  CvImportRunDto,
} from "../types";
import type { CompanyDto } from "./mock/companyMock";
import type { WorkLocation, LocationOption } from "../utils/workLocations";
export type { CompanyDto } from "./mock/companyMock";

const API_BASE = import.meta.env.VITE_API_URL ?? "/api";

const TOKEN_KEY = "hirelens_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  /** Mã lỗi nghiệp vụ từ backend (ví dụ 2003 chưa xác thực email), nếu có. */
  code?: number;
  data?: Record<string, unknown> | null;

  constructor(
    status: number,
    message: string,
    code?: number,
    data?: Record<string, unknown> | null
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.data = data;
  }
}

/** Mã lỗi auth (specs/003-auth-flow, contracts/auth-api.md). */
export const AuthErrorCode = {
  INVALID_CREDENTIALS: 2001,
  EMAIL_NOT_VERIFIED: 2003,
  LOGIN_TEMPORARILY_LOCKED: 2004,
  ACCOUNT_LOCKED: 2005,
  INVALID_LINK_TOKEN: 2006,
} as const;

async function parseError(res: Response): Promise<ApiError> {
  try {
    const data = (await res.json()) as {
      message?: string;
      code?: number;
      data?: Record<string, unknown> | null;
    };
    return new ApiError(
      res.status,
      data.message ?? res.statusText,
      data.code,
      data.data
    );
  } catch {
    return new ApiError(res.status, res.statusText || "Request failed");
  }
}

export async function api<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    throw await parseError(res);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** API trả khung BaseResponse {code, message, data}: lấy data ra. */
export async function apiData<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await api<BaseResponse<T>>(path, options);
  return res?.data as T;
}

export async function apiBlob(path: string): Promise<Blob> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) throw await parseError(res);
  return res.blob();
}

async function apiText(path: string, options: RequestInit = {}): Promise<string> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    throw await parseError(res);
  }
  return res.text();
}

/** Link ký tạm tới file private trên R2 (specs/008-r2-storage). */
export interface FileLinkDto {
  url: string;
  expiresAt: string;
}

export interface CvPreviewDto extends FileLinkDto {
  pageCount: number;
}

/**
 * Lấy link ký tạm từ backend rồi mở file. Link do R2 cấp đã kèm Content-Disposition
 * (attachment để tải, inline để xem) nên không cần đọc nội dung qua fetch.
 */
export async function openFileLink(path: string, mode: "download" | "view" = "download"): Promise<void> {
  const link = await apiData<FileLinkDto>(path);
  if (mode === "view") {
    window.open(link.url, "_blank", "noopener,noreferrer");
    return;
  }
  const a = document.createElement("a");
  a.href = link.url;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

/** Tham số phân trang (page từ 0). Backend giới hạn size tối đa {@link MAX_PAGE_SIZE}. */
export interface FilterOptionDto { value: string; count: number }
export interface JobFiltersDto {
  locations: LocationOption[];
  total: number;
  cities: FilterOptionDto[];
  levels: FilterOptionDto[];
  workTypes: FilterOptionDto[];
  skills: FilterOptionDto[];
}

export interface PageParams {
  page?: number;
  size?: number;
}

export const MAX_PAGE_SIZE = 100;

function pageQuery(params?: PageParams, extra?: Record<string, string | undefined>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(extra ?? {})) if (v) q.set(k, v);
  q.set("page", String(params?.page ?? 0));
  q.set("size", String(params?.size ?? 20));
  return `?${q.toString()}`;
}

export const authApi = {
  logout: () => apiData<MessageResponse>("/auth/logout", { method: "POST", keepalive: true }),
  login: (email: string, password: string) =>
    apiData<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (body: RegisterBody) =>
    apiData<RegisterResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  /** Đăng ký nhà tuyển dụng kèm thông tin công ty (specs/013). */
  registerRecruiter: (body: RegisterRecruiterBody) =>
    apiData<RegisterResponse>("/auth/register-recruiter", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  /** Đăng nhập bằng ID token của Google Identity Services (specs/005-google-login). */
  google: (credential: string) =>
    apiData<AuthResponse>("/auth/google", {
      method: "POST",
      body: JSON.stringify({ credential }),
    }),
  verifyEmail: (token: string) =>
    apiData<AuthResponse>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),
  resendVerification: (email: string) =>
    apiData<MessageResponse>("/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  forgotPassword: (email: string) =>
    apiData<MessageResponse>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, newPassword: string) =>
    apiData<MessageResponse>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token, newPassword }),
    }),
  me: () => apiData<UserDto>("/auth/me"),
  /** company bắt buộc khi chọn COMPANY. */
  chooseRole: (accountType: "CANDIDATE" | "COMPANY", company?: CompanyInfoInput) =>
    apiData<AuthResponse>("/auth/role", {
      method: "POST",
      body: JSON.stringify({ accountType, company }),
    }),
};

/** Tài khoản của chính người dùng (specs/006-account-settings, màn C14). */
export type Gender = "MALE" | "FEMALE" | "OTHER";
export type NotificationType =
  | "APPLICATION_STATUS"
  | "INTERVIEW_INVITE"
  | "APPLICATION_RECEIVED"
  | "JOB_ALERT"
  | "COMPANY_INVITE"
  | "CV_PROCESSED"
  | "COMPANY_STATUS"
  | "JOB_MODERATION"
  | "CV_IMPORT_MATCHED";

export type NotificationCategory = "application" | "interview" | "alert" | "company" | "cv";

export interface NotificationDto {
  id: number;
  type: NotificationType;
  category: NotificationCategory;
  title: string;
  body: string | null;
  link: string | null;
  read: boolean;
  createdAt: string;
}

export interface UnreadCountDto {
  count: number;
}

export interface ProfileDto {
  id: number;
  fullName: string;
  email: string;
  phone: string | null;
  /** yyyy-MM-dd */
  dateOfBirth: string | null;
  gender: Gender | null;
  accountType: AccountType;
  /** false: tài khoản tạo bằng Google, chưa đặt mật khẩu. */
  passwordSet: boolean;
  googleLinked: boolean;
}

export interface UpdateProfileBody {
  fullName: string;
  phone: string | null;
  dateOfBirth: string | null;
  gender: Gender | null;
}

export interface NotificationPrefDto {
  type: NotificationType;
  inApp: boolean;
  email: boolean;
}

export const accountApi = {
  profile: () => apiData<ProfileDto>("/account/profile"),
  updateProfile: (body: UpdateProfileBody) =>
    apiData<ProfileDto>("/account/profile", { method: "PUT", body: JSON.stringify(body) }),
  /** Trả token mới; các phiên khác bị đăng xuất. */
  changePassword: (currentPassword: string | null, newPassword: string) =>
    apiData<AuthResponse>("/account/password", {
      method: "POST",
      body: JSON.stringify({ currentPassword, newPassword }),
    }),
  notifications: () => apiData<{ items: NotificationPrefDto[] }>("/account/notifications"),
  updateNotifications: (items: NotificationPrefDto[]) =>
    apiData<{ items: NotificationPrefDto[] }>("/account/notifications", {
      method: "PUT",
      body: JSON.stringify({ items }),
    }),
};

/** Thông báo & SSE stream (specs/009-notification-service). */
export const notificationsApi = {
  list: (params?: { category?: NotificationCategory; unread?: boolean; page?: number; size?: number }) =>
    apiData<PageDto<NotificationDto>>(
      `/notifications${pageQuery(params, {
        category: params?.category,
        unread: params?.unread != null ? String(params.unread) : undefined,
      })}`
    ),
  unreadCount: () => apiData<UnreadCountDto>("/notifications/unread-count"),
  markRead: (id: number) =>
    apiData<NotificationDto>(`/notifications/${id}/read`, { method: "POST" }),
  markAllRead: () =>
    apiData<UnreadCountDto>("/notifications/read-all", { method: "POST" }),
  streamUrl: () => `${API_BASE}/notifications/stream`,
};

export const companyMembershipApi = {
  mine: () => api<{ id: number; name: string }[]>("/recruiter/companies"),
  leave: () => apiData<void>("/company/leave", { method: "POST" }),
};

export interface CompanySummaryDto {
  id: number;
  name: string;
  description: string | null;
  website: string | null;
  address: string | null;
  openJobsCount: number;
}

export const companiesApi = {
  list: () => api<CompanySummaryDto[]>("/companies"),
  detail: (id: number) => api<CompanySummaryDto>(`/companies/${id}`),
  jobs: (id: number, page: number) => apiData<PageDto<JobDto>>(`/companies/${id}/jobs${pageQuery({ page })}`),
};

export const adminCompaniesApi = {
  list: (params?: PageParams & { status?: string; q?: string }) =>
    apiData<PageDto<CompanyDto>>(`/admin/companies${pageQuery({ size: 10, ...params }, {
      status: params?.status && params.status !== "ALL" ? params.status : undefined,
      q: params?.q?.trim() || undefined,
    })}`),
  counts: (params?: { q?: string }) => {
    const q = new URLSearchParams();
    if (params?.q?.trim()) q.set("q", params.q.trim());
    return apiData<Record<string, number>>(`/admin/companies/counts${q.size ? `?${q}` : ""}`);
  },
};

export const adminJobsApi = {
  list: (params?: PageParams & { status?: string; companyId?: number; keyword?: string }) =>
    apiData<PageDto<JobDto>>(`/admin/jobs${pageQuery({ size: 10, ...params }, {
      status: params?.status && params.status !== "ALL" ? params.status : undefined,
      companyId: params?.companyId != null ? String(params.companyId) : undefined,
      keyword: params?.keyword?.trim() || undefined,
    })}`),
  counts: (params?: { companyId?: number; keyword?: string }) => {
    const q = new URLSearchParams();
    if (params?.companyId != null) q.set("companyId", String(params.companyId));
    if (params?.keyword?.trim()) q.set("keyword", params.keyword.trim());
    return apiData<Record<string, number>>(`/admin/jobs/counts${q.size ? `?${q}` : ""}`);
  },
  companyOptions: () => apiData<{ id: number; name: string }[]>("/admin/jobs/company-options"),
};

export interface ModeratedJobDto {
  job: JobDto;
  lockedAt: string | null;
  reason: string | null;
  note: string | null;
}

export const jobsApi = {
  moderation: (params?: PageParams) => apiData<PageDto<ModeratedJobDto>>(`/jobs/moderation${pageQuery(params)}`),
  lock: (id: number, reason: string, note: string) =>
    api<ModeratedJobDto>(`/jobs/moderation/${id}/lock`, { method: "PUT", body: JSON.stringify({ reason, note }) }),
  unlock: (id: number) => api<ModeratedJobDto>(`/jobs/moderation/${id}/lock`, { method: "DELETE" }),
  /** Giá trị lọc và từ khóa phổ biến, tính trên toàn bộ tin đang tuyển. */
  filters: () => apiData<JobFiltersDto>("/jobs/filters"),
  similar: (id: number) => api<JobDto[]>(`/jobs/${id}/similar`),
  own: (id: number) => api<JobDto>(`/jobs/mine/${id}`),
  list: (params?: { keyword?: string; city?: string; minSalary?: number; level?: string; workType?: string } & PageParams) =>
    apiData<PageDto<JobDto>>(`/jobs${pageQuery(params, {
      keyword: params?.keyword?.trim() || undefined,
      city: params?.city && params.city !== "all" ? params.city : undefined,
      minSalary: params?.minSalary != null && params.minSalary > 0 ? String(params.minSalary) : undefined,
      level: params?.level && params.level !== "all" ? params.level : undefined,
      workType: params?.workType && params.workType !== "all" ? params.workType : undefined,
    })}`),
  mine: (params?: PageParams & { status?: string; keyword?: string }) => apiData<PageDto<JobDto>>(`/jobs/mine${pageQuery(params, {
    status: params?.status && params.status !== "ALL" ? params.status : undefined,
    keyword: params?.keyword?.trim() || undefined,
  })}`),
  mineCounts: (params?: { keyword?: string }) => {
    const q = new URLSearchParams();
    if (params?.keyword?.trim()) q.set("keyword", params.keyword.trim());
    return apiData<Record<string, number>>(`/jobs/mine/counts${q.size ? `?${q}` : ""}`);
  },
  /** Bản công khai: không có tin nháp và tin bị khoá. */
  get: (id: number) => api<JobDto>(`/jobs/${id}`),
  /** Tin của công ty mình, kể cả nháp. */
  mineById: (id: number) => api<JobDto>(`/jobs/mine/${id}`),
  create: (body: CreateJobBody) =>
    api<JobDto>("/jobs", { method: "POST", body: JSON.stringify(body) }),
  update: (id: number, body: CreateJobBody) =>
    api<JobDto>(`/jobs/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  remove: (id: number) =>
    api<void>(`/jobs/${id}`, { method: "DELETE" }),
  renew: (id: number, deadline?: string) =>
    api<JobDto>(`/jobs/${id}/renew`, {
      method: "POST",
      body: JSON.stringify(deadline ? { deadline } : {}),
    }),
  updateStatus: (id: number, status: string) =>
    api<JobDto>(`/jobs/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
};

export const applicationsApi = {
  apply: (jobId: number, body?: { cvDocumentId?: number; coverLetter?: string }) =>
    api<ApplicationDto>(`/applications/jobs/${jobId}`, {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }),
  mine: (params?: PageParams & { status?: string; sort?: "new" | "old" }) => apiData<PageDto<ApplicationDto>>(`/applications/mine${pageQuery(params, {
    status: params?.status && params.status !== "ALL" ? params.status : undefined,
    sort: params?.sort,
  })}`),
  mineCounts: () => apiData<Record<string, number>>("/applications/mine/counts"),
  recruiter: (params?: PageParams & { status?: string; jobId?: number; minMatchScore?: number; rank?: boolean; resultsOnly?: boolean }) =>
    apiData<PageDto<ApplicationDto>>(`/applications/recruiter${pageQuery(params, {
      status: params?.status && params.status !== "ALL" ? params.status : undefined,
      jobId: params?.jobId != null ? String(params.jobId) : undefined,
      minMatchScore: params?.minMatchScore != null ? String(params.minMatchScore) : undefined,
      rank: params?.rank ? "true" : undefined,
      resultsOnly: params?.resultsOnly ? "true" : undefined,
    })}`),
  recruiterReview: (id: number) => api<{
    cv: CvFormDto | null;
    rating: number | null;
    note: string | null;
    history: { status: string; changedAt: string }[];
  }>(`/applications/recruiter/${id}/review`),
  updateReview: (id: number, rating: number | null, note: string) =>
    api<void>(`/applications/recruiter/${id}/review`, {
      method: "PUT",
      body: JSON.stringify({ rating, note }),
    }),
  recruiterDetail: (id: number) => api<ApplicationDto>(`/applications/recruiter/${id}`),
  recruiterMatch: (id: number) => apiData<ApplicationMatchDto | null>(`/applications/recruiter/${id}/matching`),
  recruiterInterview: (id: number) =>
    apiData<ApplicationInterviewDto | null>(`/applications/recruiter/${id}/interview`),
  detail: (id: number) => apiData<ApplicationDetailDto>(`/applications/${id}`),
  updateStatus: (id: number, status: string, note?: string) =>
    apiData<ApplicationDetailDto>(`/applications/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, note: note ?? "" }),
    }),
  bulkUpdateStatus: (applicationIds: number[], status: string, note?: string) =>
    apiData<ApplicationDto[]>("/applications/bulk-status", {
      method: "PATCH",
      body: JSON.stringify({ applicationIds, status, note: note ?? "" }),
    }),
  withdraw: (id: number) =>
    apiData<ApplicationDetailDto>(`/applications/${id}/withdraw`, { method: "POST" }),
  saveNote: (id: number, rating: number, internalNote: string) =>
    apiData<ApplicationDetailDto>(`/applications/${id}/note`, {
      method: "PUT",
      body: JSON.stringify({ rating, internalNote }),
    }),
  history: (id: number) => apiData<ApplicationHistoryDto[]>(`/applications/${id}/history`),
  /** Tải PDF CV đính kèm đơn qua link ký tạm trên R2. */
  downloadCvFile: (id: number) => openFileLink(`/applications/${id}/cv-file`),
};

export const savedJobsApi = {
  list: () => apiData<SavedJobDto[]>("/saved-jobs"),
  save: (jobId: number) => apiData<SavedJobDto>(`/saved-jobs/${jobId}`, { method: "POST" }),
  unsave: (jobIdOrSavedId: number) => api<void>(`/saved-jobs/${jobIdOrSavedId}`, { method: "DELETE" }),
};

function cvQuery(cvId?: number | null): string {
  return cvId != null ? `?cvId=${cvId}` : "";
}

function cvForm(file: File): FormData {
  const fd = new FormData();
  fd.append("file", file);
  return fd;
}

/** Ứng viên có tối đa 5 CV; không truyền cvId thì làm trên CV chính. */
export const MAX_CANDIDATE_CVS = 5;

export const cvsApi = {
  workLocations: () => api<{ locations: WorkLocation[] }>("/cvs/work-locations"),
  setWorkLocations: (locations: WorkLocation[]) => api<{ locations: WorkLocation[] }>("/cvs/work-locations", {
    method: "PUT",
    body: JSON.stringify({ locations }),
  }),
  visibility: () => api<{ open: boolean }>("/cvs/visibility"),
  setVisibility: (open: boolean) => api<{ open: boolean }>("/cvs/visibility", {
    method: "PUT",
    body: JSON.stringify({ open }),
  }),
  mine: (cvId?: number | null) => api<CvFormDto>(`/cvs${cvQuery(cvId)}`),
  /** API cũ: ghi vào CV chính (chưa có CV thì tạo CV đầu tiên). */
  upload: (file: File) =>
    api<BaseResponse<CandidateProfileDto>>("/cvs", { method: "POST", body: cvForm(file) }),
  /** profile: hồ sơ đã sửa theo CandidateProfile; fields: ghi đè thêm từng field (vd "Kỹ năng suy ra"). */
  confirm: (body: { profile?: CandidateProfileDto; fields?: CvFieldDto[] }, cvId?: number | null) =>
    api<CvFormDto>(`/cvs${cvQuery(cvId)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  documents: () => apiData<CvDocumentDto[]>("/cvs/documents"),
  /** "Tạo CV từ đầu" (C04): CV trống không có file; lỗi 400 khi đã đủ {@link MAX_CANDIDATE_CVS} CV. */
  createBlank: (title?: string, templateId?: number | null) =>
    apiData<CvDocumentDto>("/cvs/documents/blank", {
      method: "POST",
      body: JSON.stringify({ title: title ?? null, templateId: templateId ?? null }),
    }),
  setTemplate: (cvId: number, templateId: number) =>
    apiData<CvDocumentDto>(`/cvs/documents/${cvId}/template`, {
      method: "PUT",
      body: JSON.stringify({ templateId }),
    }),
  generatePdf: (cvId: number) =>
    apiData<FileLinkDto>(`/cvs/documents/${cvId}/pdf`, { method: "POST" }),
  preview: (cvId: number) =>
    apiData<CvPreviewDto>(`/cvs/documents/${cvId}/preview`),
  fileLink: (cvId: number, inline = false) =>
    apiData<FileLinkDto>(`/cvs/documents/${cvId}/file?inline=${inline}`),
  previewHtml: (
    body: { templateId: number; title?: string; profile: CandidateProfileDto },
    signal?: AbortSignal
  ) =>
    apiText("/cvs/preview", {
      method: "POST",
      body: JSON.stringify(body),
      signal,
    }),
  previewDocx: (body: { templateId: number; title?: string; profile: CandidateProfileDto }) =>
    apiData<FileLinkDto>("/cvs/preview", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  /** Thêm CV mới; lỗi 400 khi đã đủ {@link MAX_CANDIDATE_CVS} CV. */
  uploadNew: (file: File) =>
    api<BaseResponse<CvUploadDto>>("/cvs/documents", { method: "POST", body: cvForm(file) }),
  reupload: (cvId: number, file: File) =>
    api<BaseResponse<CvUploadDto>>(`/cvs/documents/${cvId}/file`, { method: "POST", body: cvForm(file) }),
  rename: (cvId: number, title: string) =>
    apiData<CvDocumentDto>(`/cvs/documents/${cvId}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),
  setMain: (cvId: number) => apiData<CvDocumentDto[]>(`/cvs/documents/${cvId}/main`, { method: "POST" }),
  remove: (cvId: number) => api<void>(`/cvs/documents/${cvId}`, { method: "DELETE" }),
  /** Tải file CV gốc qua link ký tạm trên R2 (tên file do backend đặt trong link). */
  download: (cvId: number) => openFileLink(`/cvs/documents/${cvId}/file`),
};

export const matchingApi = {
  mine: (params?: PageParams) => apiData<PageDto<MatchDto>>(`/matching/mine${pageQuery(params)}`),
  refreshMine: () =>
    api<MatchDto[]>("/matching/mine/refresh", { method: "POST" }),
  forJob: (jobId: number, params?: PageParams) =>
    apiData<PageDto<MatchDto>>(`/matching/jobs/${jobId}${pageQuery(params)}`),
  run: (jobId: number, candidateId?: number) =>
    api<MatchDto>("/matching/run", {
      method: "POST",
      body: JSON.stringify({ jobId, candidateId }),
    }),
  /** cvmatch: xếp hạng lại ứng viên của một job (mặc định: ứng viên đã nộp đơn). */
  refreshJob: (jobId: number, scope?: "applicants" | "pool") =>
    api<MatchDto[]>(`/matching/jobs/${jobId}/refresh`, {
      method: "POST",
      body: JSON.stringify({ scope }),
    }),
  /** cvmatch: giải thích của một kết quả (lấy lười, lưu lại phía server). */
  explanation: (matchId: number) =>
    api<ExplanationDto>(`/matching/${matchId}/explanation`),
};

export const cvImportsApi = {
  create: (name: string, consent: boolean) =>
    apiData<CvImportBatchDto>("/cv-imports", {
      method: "POST",
      body: JSON.stringify({ name, consent }),
    }),
  list: (params?: PageParams) => apiData<PageDto<CvImportBatchDto>>(`/cv-imports${pageQuery(params)}`),
  detail: (id: number) => apiData<CvImportBatchDetailDto>(`/cv-imports/${id}`),
  upload: (id: number, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiData<CvImportItemDto>(`/cv-imports/${id}/files`, { method: "POST", body: form });
  },
  retry: (id: number, itemId: number) =>
    apiData<CvImportItemDto>(`/cv-imports/${id}/items/${itemId}/retry`, { method: "POST" }),
  match: (id: number) => apiData<CvImportRunDto>(`/cv-imports/${id}/match`, { method: "POST" }),
  matchSummary: (id: number) => apiData<CvImportJobSummaryDto[]>(`/cv-imports/${id}/matches/summary`),
  matches: (id: number, params?: PageParams & { jobId?: number; itemId?: number; band?: MatchBand[] }) => {
    const query = new URLSearchParams();
    if (params?.jobId !== undefined) query.append("jobId", String(params.jobId));
    if (params?.itemId !== undefined) query.append("itemId", String(params.itemId));
    params?.band?.forEach((band) => query.append("band", band));
    query.set("page", String(params?.page ?? 0));
    query.set("size", String(params?.size ?? 20));
    return apiData<PageDto<CvImportMatchDto>>(`/cv-imports/${id}/matches?${query}`);
  },
  explanation: (matchId: number) =>
    apiData<ExplanationDto>(`/cv-imports/matches/${matchId}/explanation`),
  fileLink: (itemId: number) => apiData<FileLinkDto>(`/cv-imports/items/${itemId}/file`),
  remove: (id: number) => api<void>(`/cv-imports/${id}`, { method: "DELETE" }),
  removeItem: (id: number, itemId: number) =>
    api<void>(`/cv-imports/${id}/items/${itemId}`, { method: "DELETE" }),
};

export const interviewsApi = {
  mine: (params?: PageParams) => apiData<PageDto<SessionDto>>(`/interviews/sessions/mine${pageQuery(params)}`),
  summary: (id: number) => api<SessionSummaryDto>(`/interviews/sessions/${id}/summary`),
  createSession: (body?: {
    jobId?: number;
    applicationId?: number;
    questionIds?: number[];
    questionCount?: number;
  }) =>
    api<SessionDto>("/interviews/sessions", {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }),
  getSession: (id: number) => api<SessionDto>(`/interviews/sessions/${id}`),
  queueEvaluation: (sessionId: number, questionId: number, answerText: string) =>
    api<QueuedEvaluationDto>(`/interviews/sessions/${sessionId}/responses/queued`, {
      method: "POST",
      body: JSON.stringify({ questionId, answerText }),
    }),
  evaluationStatus: (sessionId: number, questionId: number) =>
    api<QueuedEvaluationDto>(`/interviews/sessions/${sessionId}/responses/${questionId}/status`),
  speechToken: (signal?: AbortSignal) =>
    api<{ accessToken: string }>("/interviews/speech/token", { method: "POST", signal }),
  submit: (sessionId: number, questionId: number, answerText: string) =>
    api<EvaluationDto>(`/interviews/sessions/${sessionId}/responses`, {
      method: "POST",
      body: JSON.stringify({ questionId, answerText }),
    }),
};

export const dashboardApi = {
  recruiter: (days = 30) => api<RecruiterStatsDto>(`/dashboard/recruiter?days=${days}`),
};

/** Loại tài khoản: quyết định khu giao diện; quyền lấy từ permissions (specs/012). */
export type AccountType = "CANDIDATE" | "COMPANY" | "SYSTEM";

export interface UserDto {
  id: number;
  fullName: string;
  email: string;
  accountType: AccountType;
  roleChosen?: boolean;
  /** Mã các vai trò được gán, vd "ADMIN". */
  roles?: string[];
  /** Ô được cấp dạng "MÀN_HÌNH:HÀNH_ĐỘNG", vd "COM_JOBS:EDIT". */
  permissions?: string[];
  /** null: chưa thuộc công ty nào. */
  companyId?: number | null;
}

export interface AuthResponse {
  token: string;
  user: UserDto;
}

export interface RegisterBody {
  email: string;
  password: string;
  /** Có khi đăng ký từ liên kết mời. */
  invitationToken?: string;
}

/** Thông tin công ty khai lúc đăng ký nhà tuyển dụng. */
export interface CompanyInfoInput {
  companyName: string;
  phone: string;
  businessModel: "IN_HOUSE" | "AGENCY";
  companySize: string;
  industry: string;
  website: string;
  description: string;
  termsAccepted: boolean;
}

export interface RegisterRecruiterBody {
  fullName: string;
  email: string;
  password: string;
  company: CompanyInfoInput;
}

export interface RegisterResponse {
  email: string;
  message: string;
}

export interface MessageResponse {
  message: string;
}

/** Quy tắc mật khẩu giống backend: 8–100 ký tự, có chữ và số. */
export const PASSWORD_RULE = /^(?=.*[A-Za-z])(?=.*\d).{8,100}$/;
export const PASSWORD_HINT = "Ít nhất 8 ký tự, gồm cả chữ và số.";

export interface JobDto {
  id: number;
  title: string;
  company: string;
  companyId: number;
  location: string | null;
  city: string | null;
  workType: string | null;
  level: string | null;
  salaryText: string | null;
  minYears: number | null;
  status: string;
  hot: boolean;
  description: string | null;
  requirements: string | null;
  responsibilities: string | null;
  postedAt: string | null;
  requiredSkills: string[];
  preferredSkills: string[];
  salaryMin?: number | null;
  salaryMax?: number | null;
  currency?: string | null;
  headcount?: number | null;
  benefits?: string | null;
  deadline?: string | null;
  defaultInterviewQuestions?: number | null;
  lockReason?: string | null;
  lockNote?: string | null;
  lockedAt?: string | null;
  applicantsCount?: number;
  createdById?: number | null;
}

export interface CreateJobBody {
  title: string;
  description: string;
  location?: string;
  city?: string;
  workType?: string;
  level?: string;
  salaryText?: string;
  minYears?: number;
  hot?: boolean;
  status?: string;
  requiredSkills?: string[];
  preferredSkills?: string[];
  /** Mỗi dòng một yêu cầu. */
  requirements?: string;
  /** Mỗi dòng một trách nhiệm (giúp ghép hồ sơ chính xác hơn). */
  responsibilities?: string;
  salaryMin?: number | null;
  salaryMax?: number | null;
  currency?: string;
  headcount?: number | null;
  benefits?: string;
  deadline?: string | null;
  defaultInterviewQuestions?: number | null;
}

export interface ApplicationMatchDto {
  score: number;
  matchedSkills: string[];
  missingSkills: string[];
  explanation: string | null;
}

export interface ApplicationInterviewDto {
  sessionId: number;
  completedAt: string;
  questionCount: number;
  averageScore: number | null;
  topicScores?: Record<string, number>;
  questions?: {
    questionId: number;
    questionText: string;
    score: number;
    coveredPoints: string[];
    missingPoints: string[];
    comment: string | null;
  }[];
}

export interface ApplicationDto {
  id: number;
  jobId: number;
  jobTitle: string;
  companyName: string;
  candidateId: number;
  candidateName: string;
  cvDocumentId: number | null;
  status: string;
  coverLetter: string | null;
  appliedAt: string;
  matchScore?: number | null;
  interviewScore?: number | null;
  rankingScore?: number | null;
  interviewInvited?: boolean;
}

export interface ApplicationCvDetailDto {
  roleTitle: string;
  yearsExpLabel: string;
  email: string;
  phone: string;
  summary: string;
  experiences: { title: string; company: string | null; period: string; description: string }[];
  education: string;
  matchedSkills: string[];
  otherSkills: string[];
}

export interface ApplicationMatchDetailDto {
  overallPercent: number;
  breakdown: { label: string; percent: number }[];
  missingSkills: string[];
}

export interface ApplicationHistoryDto {
  id: number;
  fromStatus: string | null;
  toStatus: string;
  statusLabel: string;
  timestamp: string;
  actor: string;
  note: string | null;
}

export interface ApplicationDetailDto {
  id: number;
  jobId: number;
  jobTitle: string;
  companyName: string;
  candidateId: number;
  candidateName: string;
  cvDocumentId: number | null;
  cvFileName: string | null;
  hasCvFile: boolean;
  status: string;
  coverLetter: string | null;
  appliedAt: string;
  rating: number;
  internalNote: string | null;
  cv: ApplicationCvDetailDto;
  match: ApplicationMatchDetailDto | null;
  history: ApplicationHistoryDto[];
}

export interface SavedJobDto {
  id: number;
  jobId: number;
  title: string;
  company: string;
  logo: string;
  city: string;
  mode: string;
  level: string;
  salary: string;
  skills: string[];
  savedAt: string;
  deadline: string | null;
  status: "OPEN" | "CLOSED" | "EXPIRED";
  hot: boolean;
  match: number | null;
}

export interface CvFieldDto {
  field: string;
  values: string[];
}

/** Khung response chung của backend: {code, message, data}. */
export interface BaseResponse<T> {
  code: number;
  message: string;
  data?: T;
}

/**
 * Profile AI trích xuất từ CV (response của POST /api/cvs), cùng cấu trúc với
 * CandidateProfile của /api/v1/cv/analyze-pdf (nhánh hocnv/DO-06). Trường nào AI không đọc được thì null.
 */
export interface CandidateProfileDto {
  personal_info: {
    full_name: string | null;
    email: string | null;
    phone: string | null;
    github_url: string | null;
  } | null;
  objective: string | null;
  education: {
    school: string | null;
    major: string | null;
    location?: string | null;
    start_year: number | null;
    end_year: number | null;
    gpa: string | null;
  }[] | null;
  experience: {
    company: string | null;
    job_title: string | null;
    location?: string | null;
    start_date: string | null;
    end_date: string | null;
    description: string[] | null;
  }[] | null;
  personal_projects: {
    name: string | null;
    role: string | null;
    team_size: number | null;
    start_date: string | null;
    end_date: string | null;
    github_url: string | null;
    description: string[] | null;
    tech_stack: string[] | null;
  }[] | null;
  skills: string[] | null;
  certificates: string[] | null;
  honours: string[] | null;
  languages: { language: string | null; note: string | null }[] | null;
}

export interface CvDocumentDto {
  id: number;
  title: string;
  fileName: string | null;
  /** CV chính: dùng cho matching và gợi ý việc. */
  main: boolean;
  parsingStatus: string | null;
  analyzed: boolean;
  skills: string[];
  updatedAt: string;
  /** Đang gắn với đơn ứng tuyển chưa kết thúc: không xoá được. */
  inActiveApplication: boolean;
  templateId?: number | null;
  hasGeneratedPdf?: boolean;
}

export interface CvUploadDto {
  cvId: number;
  profile: CandidateProfileDto | null;
}

export interface CvFormDto {
  /** CV đang xem; null khi chưa có CV nào. */
  cvId: number | null;
  title: string | null;
  main: boolean;
  fileName: string | null;
  parsingStatus: string | null;
  analyzed: boolean;
  fields: CvFieldDto[];
  /** Hồ sơ theo cấu trúc CandidateProfile đã lưu; null khi chưa tải CV. */
  profile: CandidateProfileDto | null;
  templateId?: number | null;
  hasGeneratedPdf?: boolean;
  pdfError?: string | null;
}

// ── Mẫu CV (specs/011-cv-templates) ─────────────────────

export type CvTemplateType = "CONFIG" | "DOCX";
export type CvTemplateStatus = "ACTIVE" | "HIDDEN";

export interface CvTemplateConfig {
  layout: string;
  font: string;
  accent: string;
  background: string;
  header: string;
  heading: string;
  dates: string;
  density: string;
  margin: string;
  sections: string[];
}

export interface CvTemplateOptionItem {
  value: string;
  label: string;
}

export interface CvTemplatePlaceholderItem {
  tag: string;
  description: string;
  scope: string;
}

export interface CvTemplateOptionsDto {
  layouts: CvTemplateOptionItem[];
  fonts: CvTemplateOptionItem[];
  accents: CvTemplateOptionItem[];
  backgrounds: CvTemplateOptionItem[];
  headers: CvTemplateOptionItem[];
  headings: CvTemplateOptionItem[];
  dates: CvTemplateOptionItem[];
  densities: CvTemplateOptionItem[];
  margins: CvTemplateOptionItem[];
  sections: CvTemplateOptionItem[];
  docxPlaceholders: CvTemplatePlaceholderItem[];
}

export interface AdminCvTemplateDto {
  id: number;
  name: string;
  type: CvTemplateType;
  status: CvTemplateStatus;
  isDefault: boolean;
  config?: CvTemplateConfig | null;
  usedCount: number;
  thumbnailUrl?: string | null;
  hasPreviewPdf?: boolean;
  updatedAt: string;
}

export interface CandidateCvTemplateDto {
  id: number;
  name: string;
  type: CvTemplateType;
  isDefault: boolean;
  config?: CvTemplateConfig | null;
  thumbnailUrl?: string | null;
}

function docxForm(file: File, name?: string): FormData {
  const fd = new FormData();
  if (name != null) fd.append("name", name);
  fd.append("file", file);
  return fd;
}

export const cvTemplatesApi = {
  listActive: () => apiData<CandidateCvTemplateDto[]>("/cv-templates"),
  adminList: () => apiData<AdminCvTemplateDto[]>("/admin/cv-templates"),
  adminOptions: () => apiData<CvTemplateOptionsDto>("/admin/cv-templates/options"),
  downloadDocxSample: async () => {
    const headers = new Headers();
    const token = getToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
    const res = await fetch(`${API_BASE}/admin/cv-templates/docx-sample`, { headers });
    if (!res.ok) {
      throw await parseError(res);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "harvard-cv-template.docx";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
  adminCreateConfig: (body: { name: string; config: CvTemplateConfig }) =>
    apiData<AdminCvTemplateDto>("/admin/cv-templates", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  adminUpdateConfig: (id: number, body: { name: string; config: CvTemplateConfig }) =>
    apiData<AdminCvTemplateDto>(`/admin/cv-templates/${id}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  adminUploadDocx: (name: string, file: File) =>
    apiData<AdminCvTemplateDto>("/admin/cv-templates/docx", {
      method: "POST",
      body: docxForm(file, name),
    }),
  adminReplaceDocx: (id: number, file: File) =>
    apiData<AdminCvTemplateDto>(`/admin/cv-templates/${id}/docx`, {
      method: "PUT",
      body: docxForm(file),
    }),
  adminSetStatus: (id: number, status: CvTemplateStatus) =>
    apiData<AdminCvTemplateDto>(`/admin/cv-templates/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  adminSetDefault: (id: number) =>
    apiData<AdminCvTemplateDto>(`/admin/cv-templates/${id}/default`, {
      method: "POST",
    }),
  adminDelete: (id: number) => api<void>(`/admin/cv-templates/${id}`, { method: "DELETE" }),
  adminPreviewConfig: (config: CvTemplateConfig, signal?: AbortSignal): Promise<string> =>
    apiText("/admin/cv-templates/preview", {
      method: "POST",
      body: JSON.stringify(config),
      signal,
    }),
  adminPreviewPdf: (id: number): Promise<FileLinkDto> =>
    apiData<FileLinkDto>(`/admin/cv-templates/${id}/preview-pdf`),
};

export interface MatchDto {
  id: number;
  jobId: number;
  jobTitle: string;
  companyName: string;
  candidateId: number;
  candidateName: string;
  overallScore: number;
  semanticSimilarity: number | null;
  tfidfSimilarity: number | null;
  skillOverlap: number | null;
  matchedSkills: string[];
  missingSkills: string[];
  reasons: string[];
  modelVersion: string | null;
  rankPosition: number | null;
  createdAt: string;
  /** cvmatch: high | mid | low; null với engine cũ. */
  band?: MatchBand | null;
  capApplied?: boolean | null;
  engine?: string;
  hasExplanation?: boolean;
  partialSkills?: string[];
  /** yêu cầu bắt buộc khiến hồ sơ bị xếp sau. */
  blockedBy?: string[];
}

export type MatchBand = "high" | "mid" | "low";

export interface ExplanationDto {
  matchId: number;
  audience: "hr" | "candidate";
  band: MatchBand | null;
  bandLabel: string | null;
  /** null với ứng viên (giải thích hướng ứng viên không hiện điểm). */
  score: number | null;
  capApplied: boolean | null;
  /** Bản văn bản thô (có mã tiêu chí, mã dòng CV): dùng khi không có `criteria`. */
  text: string;
  sections: Record<string, unknown> | null;
  /** Từng yêu cầu của JD và bằng chứng trích từ CV (null với kết quả cũ). */
  criteria?: ExplainCriterion[] | null;
  /** Yếu tố đẩy điểm lên / kéo xuống (chỉ HR). */
  contributions?: { pos: ExplainContribution[]; neg: ExplainContribution[] } | null;
}

export type CriterionState = "met" | "partial" | "not_met" | "unknown";

export interface ExplainEvidence {
  span_id: string;
  quote: string;
  /** Khoảng ký tự [đầu, cuối) trong `quote` khớp với yêu cầu. */
  highlight?: [number, number][];
  uncovered_jd_terms?: string[];
  job?: { idx: number; title: string | null; kind?: string; relevance: number | null };
}

export interface ExplainCriterion {
  criterion_id: string;
  text: string;
  type: string;
  required: boolean;
  critical: boolean;
  status: CriterionState;
  value: Record<string, unknown>;
  evidence: ExplainEvidence[];
  uncovered_jd_terms?: string[];
}

export interface ExplainContribution {
  feature: string;
  criterion_ids: string[];
}

export interface QuestionDto {
  id: number;
  topic: string | null;
  difficulty: string | null;
  skill: string | null;
  questionText: string;
  referenceAnswer: string | null;
  rubricLabels: string[];
}

export interface SessionDto {
  id: number;
  status: string;
  currentIndex: number;
  jobId: number | null;
  applicationId: number | null;
  jobTitle: string | null;
  questions: {
    questionId: number;
    sortOrder: number;
    topic: string | null;
    difficulty: string | null;
    questionText: string;
  }[];
  createdAt: string;
}

export interface CriterionResultDto {
  key: string; label: string; status: string; credit: number;
  points: number; max_points: number; semantic_f1: number | null; feedback: string;
}
export interface SessionSummaryDto {
  sessionId: number; status: string; totalQuestions: number;
  answeredQuestions: number; averageScore: number | null; evaluations: EvaluationDto[];
}
export interface QueuedEvaluationDto {
  status: string;
  evaluation: EvaluationDto | null;
}

export interface EvaluationDto {
  responseId: number;
  questionId: number;
  predictedScore: number;
  scoreScale: string;
  coveredPoints: string[];
  missingPoints: string[];
  comment: string | null;
  evaluationMethod: string;
  modelVersion: string | null;
  scoringMode: string | null;
  bertscorePrecision: number | null;
  bertscoreRecall: number | null;
  bertscoreF1: number | null;
  coverageScore: number | null;
  criterionResults: CriterionResultDto[];
}

export interface ExpiringJobDto {
  id: number;
  title: string;
  deadline: string;
  applicantsCount: number;
}

export interface RecruiterStatsDto {
  openJobsCount: number;
  applicationsCount: number;
  questionsCount: number;
  draftJobsCount?: number;
  newApplicationsCount?: number;
  previousPeriodApplicationsCount?: number;
  pendingApplicationsCount?: number;
  completedInterviewsCount?: number;
  averageInterviewScore?: number | null;
  funnel?: Record<string, number>;
  expiringJobs?: ExpiringJobDto[];
}

// ── Quản trị (specs/012) ───────────────────────────

export interface PageDto<T> {
  content: T[];
  pageNumber: number;
  pageSize: number;
  totalElements: number;
  totalPages: number;
  last: boolean;
}

export interface AdminUserDto {
  id: number;
  fullName: string;
  email: string;
  accountType: AccountType;
  /** Tên các vai trò đang gán. */
  roles: string[];
  status: "ACTIVE" | "INACTIVE" | "BANNED";
  emailVerified: boolean;
  lockedReason: string | null;
  lockedAt: string | null;
  createdAt: string;
}

// ── Phân quyền (specs/012) ──────────────────────────────

export type ActionCode = "VIEW" | "EDIT" | "DELETE";

export interface ActionDto { code: ActionCode; name: string }

export interface ScreenDto {
  id: number;
  code: string;
  name: string;
  portal: AccountType;
  builtIn: boolean;
  active: boolean;
  sortOrder: number;
  actions: ActionCode[];
  routes: { path: string; action: ActionCode }[];
}
export type ScreenInput = Omit<ScreenDto, "id" | "portal" | "builtIn">;

export interface MenuDto {
  id: number;
  code: string;
  name: string;
  parentId: number | null;
  portal: AccountType;
  position: "HEADER" | "SIDEBAR";
  icon: string | null;
  sortOrder: number;
  visible: boolean;
  screenId: number | null;
  screenCode: string | null;
  linkPath: string | null;
  path: string | null;
}
export type MenuInput = Pick<MenuDto, "code" | "name" | "parentId" | "portal" | "icon" | "sortOrder" | "visible" | "screenId" | "linkPath">;

export interface RbacRoleDto {
  id: number;
  code: string;
  name: string;
  description: string | null;
  scope: "DEFAULT" | "SYSTEM" | "COMPANY";
  portal: AccountType;
  status: "ACTIVE" | "HIDDEN";
  userCount: number;
  /** false: SUPER_ADMIN (site hệ thống) hoặc vai trò dùng chung (site công ty). */
  deletable: boolean;
}
export interface UserRolesDto { roles: RbacRoleDto[]; assignedIds: number[] }

export interface MatrixRow { screenId: number; actions: ActionCode[] }
export type RoleInput = Pick<RbacRoleDto, "code" | "name" | "description" | "status"> & { rows: MatrixRow[] };
export interface MatrixDto { role: RbacRoleDto | null; menus: MenuDto[]; screens: ScreenDto[]; rows: MatrixRow[] }

const RBAC = "/admin/rbac";
function crud<T, I>(path: string) {
  return {
    list: () => apiData<T[]>(path),
    create: (input: I) => apiData<T>(path, { method: "POST", body: JSON.stringify(input) }),
    update: (id: number, input: I) => apiData<T>(`${path}/${id}`, { method: "PUT", body: JSON.stringify(input) }),
    remove: (id: number) => apiData<void>(`${path}/${id}`, { method: "DELETE" }),
  };
}

export const rbacApi = {
  actions: () => apiData<ActionDto[]>(`${RBAC}/actions`),
  screens: crud<ScreenDto, ScreenInput>(`${RBAC}/screens`),
  menus: crud<MenuDto, MenuInput>(`${RBAC}/menus`),
  roles: crud<RbacRoleDto, RoleInput>(`${RBAC}/roles`),
  matrix: (roleId: number) => apiData<MatrixDto>(`${RBAC}/roles/${roleId}/matrix`),
  /** Khung ma trận trống để tạo vai trò hệ thống. */
  matrixTemplate: () => apiData<MatrixDto>(`${RBAC}/roles/matrix-template`),
  /** Menu của người đang đăng nhập, đã lọc theo quyền. */
  myMenus: () => apiData<MenuDto[]>("/account/menus"),
};

const COMPANY_ROLES = "/company/roles";
/** Vai trò của công ty mình; vai trò dùng chung chỉ xem. */
export const companyRoleApi = {
  ...crud<RbacRoleDto, RoleInput>(COMPANY_ROLES),
  matrix: (roleId: number) => apiData<MatrixDto>(`${COMPANY_ROLES}/${roleId}/matrix`),
  matrixTemplate: () => apiData<MatrixDto>(`${COMPANY_ROLES}/matrix-template`),
};

export interface RoleRefDto { id: number; code: string; name: string }
export interface MemberDto {
  id: number;
  fullName: string;
  email: string;
  status: "ACTIVE" | "INACTIVE" | "BANNED";
  admin: boolean;
  self: boolean;
  roles: RoleRefDto[];
}
export type InvitationStatus = "PENDING" | "EXPIRED" | "ACCEPTED" | "DECLINED" | "REVOKED";
export interface InvitationDto {
  id: number;
  companyName: string;
  email: string;
  status: InvitationStatus;
  invitedByName: string;
  createdAt: string;
  expiresAt: string;
  roles: RoleRefDto[];
}
export interface InvitationInfoDto { companyName: string; email: string; expiresAt: string; hasAccount: boolean }

export const companyMemberApi = {
  list: () => apiData<MemberDto[]>("/company/members"),
  roles: (userId: number) => apiData<UserRolesDto>(`/company/members/${userId}/roles`),
  assignRoles: (userId: number, roleIds: number[]) =>
    apiData<UserRolesDto>(`/company/members/${userId}/roles`, { method: "PUT", body: JSON.stringify({ roleIds }) }),
  remove: (userId: number) => apiData<void>(`/company/members/${userId}`, { method: "DELETE" }),
  invitations: () => apiData<InvitationDto[]>("/company/invitations"),
  invite: (email: string, roleIds: number[]) =>
    apiData<InvitationDto>("/company/invitations", { method: "POST", body: JSON.stringify({ email, roleIds }) }),
  resend: (id: number) => apiData<InvitationDto>(`/company/invitations/${id}/resend`, { method: "POST" }),
  revoke: (id: number) => apiData<void>(`/company/invitations/${id}`, { method: "DELETE" }),
};

/** Phía người được mời. */
export const invitationApi = {
  byToken: (token: string) => apiData<InvitationInfoDto>(`/invitations/token/${encodeURIComponent(token)}`),
  mine: () => apiData<InvitationDto[]>("/invitations/mine"),
  accept: (id: number) => apiData<AuthResponse>(`/invitations/${id}/accept`, { method: "POST" }),
  decline: (id: number) => apiData<void>(`/invitations/${id}/decline`, { method: "POST" }),
};

export const adminApi = {
  users: (params: { q?: string; status?: string; page?: number; size?: number }) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.status) qs.set("status", params.status);
    qs.set("page", String(params.page ?? 0));
    qs.set("size", String(params.size ?? 20));
    return apiData<PageDto<AdminUserDto>>(`/admin/users?${qs.toString()}`);
  },
  lock: (id: number, reason: string) =>
    apiData<AdminUserDto>(`/admin/users/${id}/lock`, { method: "PATCH", body: JSON.stringify({ reason }) }),
  unlock: (id: number) => apiData<AdminUserDto>(`/admin/users/${id}/unlock`, { method: "PATCH" }),
  /** Thêm quản trị viên nền tảng; chỉ SUPER_ADMIN. */
  createAdmin: (fullName: string, email: string) =>
    apiData<AdminUserDto>("/admin/users/admins", { method: "POST", body: JSON.stringify({ fullName, email }) }),
  /** Gửi liên kết đặt lại mật khẩu tới email người dùng. */
  resetPassword: (id: number) => apiData<void>(`/admin/users/${id}/reset-password`, { method: "POST" }),
  userRoles: (id: number) => apiData<UserRolesDto>(`/admin/users/${id}/roles`),
  assignRoles: (id: number, roleIds: number[]) =>
    apiData<UserRolesDto>(`/admin/users/${id}/roles`, { method: "PUT", body: JSON.stringify({ roleIds }) }),
};
