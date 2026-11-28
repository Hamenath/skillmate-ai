import { z } from "zod";

export const MAX_RESUME_MB = 5;

export const loginSchema = z.object({
  email: z.string().trim().min(1, "Email is required").email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
});
export type LoginValues = z.infer<typeof loginSchema>;

export const registerSchema = z
  .object({
    name: z.string().trim().min(1, "Name is required").max(120, "Name is too long"),
    email: z.string().trim().min(1, "Email is required").email("Enter a valid email"),
    password: z
      .string()
      .min(8, "Use at least 8 characters")
      .max(72, "Use at most 72 characters")
      .refine((v) => /[A-Za-z]/.test(v) && /\d/.test(v), "Include at least one letter and one number"),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { message: "Passwords do not match", path: ["confirm"] });
export type RegisterValues = z.infer<typeof registerSchema>;

export const educationSchema = z.object({
  education: z.string().trim().min(2, "Tell us your degree or course").max(300),
  experience_level: z.enum(["fresher", "junior", "mid"], { message: "Choose your experience level" }),
});
export const roleStepSchema = z.object({ target_role_slug: z.string().min(1, "Pick a target role") });
export const citiesSchema = z.object({
  preferred_cities: z.array(z.string().trim().min(1)).min(1, "Pick at least one city").max(5, "Pick at most 5 cities"),
});

export const roadmapSchema = z.object({
  weeks: z.coerce.number().int("Whole weeks only").min(1, "At least 1 week").max(24, "At most 24 weeks"),
  hours_per_week: z.coerce.number().int("Whole hours only").min(1, "At least 1 hour").max(60, "At most 60 hours"),
});
export type RoadmapValues = z.output<typeof roadmapSchema>;
export type RoadmapInput = z.input<typeof roadmapSchema>;

export const answerSchema = z.object({
  answer: z.string().trim().min(1, "Write an answer before submitting").max(5000, "Keep it under 5000 characters"),
});

export const resumeFileSchema = z
  .instanceof(File, { message: "Choose a PDF file" })
  .refine((f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf"), "Only PDF files are accepted")
  .refine((f) => f.size > 0, "The file is empty")
  .refine((f) => f.size <= MAX_RESUME_MB * 1024 * 1024, `The file must be ${MAX_RESUME_MB} MB or smaller`);

export function firstError(result: { success: boolean; error?: { issues: { message: string }[] } }): string | null {
  return result.success ? null : (result.error?.issues[0]?.message ?? "Invalid value");
}
