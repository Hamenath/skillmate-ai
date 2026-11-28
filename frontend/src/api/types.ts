export interface User { id: string; name: string; email: string; plan: "free" | "pro"; created_at: string }
export interface TokenResponse { access_token: string; token_type: string; expires_in: number; user: User }
export interface ApiErrorBody { error: { code: string; message: string; details?: unknown } }
export interface Paginated<T> { items: T[]; total: number; limit: number; offset: number }

export interface Profile {
  education: string | null;
  experience_level: "fresher" | "junior" | "mid";
  target_role_id: number | null;
  target_role_slug: string | null;
  preferred_cities: string[];
  updated_at: string | null;
  onboarded: boolean;
  llm_provider: "mock" | "gemini" | "openai";
  llm_calls_today: number;
  llm_daily_quota: number;
}

export interface RoleSummary { id: number; slug: string; title: string; description: string }
export interface RoleSkill { slug: string; name: string; category: string; weight: number; resources: Resource[] }
export interface RoleDetail extends RoleSummary {
  required_skills: RoleSkill[];
  prerequisites: Record<string, string[]>;
  mini_projects: string[];
  question_count: number;
}
export interface Resource { title: string; url: string; type?: string }

export type JobState = "queued" | "processing" | "done" | "failed";
export interface JobAccepted { job_id: string; status: JobState; resource_type?: string | null; resource_id?: string | null }
export interface JobStatus {
  job_id: string; kind: string; status: JobState; resource_type: string | null; resource_id: string | null;
  error: string | null; created_at: string; updated_at: string;
}

export interface RubricItem { label: string; score: number; max: number; missing?: string[]; examples?: string[]; words?: number }
export interface ResumeFix { area: string; issue: string; suggestion: string; priority: "high" | "medium" | "low" }
export interface ResumeSkill { raw: string; slug: string | null; name: string; method: string; level: number; needs_review: boolean; category: string }
export interface ResumeSummary { id: string; original_filename: string; size_bytes: number; status: JobState; score: number | null; error: string | null; created_at: string }
export interface ParsedResume {
  name: string; email: string; phone: string; summary: string; skills: string[];
  education: { institution: string; degree: string; field: string; year: string }[];
  experience: { company: string; title: string; start: string; end: string; bullets: string[] }[];
  projects: { name: string; description: string; technologies: string[] }[];
  certifications: string[]; links: string[];
}
export interface ResumeDetail extends ResumeSummary {
  parsed_json: ParsedResume | null;
  feedback_json: { rubric: Record<string, RubricItem>; summary: string; strengths: string[]; fixes: ResumeFix[]; skills: ResumeSkill[] } | null;
}

export interface GapSkill { slug: string; name: string; category: string; weight: number; level: number; coverage: number }
export interface GapSnapshot {
  id: string; role_id: number; role_slug: string | null; role_title: string | null; readiness: number;
  matched: GapSkill[]; weak: GapSkill[]; missing: GapSkill[]; by_category: Record<string, number>; created_at: string;
}
export interface GapHistoryPoint { id: string; role_id: number; readiness: number; matched: number; weak: number; missing: number; created_at: string }

export interface RoadmapItem {
  id: number; topic: string; skill_slug: string | null; resource_title: string | null; resource_url: string | null;
  mini_project: string | null; completed: boolean; completed_at: string | null; resources?: Resource[];
}
export interface RoadmapWeek { week: number; theme: string; kind: "learn" | "practice"; items: RoadmapItem[]; mini_project: RoadmapItem | null }
export interface Roadmap {
  id: string; role_id: number; status: JobState; error: string | null; weeks_per_plan: number; hours_per_week: number;
  created_at: string; weeks: RoadmapWeek[]; completion: { done: number; total: number; percent: number };
}

export interface ProgressSummary {
  readiness: number | null; readiness_change: number;
  readiness_trend: { date: string; readiness: number; role_id: number }[];
  streak: { current: number; longest: number; active_today: boolean };
  completion: { done: number; total: number; percent: number };
  next_items: { id: number; week: number; topic: string; skill_slug: string | null; resource_url: string | null }[];
  activity_14d: { date: string; items_completed: number; minutes: number }[];
  total_minutes: number;
  last_interview: { id: string; overall: number | null; completed_at: string | null } | null;
  roadmap_id: string | null;
}

export interface TurnScore { correctness: number; depth: number; clarity: number; average: number }
export interface InterviewTurn { idx: number; question: string; kind: "bank" | "followup"; answer: string | null; score: TurnScore | null; feedback: string | null }
export interface Interview {
  id: string; role_id: number; status: "active" | "scoring" | "completed"; total_questions: number; created_at: string;
  completed_at: string | null; current_question: { idx: number; question: string; kind: string } | null;
  turns: InterviewTurn[]; overall: number | null;
}
export interface InterviewReport {
  interview_id: string; overall: number; dimensions: Record<"correctness" | "depth" | "clarity", number>; questions: number;
  summary: string; strengths: string[]; weaknesses: string[]; study_plan: { topic: string; why: string; action: string }[];
  turns: InterviewTurn[];
}

export interface Job {
  id: number; title: string; company: string; location: string; experience_level: string; description: string;
  skills: string[]; url: string | null; is_sample: boolean;
}
export interface JobMatch {
  job: Job; similarity: number; score: number; fit_percent: number; city_match: boolean; experience_match: boolean;
  matched_skills: string[]; missing_skills: string[];
}
