import { create } from "zustand";
import type { User } from "@/api/types";

type AuthStatus = "unknown" | "authenticated" | "anonymous";

interface AuthState {
  /** Access token lives only in memory (never localStorage). The refresh token is an httpOnly cookie. */
  accessToken: string | null;
  user: User | null;
  status: AuthStatus;
  setSession: (token: string, user: User) => void;
  clear: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  status: "unknown",
  setSession: (accessToken, user) => set({ accessToken, user, status: "authenticated" }),
  clear: () => set({ accessToken: null, user: null, status: "anonymous" }),
}));
