import { Link } from "react-router-dom";
import { ChevronRight, ImageOff } from "lucide-react";
import api from "../../services/api";
import { getCameraStatuses } from "../../services/cameraService";
import { searchDetections } from "../../services/detectionService";
import { FieldFailure, FieldHeader, FieldLayout, FieldSkeleton, fieldWhen, useFieldRequest } from "./FieldLayout";

const day = () => new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Recife" }).format();
const monthKey = (date: Date) => new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Recife", year: "numeric", month: "2-digit" }).format(date).slice(0, 7);
const monthName = (key: string) => new Intl.DateTimeFormat("pt-BR", { month: "short", timeZone: "UTC" })
  .format(new Date(`${key}-15T12:00:00Z`)).replace(".", "");
const monthTitle = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric", timeZone: "America/Recife" });

// Cada bloco carrega sozinho: se um falhar no 4G, os outros continuam na tela.
async function loadToday(signal: AbortSignal) {
  const today = day();
  const range = { start_date: `${today}T00:00:00-03:00`, end_date: `${today}T23:59:59.999-03:00`, limit: 1 };
  const [all, pending] = await Promise.all([
    searchDetections(range, signal),
    searchDetections({ ...range, status: "Pendente" }, signal),
  ]);
  return { total: all.total, pending: pending.total };
}

async function loadMonths(signal: AbortSignal) {
  const { data } = await api.get<{ month: string; count: number }[]>("/dashboard/occurrences-by-month", { signal });
  const byMonth = new Map(data.map((row) => [row.month, row.count]));
  const now = new Date();
  return Array.from({ length: 6 }, (_, i) => {
    const key = monthKey(new Date(now.getFullYear(), now.getMonth() - 5 + i, 15));
    return { key, label: monthName(key), count: byMonth.get(key) ?? 0 };
  });
}

const loadLastConfirmed = (signal: AbortSignal) => searchDetections({
  status: "Confirmado", limit: 1, sort_by: "timestamp", sort_order: "desc",
}, signal).then((page) => page.items[0] ?? null);

export default function FieldSummary() {
  const today = useFieldRequest(loadToday);
  const months = useFieldRequest(loadMonths);
  const cameras = useFieldRequest(getCameraStatuses);
  const last = useFieldRequest(loadLastConfirmed);
  const thisMonth = months.data?.[5]?.count;
  const max = Math.max(1, ...(months.data ?? []).map((m) => m.count));
  const online = cameras.data?.filter((c) => c.state === "online").length ?? 0;
  const offline = cameras.data?.filter((c) => c.state === "offline").length ?? 0;
  const paused = cameras.data?.filter((c) => c.state === "paused").length ?? 0;
  const other = (cameras.data?.length ?? 0) - online - offline - paused;
  const card = "block rounded-2xl bg-white p-4 shadow-sm";

  return (
    <FieldLayout header={(
      <FieldHeader>
        <div className="flex items-baseline justify-between gap-3">
          <h1 className="text-[22px] font-bold">Resumo</h1>
          <span className="text-sm text-[#a3a3a3]">{monthTitle.format(new Date())}</span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <div className="rounded-2xl bg-[#262626] px-3.5 py-3">
            <p className="text-[13px] text-[#a3a3a3]">Hoje</p>
            <p className="text-[34px] font-bold leading-tight tracking-tight text-[#d9f99d] tabular-nums">{today.data?.total ?? "–"}</p>
            <p className="text-xs text-[#a3a3a3]">{today.data ? `${today.data.pending} ${today.data.pending === 1 ? "aguarda" : "aguardam"} revisão` : today.error ? "não carregou" : "carregando…"}</p>
          </div>
          <div className="rounded-2xl bg-[#262626] px-3.5 py-3">
            <p className="text-[13px] text-[#a3a3a3]">No mês</p>
            <p className="text-[34px] font-bold leading-tight tracking-tight tabular-nums">{thisMonth ?? "–"}</p>
            <p className="text-xs text-[#a3a3a3]">{months.error ? "não carregou" : "confirmadas"}</p>
          </div>
        </div>
      </FieldHeader>
    )}>
      <div className="space-y-3">
        {today.error && <FieldFailure retry={today.retry} />}
        <section className={card}>
          <div className="flex items-baseline justify-between">
            <h2 className="text-[15px] font-semibold">Confirmadas por mês</h2>
            <span className="text-xs text-[#6b7280]">últimos 6</span>
          </div>
          {months.loading && <FieldSkeleton label="Carregando meses…" rows={1} className="mt-3 h-24" />}
          {months.error && <div className="mt-3"><FieldFailure retry={months.retry} /></div>}
          {months.data && (
            <ol className="mt-3 flex h-28 items-end gap-2.5" aria-label="Ocorrências confirmadas por mês">
              {months.data.map((m, i) => (
                <li key={m.key} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
                  <span className="text-[11px] font-semibold tabular-nums text-[#374151]">{m.count}</span>
                  <span className={`w-full rounded-t-md rounded-b-sm ${i === 5 ? "bg-[#1a1a1a]" : "bg-[#6b7280]"}`}
                    style={{ height: `${Math.max(4, (m.count / max) * 72)}px` }} aria-hidden="true" />
                  <span className="text-[11px] text-[#6b7280]">{m.label}</span>
                </li>
              ))}
            </ol>
          )}
        </section>
        <Link to="/cameras" className={card}>
          <div className="flex items-baseline justify-between">
            <h2 className="text-[15px] font-semibold">Câmeras</h2>
            {cameras.data && <span className="text-[13px] text-[#374151]"><b className="font-semibold">{online} de {cameras.data.length}</b> no ar</span>}
          </div>
          {cameras.loading && <FieldSkeleton label="Carregando câmeras…" rows={1} className="mt-3 h-3" />}
          {cameras.error && <p className="mt-2 text-sm text-[#b91c1c]">Não foi possível ler as câmeras. Toque para abrir a tela de câmeras.</p>}
          {cameras.data && cameras.data.length > 0 && (
            <>
              <div className="mt-3 flex h-2 gap-0.5 overflow-hidden rounded-full" aria-hidden="true">
                {online > 0 && <span className="bg-[#22c55e]" style={{ flex: online }} />}
                {offline > 0 && <span className="bg-[#ef4444]" style={{ flex: offline }} />}
                {other > 0 && <span className="bg-[#f97316]" style={{ flex: other }} />}
                {paused > 0 && <span className="bg-[#9ca3af]" style={{ flex: paused }} />}
              </div>
              <p className="mt-2 text-xs text-[#6b7280]">
                {[offline && `${offline} sem comunicação`, other && `${other} sem leitura recente`, paused && `${paused} pausada${paused > 1 ? "s" : ""}`]
                  .filter(Boolean).join(" · ") || "Todas no ar"}
              </p>
            </>
          )}
        </Link>
        {last.loading && <FieldSkeleton label="Carregando último caso…" rows={1} className="h-24" />}
        {last.error && <FieldFailure retry={last.retry} />}
        {last.data && (
          <Link to={`/detections?detection_id=${last.data.id}`} className="flex items-center gap-3 rounded-2xl bg-white p-2.5 shadow-sm">
            <span className="flex h-[76px] w-24 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-[#e5e7eb] text-[#9ca3af]">
              {last.data.photoUrl
                ? <img src={last.data.photoUrl} alt="" loading="lazy" className="size-full object-cover" />
                : <ImageOff size={22} aria-hidden="true" />}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-xs font-semibold text-[#15803d]">Último caso confirmado</span>
              <span className="block truncate text-[15px] font-semibold">{last.data.logradouro || "Endereço sem registro"}</span>
              {last.data.bairro && <span className="block truncate text-sm text-[#6b7280]">{last.data.bairro}</span>}
              <span className="block text-sm tabular-nums text-[#6b7280]">{fieldWhen(last.data.timestamp)}</span>
            </span>
            <ChevronRight size={18} className="shrink-0 text-[#9ca3af]" aria-hidden="true" />
          </Link>
        )}
        {last.data === null && <p className="rounded-2xl bg-white p-4 text-sm text-[#6b7280] shadow-sm">Ainda não há caso confirmado.</p>}
      </div>
    </FieldLayout>
  );
}
