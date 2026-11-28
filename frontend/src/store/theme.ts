import { create } from "zustand";

type Theme = "light" | "dark";

function initial(): Theme {
  if (typeof document === "undefined") return "light";
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

interface ThemeState { theme: Theme; toggle: () => void }

export const useThemeStore = create<ThemeState>((set, get) => ({
  theme: initial(),
  toggle: () => {
    const next: Theme = get().theme === "dark" ? "light" : "dark";
    document.documentElement.classList.toggle("dark", next === "dark");
    try {
      localStorage.setItem("sm-theme", next); // UI preference only — no tokens are ever stored here
    } catch {
      /* storage unavailable */
    }
    set({ theme: next });
  },
}));
