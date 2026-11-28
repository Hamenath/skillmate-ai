import { create } from "zustand";

interface Toast { id: number; title: string; tone: "default" | "error" | "success" }
interface ToastState { toasts: Toast[]; push: (t: Omit<Toast, "id">) => void; dismiss: (id: number) => void }

let nextId = 1;
export const useToasts = create<ToastState>((set) => ({
  toasts: [],
  push: (t) => {
    const id = nextId++;
    set((s) => ({ toasts: [...s.toasts, { ...t, id }] }));
    setTimeout(() => set((s) => ({ toasts: s.toasts.filter((x) => x.id !== id) })), 5000);
  },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((x) => x.id !== id) })),
}));

export const toast = {
  success: (title: string) => useToasts.getState().push({ title, tone: "success" }),
  error: (title: string) => useToasts.getState().push({ title, tone: "error" }),
  info: (title: string) => useToasts.getState().push({ title, tone: "default" }),
};
