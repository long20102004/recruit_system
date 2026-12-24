import type { MatchBand } from "../api/client";

export type UserRole = "candidate" | "recruiter";

export type HeaderMode = "public" | "candidate" | "recruiter";

export type NavKey =
  | "jobs"
  | "login"
  | "home"
  | "candidates"
  | "matching"
  | "interview"
  | "interviews"
  | "cv"
  | "profile"
  | "applications"
  | "companies"
  | "notifications";

export interface NavLink {
  href: string;
  key: NavKey;
  label: string;
}

export interface Job {
  id: string;
  title: string;
  company: string;
  location: string;
  city: string;
  workType: string;
  level: string;
  salary: string;
  postedAgo: string;
  distanceKm: number | null;
  hot: boolean;
  nearYou: boolean;
  logo: string;
  logoColor: string;
  requiredSkills: string[];
  preferredSkills: string[];
  minYears: number;
  description: string;
  requirements: string;
  responsibilities: string;
  /** Còn nhận hồ sơ: đang đăng và chưa quá hạn nộp. */
  open: boolean;
}

export interface MatchResult {
  jobId: string;
  rank: number;
  score: number;
  semanticSimilarity: number;
  tfidfSimilarity: number;
  skillOverlap: number;
  matchedSkills: string[];
  missingSkills: string[];
  reasons: string[];
  modelVersion: string;
  /** id kết quả ở server (để lấy giải thích). */
  id?: number;
  band?: "high" | "mid" | "low" | null;
  capApplied?: boolean | null;
  partialSkills?: string[];
  blockedBy?: string[];
  hasExplanation?: boolean;
}

export interface Candidate {
  id: string;
  name: string;
  email: string;
  title: string;
  yearsExp: number;
  city: string;
}

export interface ExtractedCv {
  status: string;
  confidence: number;
  sourceFile: string;
  contact: {
    fullName: string;
    email: string;
    phone: string;
    location: string;
  };
  summary: string;
  education: { school: string; degree: string; period: string }[];
  experience: {
    title: string;
    organization: string;
    period: string;
    bullets: string[];
  }[];
  projects: { name: string; description: string; skills: string[] }[];
  skills: string[];
  languages: string[];
  certificates: string[];
  missingFields: string[];
}

export interface InterviewQuestion {
  id: string;
  topic: string;
  difficulty: string;
  skill: string;
  question: string;
  referenceAnswer: string;
  rubric: string[];
}

export interface InterviewEvaluation {
  scoringMode?: string | null;
  coverageScore?: number | null;
  criterionResults?: {key: string; label: string; status: string; points: number; max_points: number; feedback: string}[];
  bertPrecision: number;
  bertRecall: number;
  bertF1: number;
  predictedScore: number;
  scoreScale: string;
  coveredPoints: string[];
  missingPoints: string[];
  comment: string;
  modelVersion: string;
}

export interface InterviewSession {
  id: string;
  status: string;
  jobTitle: string;
  currentIndex: number;
  responses: {
    questionId: string;
    answer: string;
    evaluation: InterviewEvaluation;
  }[];
}

export interface ButtonVariant {
  variant?: "primary" | "accent" | "ghost" | "soft";
  size?: "sm" | "md";
  block?: boolean;
}

export type ChipTone = "default" | "ok" | "warn" | "hot" | "near" | "accent" | "brand";

export type CvImportItemStatus = "QUEUED" | "EXTRACTING" | "READY" | "FAILED" | "DELETING";
export type CvImportErrorCode =
  | "NOT_PDF" | "TOO_LARGE" | "TOO_MANY_PAGES" | "NO_TEXT" | "TOO_LONG"
  | "AI_BUSY" | "AI_ERROR" | "STORAGE_ERROR";
export type CvImportRunStatus = "RUNNING" | "DONE" | "PARTIAL" | "FAILED";

export interface CvImportRunDto {
  id: number;
  status: CvImportRunStatus;
  totalJobs: number;
  doneJobs: number;
  skippedItems: number;
  startedAt: string;
  finishedAt: string | null;
}

export interface CvImportBatchDto {
  id: number;
  name: string;
  createdById: number;
  createdByName: string | null;
  createdAt: string;
  itemCount: number;
  readyCount: number;
  failedCount: number;
  processingCount: number;
  unmatchedReadyCount: number;
  latestRun: CvImportRunDto | null;
}

export interface CvImportItemDto {
  id: number;
  batchId: number;
  fileName: string;
  fileSize: number;
  status: CvImportItemStatus;
  errorCode: CvImportErrorCode | null;
  attempts: number;
  fullName: string | null;
  email: string | null;
  phone: string | null;
  createdAt: string;
  expiresAt: string;
  inLatestRun: boolean;
  duplicateOfBatchId: number | null;
  duplicateOfBatchName: string | null;
}

export interface CvImportBatchDetailDto extends CvImportBatchDto {
  items: CvImportItemDto[];
}

export interface CvImportJobSummaryDto {
  jobId: number;
  jobTitle: string;
  high: number;
  mid: number;
  low: number;
  total: number;
  stale: boolean;
}

export interface CvImportMatchDto {
  id: number;
  itemId: number;
  fileName: string;
  fullName: string | null;
  jobId: number;
  jobTitle: string;
  score: number;
  band: MatchBand;
  capApplied: boolean;
  met: string[];
  partial: string[];
  missing: string[];
  stale: boolean;
}
