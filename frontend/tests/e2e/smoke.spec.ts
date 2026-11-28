import { expect, test, type Page } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const FIXTURE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../backend/tests/fixtures/sample_resume.pdf");

async function register(page: Page) {
  const email = `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("E2e-strong-pass-1");
  await page.getByLabel("Confirm password").fill("E2e-strong-pass-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/onboarding/);
  return email;
}

async function onboard(page: Page) {
  await page.getByLabel("Degree / course").fill("B.Tech Computer Science");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByText("Backend Developer", { exact: true }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Chennai" }).click();
  await page.getByRole("button", { name: "Finish" }).click();
  await expect(page).toHaveURL(/\/resume/);
}

test("register → upload → analyze → roadmap → interview", async ({ page }) => {
  await register(page);
  await onboard(page);

  // Upload the fixture resume and wait for the async parse
  await page.getByTestId("resume-input").setInputFiles(FIXTURE);
  await expect(page.getByTestId("resume-result")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText("Score breakdown")).toBeVisible();
  await expect(page.getByText("Top fixes")).toBeVisible();

  // Gap analysis
  await page.getByRole("link", { name: /Analyse skill gaps/ }).click();
  await expect(page).toHaveURL(/\/gaps/);
  await page.getByRole("button", { name: "Analyse" }).click();
  await expect(page.getByTestId("gap-result")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByRole("heading", { name: "Missing skills" })).toBeVisible();

  // Roadmap
  await page.getByRole("link", { name: /Build my roadmap/ }).click();
  await page.getByLabel("Weeks").fill("4");
  await page.getByLabel("Hours per week").fill("6");
  await page.getByRole("button", { name: "Generate roadmap" }).click();
  await expect(page.getByTestId("roadmap-result")).toBeVisible({ timeout: 60_000 });
  const first = page.getByRole("checkbox").first();
  await first.click();
  await expect(first).toHaveAttribute("data-state", "checked");
  await page.reload();
  await expect(page.getByRole("checkbox").first()).toHaveAttribute("data-state", "checked");

  // Dashboard reflects the streak
  await page.getByRole("link", { name: "Dashboard" }).first().click();
  await expect(page.getByText("Active today ✓")).toBeVisible();

  // Interview: answer every question until the report shows
  await page.getByRole("link", { name: "Interview" }).first().click();
  await page.getByRole("button", { name: "Start interview" }).click();
  const box = page.getByLabel("Your answer");
  const report = page.getByTestId("interview-report");
  let answered = 0;
  for (let i = 0; i < 10; i++) {
    await expect(box.or(report)).toBeVisible({ timeout: 60_000 });
    if (await report.isVisible()) break;
    await box.fill("REST APIs use resources and HTTP verbs. For example GET is idempotent but POST is not; status codes signal outcomes. However, caching and pagination matter at scale.");
    await page.getByRole("button", { name: "Submit answer" }).click();
    answered += 1;
    await expect(page.getByTestId("score-card")).toHaveCount(answered, { timeout: 60_000 });
  }
  expect(answered).toBeGreaterThanOrEqual(3);
  await expect(page.getByTestId("interview-report")).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText("Your 3-step study plan")).toBeVisible();

  // Jobs
  await page.getByRole("link", { name: "Jobs" }).first().click();
  await expect(page.getByTestId("job-list")).toBeVisible();
});

test("rejects a non-PDF upload with a clear error", async ({ page }) => {
  await register(page);
  await onboard(page);
  await page.getByTestId("resume-input").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  await expect(page.getByRole("alert").filter({ hasText: "Only PDF files are accepted" })).toBeVisible();
});

test("landing and auth pages fit a 360px screen @responsive", async ({ page }) => {
  for (const url of ["/", "/login", "/register"]) {
    await page.goto(url);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, `horizontal overflow on ${url}`).toBeLessThanOrEqual(0);
  }
  await page.goto("/does-not-exist");
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
});
