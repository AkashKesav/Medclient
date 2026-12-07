import React, { createContext, useCallback, useContext, useMemo, useState } from "react";

type ToastItem = { id: number; type: "info" | "success" | "warning" | "error"; message: string };
type ToastCtx = { push: (message: string, type?: ToastItem["type"]) => void };

const Ctx = createContext<ToastCtx | null>(null);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((message: string, type: ToastItem["type"] = "info") => {
    const id = Date.now() + Math.random();
    setItems((prev) => [...prev, { id, type, message }]);
    setTimeout(() => setItems((prev) => prev.filter((t) => t.id !== id)), 3800);
  }, []);
  const value = useMemo(() => ({ push }), [push]);
  return (
    <Ctx.Provider value={value}>
      {children}
      <div className="fixed top-4 right-4 z-[100] space-y-2 w-[min(360px,calc(100vw-2rem))]">
        {items.map((t) => (
          <div
            key={t.id}
            className={`rounded-xl border px-4 py-3 text-sm shadow-soft backdrop-blur ${
              t.type === "error"
                ? "bg-red-50/95 border-red-200 text-red-800"
                : t.type === "warning"
                ? "bg-amber-50/95 border-amber-200 text-amber-900"
                : t.type === "success"
                ? "bg-emerald-50/95 border-emerald-200 text-emerald-800"
                : "bg-white/95 border-slate-200 text-slate-800"
            }`}
          >
            {t.message}
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}
