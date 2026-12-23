import type { Job, MatchResult } from "../types";

export function jobById(jobs: Job[], id: string): Job | undefined {
  return jobs.find((j) => j.id === id);
}

export function matchForJob(
  results: MatchResult[],
  jobId: string
): MatchResult | undefined {
  return results.find((m) => m.jobId === jobId);
}
