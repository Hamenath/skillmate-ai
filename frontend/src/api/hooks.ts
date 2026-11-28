import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type {
  GapHistoryPoint,
  GapSnapshot,
  Interview,
  InterviewReport,
  JobAccepted,
  JobMatch,
  Paginated,
  Profile,
  ProgressSummary,
  ResumeDetail,
  ResumeSummary,
  RoadmapItem,
  Roadmap,
  RoleDetail,
  RoleSummary,
} from "./types";

export const qk = {
  profile: ["profile"] as const,
  roles: ["roles"] as const,
  role: (slug: string) => ["roles", slug] as const,
  resumes: ["resumes"] as const,
  resume: (id: string) => ["resumes", id] as const,
  gapLatest: ["gaps", "latest"] as const,
  gapHistory: ["gaps", "history"] as const,
  roadmap: ["roadmap", "latest"] as const,
  progress: ["progress"] as const,
  interviews: ["interviews"] as const,
  interview: (id: string) => ["interviews", id] as const,
  report: (id: string) => ["interviews", id, "report"] as const,
  jobs: (city: string) => ["jobs", "matches", city] as const,
};

/** 404 means "nothing yet" for latest-style resources: return null instead of an error state. */
async function orNull<T>(p: Promise<T>): Promise<T | null> {
  try {
    return await p;
  } catch (e) {
    if ((e as { status?: number }).status === 404) return null;
    throw e;
  }
}

export const useProfile = () => useQuery({ queryKey: qk.profile, queryFn: () => api<Profile>("/profile") });
export const useRoles = () =>
  useQuery({ queryKey: qk.roles, queryFn: () => api<RoleSummary[]>("/roles"), staleTime: 60 * 60 * 1000 });
export const useRole = (slug: string | null | undefined) =>
  useQuery({ queryKey: qk.role(slug ?? ""), queryFn: () => api<RoleDetail>(`/roles/${slug}`), enabled: !!slug });

export const useResumes = () =>
  useQuery({ queryKey: qk.resumes, queryFn: () => api<Paginated<ResumeSummary>>("/resumes?limit=10") });
export const useResume = (id: string | null | undefined) =>
  useQuery({ queryKey: qk.resume(id ?? ""), queryFn: () => api<ResumeDetail>(`/resumes/${id}`), enabled: !!id });

export const useLatestGap = () => useQuery({ queryKey: qk.gapLatest, queryFn: () => orNull(api<GapSnapshot>("/gaps/latest")) });
export const useGapHistory = () =>
  useQuery({ queryKey: qk.gapHistory, queryFn: () => api<Paginated<GapHistoryPoint>>("/gaps/history?limit=50") });
export const useLatestRoadmap = () => useQuery({ queryKey: qk.roadmap, queryFn: () => orNull(api<Roadmap>("/roadmaps/latest")) });
export const useProgress = () => useQuery({ queryKey: qk.progress, queryFn: () => api<ProgressSummary>("/progress/summary") });

export const useInterviews = () =>
  useQuery({ queryKey: qk.interviews, queryFn: () => api<Paginated<Interview>>("/interviews?limit=10") });
export const useInterview = (id: string | null) =>
  useQuery({ queryKey: qk.interview(id ?? ""), queryFn: () => api<Interview>(`/interviews/${id}`), enabled: !!id });
export const useInterviewReport = (id: string | null, enabled: boolean) =>
  useQuery({ queryKey: qk.report(id ?? ""), queryFn: () => api<InterviewReport>(`/interviews/${id}/report`), enabled: !!id && enabled });

export const useJobMatches = (city: string) =>
  useQuery({
    queryKey: qk.jobs(city),
    queryFn: () => orNull(api<Paginated<JobMatch>>(`/jobs/matches?limit=30${city ? `&city=${encodeURIComponent(city)}` : ""}`)),
    placeholderData: keepPreviousData,
  });

export function useSaveProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<Profile> & { target_role_slug?: string | null }) => api<Profile>("/profile", { method: "PUT", body }),
    onSuccess: (p) => qc.setQueryData(qk.profile, p),
  });
}

export const useUploadResume = () =>
  useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api<JobAccepted>("/resumes", { method: "POST", formData: fd });
    },
  });

export const useAnalyzeGaps = () =>
  useMutation({ mutationFn: (role_slug: string) => api<JobAccepted>("/gaps/analyze", { method: "POST", body: { role_slug } }) });

export const useCreateRoadmap = () =>
  useMutation({
    mutationFn: (body: { role_slug: string; weeks: number; hours_per_week: number }) =>
      api<JobAccepted>("/roadmaps", { method: "POST", body }),
  });

export function useToggleItem() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, completed }: { id: number; completed: boolean }) =>
      api<{ id: number; completed: boolean }>(`/roadmap-items/${id}`, { method: "PATCH", body: { completed } }),
    onMutate: async ({ id, completed }) => {
      await qc.cancelQueries({ queryKey: qk.roadmap });
      const prev = qc.getQueryData<Roadmap | null>(qk.roadmap);
      if (prev) {
        const flip = (it: RoadmapItem) => (it.id === id ? { ...it, completed } : it);
        qc.setQueryData<Roadmap>(qk.roadmap, {
          ...prev,
          weeks: prev.weeks.map((w) => ({ ...w, items: w.items.map(flip), mini_project: w.mini_project && flip(w.mini_project) })),
        });
      }
      return { prev };
    },
    onError: (_e, _v, ctx) => ctx?.prev !== undefined && qc.setQueryData(qk.roadmap, ctx.prev),
    onSettled: () => {
      qc.invalidateQueries({ queryKey: qk.roadmap });
      qc.invalidateQueries({ queryKey: qk.progress });
    },
  });
}

export const useStartInterview = () =>
  useMutation({ mutationFn: (role_slug: string) => api<Interview>("/interviews", { method: "POST", body: { role_slug } }) });
export const useAnswer = () =>
  useMutation({
    mutationFn: ({ id, answer }: { id: string; answer: string }) =>
      api<JobAccepted>(`/interviews/${id}/answer`, { method: "POST", body: { answer } }),
  });
