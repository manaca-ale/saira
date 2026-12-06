import { useEffect, useState, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { Sidebar } from "../../components/Sidebar";
import { loginPath } from "../../config/fieldView";
import { useAuth } from "../../contexts/AuthContext";

export const action = "inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-slate-500 px-3 text-center text-sm font-semibold text-slate-950";
export const fieldCard = "rounded-xl border border-slate-300 bg-white p-4";
export const fieldInput = "min-h-11 w-full min-w-0 rounded-lg border border-slate-500 bg-white px-2 text-base";
export const recife = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short", timeStyle: "short", timeZone: "America/Recife",
});

export function fieldDate(value?: string | null) {
  const date = new Date(value ?? "");
  return Number.isNaN(date.getTime()) ? "Sem registro" : recife.format(date);
}

export function FieldLayout({ title, children }: { title: string; children: ReactNode }) {
  const { loading, isAuthenticated, user } = useAuth();
  const { pathname, search } = useLocation();
  if (loading || user?.must_change_password) return <p className="p-4" role="status">Verificando sessão…</p>;
  if (!isAuthenticated) return <Navigate to={loginPath(pathname + search)} replace />;
  return (
    <div className="relative flex h-full bg-slate-50 text-slate-950">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <h1 className="mb-4 text-2xl font-bold">{title}</h1>
        {children}
      </main>
    </div>
  );
}

type RequestState<T> = { data: T; error?: never } | { data?: never; error: true };

export function useFieldRequest<T>(load: ((signal: AbortSignal) => Promise<T>) | null) {
  const [attempt, retry] = useState(0);
  const [result, setResult] = useState<{
    load: typeof load; attempt: number; value: RequestState<T>;
  }>();
  useEffect(() => {
    if (!load) return;
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 12000);
    let current = true;
    void load(controller.signal).then(
      (data) => { if (current) setResult({ load, attempt, value: { data } }); },
      () => { if (current) setResult({ load, attempt, value: { error: true } }); },
    ).finally(() => window.clearTimeout(timeout));
    return () => {
      current = false;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [load, attempt]);
  const value = result?.load === load && result?.attempt === attempt ? result.value : undefined;
  return {
    data: value?.data,
    error: value?.error,
    loading: !!load && !value,
    retry: () => retry((n) => n + 1),
  };
}

export function FieldFailure({ retry }: { retry: () => void }) {
  return (
    <div className="space-y-2">
      <p role="alert">Não foi possível carregar. Verifique a conexão.</p>
      <button type="button" className={action} onClick={retry}>Tentar novamente</button>
    </div>
  );
}
