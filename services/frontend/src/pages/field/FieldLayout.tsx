import { useEffect, useState, type ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { BarChart3, Camera, MapPin, Menu, type LucideIcon } from "lucide-react";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/inter/latin-700.css";
import { loginPath } from "../../config/fieldView";
import { useAuth } from "../../contexts/AuthContext";
import { useNotifications } from "../../contexts/NotificationContext";

// Direção visual B do DESIGN.md: fundo claro, cabeçalho escuro com verde-limão.
export const action = "inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-full bg-white px-4 text-center text-sm font-semibold text-[#1a1a1a] shadow-sm ring-1 ring-[#e5e7eb] active:scale-[0.98] disabled:opacity-60";
export const primaryAction = "inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-full bg-[#ccff33] px-4 text-center text-sm font-semibold text-[#1a1a1a] active:bg-[#b8e62e]";
export const fieldCard = "rounded-2xl bg-white p-4 shadow-sm";
export const fieldInput = "min-h-11 w-full min-w-0 rounded-xl bg-[#f3f4f6] px-3 text-base";
export const chip = "inline-flex min-h-11 shrink-0 items-center rounded-full bg-[#eceef0] px-4 text-sm font-medium text-[#374151] aria-pressed:bg-[#1a1a1a] aria-pressed:font-semibold aria-pressed:text-[#d9f99d] aria-expanded:bg-[#1a1a1a] aria-expanded:text-[#d9f99d]";
export const recife = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short", timeStyle: "short", timeZone: "America/Recife",
});
const recifeDay = new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Recife" });
const recifeTime = new Intl.DateTimeFormat("pt-BR", { timeStyle: "short", timeZone: "America/Recife" });

export function fieldDate(value?: string | null) {
  const date = new Date(value ?? "");
  return Number.isNaN(date.getTime()) ? "Sem registro" : recife.format(date);
}

/** "Hoje, 14:32", "Ontem, 09:10" ou a data curta, sempre no horário do Recife. */
export function fieldWhen(value?: string | null) {
  const date = new Date(value ?? "");
  if (Number.isNaN(date.getTime())) return "Sem registro";
  const day = recifeDay.format(date);
  const today = recifeDay.format(new Date());
  const yesterday = recifeDay.format(new Date(Date.now() - 86400000));
  if (day === today) return `Hoje, ${recifeTime.format(date)}`;
  if (day === yesterday) return `Ontem, ${recifeTime.format(date)}`;
  return recife.format(date);
}

const TONES = {
  green: { pill: "bg-[#dcfce7] text-[#15803d]", dot: "bg-[#22c55e]" },
  orange: { pill: "bg-[#ffedd5] text-[#c2410c]", dot: "bg-[#f97316]" },
  red: { pill: "bg-[#fee2e2] text-[#b91c1c]", dot: "bg-[#ef4444]" },
  gray: { pill: "bg-[#f3f4f6] text-[#4b5563]", dot: "bg-[#9ca3af]" },
};
export type Tone = keyof typeof TONES;
export const STATUS_TONE: Record<string, Tone> = {
  Pendente: "orange", Confirmado: "green", Rejeitado: "red", Indeterminado: "gray",
};

/** Pílula de status: sempre cor e palavra (DESIGN.md, seção 3). */
export function StatusPill({ label, tone, className = "" }: { label: string; tone: Tone; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${TONES[tone].pill} ${className}`}>
      <span className={`size-1.5 rounded-full ${TONES[tone].dot}`} aria-hidden="true" />
      {label}
    </span>
  );
}

const TABS: { label: string; path: string; icon: LucideIcon; match: (path: string) => boolean }[] = [
  { label: "Ocorrências", path: "/detections", icon: MapPin, match: (p) => p === "/detections" },
  { label: "Câmeras", path: "/cameras", icon: Camera, match: (p) => p === "/cameras" },
  { label: "Resumo", path: "/resumo", icon: BarChart3, match: (p) => p === "/resumo" || p === "/dashboard" },
  { label: "Menu", path: "/menu", icon: Menu, match: (p) => p === "/menu" },
];

function FieldNav() {
  const { pathname } = useLocation();
  const { unreadCount } = useNotifications();
  return (
    <nav aria-label="Navegação móvel" className="saira-mobile-nav fixed inset-x-0 bottom-0 z-40 grid h-16 grid-cols-4 border-t border-[#e5e7eb] bg-white">
      {TABS.map(({ label, path, icon: Icon, match }) => {
        const active = match(pathname);
        return (
          <Link key={path} to={path} aria-current={active ? "page" : undefined}
            className={`flex flex-col items-center justify-center gap-1 text-xs ${active ? "font-semibold text-[#1a1a1a]" : "font-medium text-[#6b7280]"}`}>
            <span className={`relative flex h-7 w-13 items-center justify-center rounded-full ${active ? "bg-[#ccff33]" : ""}`}>
              <Icon size={20} aria-hidden="true" />
              {path === "/menu" && unreadCount > 0 && (
                <span className="absolute -top-0.5 right-2 size-2 rounded-full bg-[#ef4444]" aria-hidden="true" />
              )}
            </span>
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

/** Faixa escura do topo (direção B). */
export function FieldHeader({ children, compact = false }: { children: ReactNode; compact?: boolean }) {
  return (
    <header className={`rounded-b-3xl bg-[#1a1a1a] text-[#f5f5f5] ${compact ? "px-3 py-3" : "px-4 pb-5 pt-5"}`}>
      {children}
    </header>
  );
}

export function FieldLayout({ header, children }: { header?: ReactNode; children: ReactNode }) {
  const { loading, isAuthenticated, user } = useAuth();
  const { pathname, search } = useLocation();
  if (loading || user?.must_change_password) return <p className="p-4" role="status">Verificando sessão…</p>;
  if (!isAuthenticated) return <Navigate to={loginPath(pathname + search)} replace />;
  return (
    <div className="relative flex h-full flex-col bg-[#f8f9fa] font-['Inter',system-ui,sans-serif] text-[#1a1a1a]">
      <FieldNav />
      {/* A altura vem do index.css (100% menos a barra de baixo e a área segura). */}
      <main className="overflow-y-auto">
        {header}
        <div className="px-4 pb-6 pt-4">{children}</div>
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
    <div className={`${fieldCard} space-y-3`}>
      <p role="alert" className="text-sm text-[#374151]">Não foi possível carregar. Verifique a conexão.</p>
      <button type="button" className={action} onClick={retry}>Tentar novamente</button>
    </div>
  );
}

/** Esqueleto cinza no lugar do conteúdo enquanto carrega (DESIGN.md, seção 6). */
export function FieldSkeleton({ label, rows = 3, className = "h-24" }: { label: string; rows?: number; className?: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-3">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className={`animate-pulse rounded-2xl bg-[#e9ebee] ${className}`} />
      ))}
    </div>
  );
}
