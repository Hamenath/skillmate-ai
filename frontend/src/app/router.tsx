import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter } from "react-router-dom";
import { LoadingState } from "@/components/States";
import { AppShell } from "./AppShell";
import { PublicOnly, RequireAuth } from "./guards";
import { NotFound } from "./NotFound";

const LandingPage = lazy(() => import("@/features/landing/LandingPage"));
const LoginPage = lazy(() => import("@/features/auth/LoginPage"));
const RegisterPage = lazy(() => import("@/features/auth/RegisterPage"));
const OnboardingPage = lazy(() => import("@/features/onboarding/OnboardingPage"));
const DashboardPage = lazy(() => import("@/features/dashboard/DashboardPage"));
const ResumePage = lazy(() => import("@/features/resumes/ResumePage"));
const GapPage = lazy(() => import("@/features/gaps/GapPage"));
const RoadmapPage = lazy(() => import("@/features/roadmap/RoadmapPage"));
const InterviewPage = lazy(() => import("@/features/interview/InterviewPage"));
const JobsPage = lazy(() => import("@/features/jobs/JobsPage"));
const SettingsPage = lazy(() => import("@/features/settings/SettingsPage"));

const s = (el: ReactNode) => <Suspense fallback={<div className="container py-8"><LoadingState /></div>}>{el}</Suspense>;

export const router = createBrowserRouter([
  { path: "/", element: s(<LandingPage />) },
  {
    element: <PublicOnly />,
    children: [
      { path: "/login", element: s(<LoginPage />) },
      { path: "/register", element: s(<RegisterPage />) },
    ],
  },
  {
    element: <RequireAuth />,
    children: [
      { path: "/onboarding", element: s(<OnboardingPage />) },
      {
        element: <AppShell />,
        children: [
          { path: "/dashboard", element: s(<DashboardPage />) },
          { path: "/resume", element: s(<ResumePage />) },
          { path: "/gaps", element: s(<GapPage />) },
          { path: "/roadmap", element: s(<RoadmapPage />) },
          { path: "/interview", element: s(<InterviewPage />) },
          { path: "/jobs", element: s(<JobsPage />) },
          { path: "/settings", element: s(<SettingsPage />) },
        ],
      },
    ],
  },
  { path: "*", element: <NotFound /> },
], { future: { v7_relativeSplatPath: true } });
