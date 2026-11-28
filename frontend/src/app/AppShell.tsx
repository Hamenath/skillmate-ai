import {
  BarChart3,
  Briefcase,
  FileText,
  LayoutDashboard,
  LogOut,
  Map,
  MessagesSquare,
  Moon,
  Settings,
  Sun,
  Target,
} from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "@/api/client";
import { useProfile } from "@/api/hooks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth";
import { useThemeStore } from "@/store/theme";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/resume", label: "Resume", icon: FileText },
  { to: "/gaps", label: "Skill gaps", icon: Target },
  { to: "/roadmap", label: "Roadmap", icon: Map },
  { to: "/interview", label: "Interview", icon: MessagesSquare },
  { to: "/jobs", label: "Jobs", icon: Briefcase },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function ThemeToggle() {
  const { theme, toggle } = useThemeStore();
  return (
    <Button variant="ghost" size="icon" onClick={toggle} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}>
      {theme === "dark" ? <Sun /> : <Moon />}
    </Button>
  );
}

export function Logo() {
  return (
    <Link to="/" className="flex items-center gap-2 font-bold">
      <BarChart3 className="h-6 w-6 text-primary" aria-hidden />
      <span>SkillMate AI</span>
    </Link>
  );
}

export function AppShell() {
  const user = useAuthStore((s) => s.user);
  const clear = useAuthStore((s) => s.clear);
  const qc = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const profile = useProfile();
  const [menuOpen, setMenuOpen] = useState(false);

  if (profile.data && !profile.data.onboarded && location.pathname !== "/onboarding") {
    return <Navigate to="/onboarding" replace />;
  }

  const logout = async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      clear();
      qc.clear();
      navigate("/login");
    }
  };

  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-background focus:p-2">
        Skip to content
      </a>
      <header className="sticky top-0 z-40 border-b bg-background/95 backdrop-blur">
        <div className="container flex h-14 items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <Logo />
            {profile.data?.llm_provider === "mock" && (
              <Badge variant="outline" title="No LLM API key configured: results come from the deterministic demo provider">
                Demo AI
              </Badge>
            )}
          </div>
          <div className="flex items-center gap-1">
            <span className="hidden text-sm text-muted-foreground md:inline">{user?.name}</span>
            <ThemeToggle />
            <Button variant="ghost" size="icon" onClick={logout} aria-label="Log out">
              <LogOut />
            </Button>
            <Button
              variant="outline"
              size="sm"
              className="lg:hidden"
              aria-expanded={menuOpen}
              aria-controls="mobile-nav"
              onClick={() => setMenuOpen((o) => !o)}
            >
              Menu
            </Button>
          </div>
        </div>
        <nav id="mobile-nav" aria-label="Main" className={cn("border-t lg:hidden", menuOpen ? "block" : "hidden")}>
          <ul className="container grid grid-cols-2 gap-1 py-2">
            {NAV.map((n) => (
              <li key={n.to}>
                <NavLink
                  to={n.to}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    cn("flex items-center gap-2 rounded-md px-3 py-2 text-sm", isActive ? "bg-accent text-accent-foreground" : "hover:bg-accent")
                  }
                >
                  <n.icon className="h-4 w-4" aria-hidden /> {n.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </header>
      <div className="container flex gap-6 py-6">
        <nav aria-label="Main" className="hidden w-52 shrink-0 lg:block">
          <ul className="sticky top-20 space-y-1">
            {NAV.map((n) => (
              <li key={n.to}>
                <NavLink
                  to={n.to}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium",
                      isActive ? "bg-accent text-accent-foreground" : "text-muted-foreground hover:bg-accent hover:text-foreground",
                    )
                  }
                >
                  <n.icon className="h-4 w-4" aria-hidden /> {n.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <main id="main" className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
