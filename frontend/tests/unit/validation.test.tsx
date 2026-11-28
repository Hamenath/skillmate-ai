import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import RegisterPage from "@/features/auth/RegisterPage";
import {
  answerSchema,
  citiesSchema,
  educationSchema,
  firstError,
  loginSchema,
  registerSchema,
  resumeFileSchema,
  roadmapSchema,
} from "@/lib/validation";

describe("zod schemas", () => {
  it("validates login", () => {
    expect(loginSchema.safeParse({ email: "a@b.co", password: "x" }).success).toBe(true);
    expect(firstError(loginSchema.safeParse({ email: "nope", password: "x" }))).toBe("Enter a valid email");
    expect(firstError(loginSchema.safeParse({ email: "a@b.co", password: "" }))).toBe("Password is required");
  });

  it("validates registration rules", () => {
    const ok = { name: "Asha", email: "asha@example.com", password: "abcd1234", confirm: "abcd1234" };
    expect(registerSchema.safeParse(ok).success).toBe(true);
    expect(firstError(registerSchema.safeParse({ ...ok, password: "short1", confirm: "short1" }))).toBe("Use at least 8 characters");
    expect(firstError(registerSchema.safeParse({ ...ok, password: "abcdefgh", confirm: "abcdefgh" }))).toMatch(/letter and one number/);
    const mismatch = registerSchema.safeParse({ ...ok, confirm: "different1" });
    expect(mismatch.success).toBe(false);
    expect(mismatch.error?.issues[0].path).toEqual(["confirm"]);
  });

  it("validates onboarding steps", () => {
    expect(educationSchema.safeParse({ education: "B.Tech", experience_level: "fresher" }).success).toBe(true);
    expect(educationSchema.safeParse({ education: "B", experience_level: "fresher" }).success).toBe(false);
    expect(educationSchema.safeParse({ education: "BCA", experience_level: "wizard" }).success).toBe(false);
    expect(firstError(citiesSchema.safeParse({ preferred_cities: [] }))).toBe("Pick at least one city");
    expect(citiesSchema.safeParse({ preferred_cities: ["a", "b", "c", "d", "e", "f"] }).success).toBe(false);
  });

  it("coerces and bounds roadmap inputs", () => {
    expect(roadmapSchema.parse({ weeks: "8", hours_per_week: "6" })).toEqual({ weeks: 8, hours_per_week: 6 });
    expect(firstError(roadmapSchema.safeParse({ weeks: 0, hours_per_week: 5 }))).toBe("At least 1 week");
    expect(firstError(roadmapSchema.safeParse({ weeks: 25, hours_per_week: 5 }))).toBe("At most 24 weeks");
    expect(firstError(roadmapSchema.safeParse({ weeks: 2.5, hours_per_week: 5 }))).toBe("Whole weeks only");
  });

  it("validates answers and resume files", () => {
    expect(answerSchema.safeParse({ answer: "   " }).success).toBe(false);
    expect(answerSchema.safeParse({ answer: "x".repeat(5001) }).success).toBe(false);
    const pdf = new File(["%PDF-1.4"], "cv.pdf", { type: "application/pdf" });
    expect(resumeFileSchema.safeParse(pdf).success).toBe(true);
    const txt = new File(["hello"], "cv.txt", { type: "text/plain" });
    expect(firstError(resumeFileSchema.safeParse(txt))).toBe("Only PDF files are accepted");
    const big = new File([new Uint8Array(5 * 1024 * 1024 + 1)], "big.pdf", { type: "application/pdf" });
    expect(firstError(resumeFileSchema.safeParse(big))).toMatch(/5 MB or smaller/);
    const empty = new File([], "e.pdf", { type: "application/pdf" });
    expect(firstError(resumeFileSchema.safeParse(empty))).toBe("The file is empty");
  });
});

describe("RegisterPage inline errors", () => {
  it("shows accessible inline messages and does not submit invalid data", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <RegisterPage />
      </MemoryRouter>,
    );
    await user.type(screen.getByLabelText("Email"), "not-an-email");
    await user.type(screen.getByLabelText("Password"), "short");
    await user.type(screen.getByLabelText("Confirm password"), "other");
    await user.click(screen.getByRole("button", { name: /create account/i }));
    expect(await screen.findByText("Name is required")).toBeInTheDocument();
    expect(screen.getByText("Enter a valid email")).toBeInTheDocument();
    expect(screen.getByText("Use at least 8 characters")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText("Email").getAttribute("aria-describedby")).toBeTruthy();
  });
});
