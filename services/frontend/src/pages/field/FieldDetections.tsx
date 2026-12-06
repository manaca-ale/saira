import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { ChevronLeft, ImageOff, Link2, MapPinned, Navigation, Search, Video } from "lucide-react";
import {
  getDetectionById, getDetectionVideo, searchDetections, type PoiData,
} from "../../services/detectionService";
import { getCameraStatuses } from "../../services/cameraService";
import {
  action, chip, fieldCard, fieldInput, fieldWhen, FieldFailure, FieldHeader, FieldLayout, FieldSkeleton,
  primaryAction, STATUS_TONE, StatusPill, useFieldRequest,
} from "./FieldLayout";

const PAGE_SIZE = 10;
const STATUS = ["Pendente", "Confirmado", "Rejeitado", "Indeterminado"];
const todayInRecife = () => new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Recife" }).format();
const place = (item: PoiData) => [item.bairro, item.rpa].filter(Boolean).join(" · ");

/** Miniatura da evidência; sem foto (ou se falhar) mostra o ícone no lugar. */
function Evidence({ src, className, alt = "" }: { src?: string; className: string; alt?: string }) {
  const [failed, setFailed] = useState(false);
  return (
    <div className={`flex shrink-0 items-center justify-center overflow-hidden bg-[#e5e7eb] text-[#9ca3af] ${className}`}>
      {src && !failed
        ? <img src={src} alt={alt} loading="lazy" decoding="async" className="size-full object-cover" onError={() => setFailed(true)} />
        : <ImageOff size={22} aria-hidden="true" />}
    </div>
  );
}

function OccurrenceList({ hidden }: { hidden: boolean }) {
  const [params, setParams] = useSearchParams();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const el = useRef<HTMLDivElement>(null);
  const scrollTop = useRef(0);
  useLayoutEffect(() => {
    const main = el.current?.closest("main");
    if (main) main.scrollTop = hidden ? 0 : scrollTop.current;
  }, [hidden]);

  const status = params.get("status") ?? "";
  const camera = params.get("camera") ?? "";
  const rpa = params.get("rpa") ?? "";
  const start = params.get("start_date")?.split("T")[0] ?? "";
  const end = params.get("end_date")?.split("T")[0] ?? "";
  const page = Math.max(1, Math.min(100000, Math.floor(Number(params.get("page")) || 1)));
  const load = useCallback((signal: AbortSignal) => searchDetections({
    skip: (page - 1) * PAGE_SIZE, limit: PAGE_SIZE, sort_by: "timestamp", sort_order: "desc",
    status: status || undefined, camera_id: Number(camera) || undefined,
    rpa: rpa ? [rpa, rpa.replace(/^RPA /, "")] : undefined,
    start_date: start ? `${start}T00:00:00-03:00` : undefined,
    end_date: end ? `${end}T23:59:59.999-03:00` : undefined,
  }, signal), [camera, end, page, rpa, start, status]);
  const list = useFieldRequest(load);
  const cameras = useFieldRequest(filtersOpen ? getCameraStatuses : null);
  const filtered = Boolean(status || camera || rpa || start || end);
  const update = (fields: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries({ page: "", ...fields })) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    scrollTop.current = 0;
    el.current?.closest("main")?.scrollTo({ top: 0 });
    setParams(next, { replace: true });
  };
  const clear = () => {
    scrollTop.current = 0;
    el.current?.closest("main")?.scrollTo({ top: 0 });
    setParams({}, { replace: true });
  };
  const today = todayInRecife();
  const onlyToday = start === today && end === today;
  const summary = [status, rpa, camera && (cameras.data?.find((item) => String(item.id) === camera)?.name ?? "Câmera selecionada"),
    start && !onlyToday && `de ${start.split("-").reverse().join("/")}`, end && !onlyToday && `até ${end.split("-").reverse().join("/")}`]
    .filter(Boolean).join(" · ");

  return (
    <div hidden={hidden} ref={el}>
      <div className="-mx-4 -mt-4 mb-4">
        <FieldHeader>
          <div className="flex items-center gap-2 text-sm font-semibold tracking-wide text-[#d9f99d]">SAÍRA</div>
          <div className="mt-3 flex items-end justify-between gap-3">
            <div>
              <h1 className="text-[26px] font-bold leading-tight tracking-tight">Ocorrências</h1>
              <p className="text-sm text-[#a3a3a3]">
                {onlyToday ? "de hoje" : filtered ? "com filtros" : "mais recentes primeiro"}
              </p>
            </div>
            {list.data && (
              <p className="text-right">
                <span className="block text-[34px] font-bold leading-none tracking-tight tabular-nums">{list.data.total}</span>
                <span className="text-xs text-[#a3a3a3]">{list.data.total === 1 ? "encontrada" : "encontradas"}</span>
              </p>
            )}
          </div>
        </FieldHeader>
      </div>
      <div className="-mx-4 mb-3 flex gap-2 overflow-x-auto px-4 pb-1">
        <button type="button" className={chip} onClick={clear} aria-pressed={!filtered}>Recentes</button>
        <button type="button" className={chip} aria-pressed={onlyToday}
          onClick={() => update({ start_date: today, end_date: today })}>Hoje</button>
        <button type="button" className={chip} aria-pressed={status === "Pendente"}
          onClick={() => update({ status: status === "Pendente" ? "" : "Pendente" })}>Pendentes</button>
        <button type="button" className={chip} aria-expanded={filtersOpen}
          onClick={() => setFiltersOpen((open) => !open)}>Filtros</button>
      </div>
      {filtersOpen && (
        <form className={`${fieldCard} mb-4 grid gap-3`} key={params.toString()} onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const from = String(form.get("start_date") ?? "");
          const to = String(form.get("end_date") ?? "");
          update({
            status: String(form.get("status") ?? ""), camera: String(form.get("camera") ?? ""),
            rpa: String(form.get("rpa") ?? ""), start_date: from && to && from > to ? to : from,
            end_date: from && to && from > to ? from : to,
          });
          setFiltersOpen(false);
        }}>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-sm font-medium">De<input className={`${fieldInput} mt-1`} type="date" name="start_date" defaultValue={start} /></label>
            <label className="text-sm font-medium">Até<input className={`${fieldInput} mt-1`} type="date" name="end_date" defaultValue={end} /></label>
          </div>
          <div>
            <label htmlFor="field-status" className="text-sm font-medium">Status</label>
            <select id="field-status" className={`${fieldInput} mt-1`} name="status" defaultValue={status}>
              <option value="">Todos</option>
              {STATUS.map((item) => <option key={item}>{item}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="field-rpa" className="text-sm font-medium">RPA</label>
            <select id="field-rpa" className={`${fieldInput} mt-1`} name="rpa" defaultValue={rpa}>
              <option value="">Todas</option>
              {Array.from({ length: 6 }, (_, i) => `RPA ${i + 1}`).map((item) => <option key={item}>{item}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="field-camera" className="text-sm font-medium">Câmera</label>
            <select id="field-camera" className={`${fieldInput} mt-1`} name="camera" defaultValue={camera}>
              <option value="">Todas</option>
              {camera && !cameras.data?.some((item) => String(item.id) === camera) && <option value={camera}>Câmera selecionada</option>}
              {cameras.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </div>
          {cameras.error && <FieldFailure retry={cameras.retry} />}
          <button type="submit" className={primaryAction}>Aplicar filtros</button>
        </form>
      )}
      {summary && <p className="mb-3 text-sm text-[#4b5563]">Filtros ativos · {summary}</p>}
      {list.loading && <FieldSkeleton label="Carregando ocorrências…" />}
      {list.error && <FieldFailure retry={list.retry} />}
      {list.data && (
        <>
          {list.data.items.length === 0 && (
            <div className={`${fieldCard} text-center`}>
              <Search size={24} className="mx-auto mb-2 text-gray-500" aria-hidden="true" />
              <p className="font-semibold">Nenhuma ocorrência encontrada.</p>
              <p className="mt-1 text-sm text-[#6b7280]">{filtered ? "Tente outro filtro ou volte para as recentes." : "Quando as câmeras registrarem algo, aparece aqui."}</p>
              {filtered && <button type="button" onClick={clear} className={`${action} mt-3`}>Limpar filtros</button>}
            </div>
          )}
          <ul className="space-y-2.5">
            {list.data.items.map((item) => {
              const query = new URLSearchParams(params);
              query.set("detection_id", item.id);
              return (
                <li key={item.id}>
                  <Link to={`?${query}`} state={{ fromList: true }} onClick={() => {
                    scrollTop.current = el.current?.closest("main")?.scrollTop ?? 0;
                  }} className="flex items-center gap-3 rounded-2xl bg-white p-2.5 shadow-sm active:scale-[0.99]">
                    <Evidence src={item.photoUrl} className="size-[76px] rounded-xl" />
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <StatusPill label={item.status} tone={STATUS_TONE[item.status] ?? "gray"} />
                        <span className="text-[13px] tabular-nums text-[#6b7280]">{fieldWhen(item.timestamp)}</span>
                      </div>
                      <p className="truncate text-base font-semibold">{item.logradouro || "Endereço sem registro"}</p>
                      <p className="truncate text-sm text-[#6b7280]">{place(item) || item.cameraName || "Local sem registro"}</p>
                    </div>
                  </Link>
                </li>
              );
            })}
          </ul>
          {(page > 1 || page * PAGE_SIZE < list.data.total) && (
            <div className="mt-4 flex justify-between gap-2">
              {page > 1 ? <button type="button" className={action} onClick={() => update({ page: String(page - 1) })}>Anteriores</button> : <span />}
              {page * PAGE_SIZE < list.data.total && <button type="button" className={action} onClick={() => update({ page: String(page + 1) })}>Próximas</button>}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function OccurrenceDetail({ id, back }: { id: string; back: () => void }) {
  const load = useCallback((signal: AbortSignal) => getDetectionById(id, signal), [id]);
  const detail = useFieldRequest(load);
  const photoDialog = useRef<HTMLDialogElement>(null);
  const [photoFailed, setPhotoFailed] = useState(false);
  const [video, setVideo] = useState(false);
  const [videoFailed, setVideoFailed] = useState(false);
  const loadVideo = useCallback((signal: AbortSignal) => getDetectionVideo(id, signal), [id]);
  const videoResult = useFieldRequest(video ? loadVideo : null);
  const [copied, setCopied] = useState<"copied" | "manual">();
  const shareUrl = new URL("/detections", window.location.origin);
  shareUrl.searchParams.set("detection_id", id);
  const item = detail.data;
  const coordinates = item && Math.abs(item.latitude) <= 90 && Math.abs(item.longitude) <= 180
    && (item.latitude !== 0 || item.longitude !== 0);
  const tile = "flex min-h-16 flex-col items-center justify-center gap-1 rounded-2xl text-sm font-semibold active:scale-[0.98]";
  const facts = item ? [
    ["Tipo de resíduo", item.wasteType],
    ["Volume estimado", item.volume ? `${String(item.volume).replace(".", ",")} m³` : ""],
    ["Câmera", item.cameraName],
  ].filter(([, value]) => value) : [];

  return (
    <section>
      <div className="-mx-4 -mt-4 mb-4">
        <FieldHeader compact>
          <div className="flex items-center justify-between">
            <button type="button" onClick={back} aria-label="Voltar"
              className="flex size-11 items-center justify-center rounded-full bg-[#262626]">
              <ChevronLeft size={20} aria-hidden="true" />
            </button>
            <h1 className="text-base font-semibold">Ocorrência</h1>
            <button type="button" aria-label="Copiar link" disabled={!item}
              className="flex size-11 items-center justify-center rounded-full bg-[#262626] text-[#d9f99d] disabled:opacity-40"
              onClick={async () => {
                try { await navigator.clipboard.writeText(shareUrl.href); setCopied("copied"); }
                catch { setCopied("manual"); }
              }}>
              <Link2 size={19} aria-hidden="true" />
            </button>
          </div>
        </FieldHeader>
      </div>
      {copied === "copied" && <p role="status" className="mb-3 rounded-xl bg-[#e9fbc0] px-3 py-2 text-sm text-[#1a1a1a]">Link copiado. A abertura exige acesso ao SAÍRA.</p>}
      {copied === "manual" && <label className="mb-3 block text-sm font-medium">Copie o link da ocorrência
        <input readOnly className={`${fieldInput} mt-1`} value={shareUrl.href} onFocus={(event) => event.currentTarget.select()} />
      </label>}
      {detail.loading && <FieldSkeleton label="Carregando ocorrência…" rows={2} className="h-48" />}
      {detail.error && <FieldFailure retry={detail.retry} />}
      {item && (
        <div className="space-y-3">
          {item.photoUrl ? (
            <button type="button" aria-label="Abrir foto" onClick={() => photoDialog.current?.showModal()}
              className="relative block h-56 w-full overflow-hidden rounded-2xl bg-[#e5e7eb]">
              <Evidence src={item.photoUrl} className="size-full" />
              <StatusPill label={item.status} tone={STATUS_TONE[item.status] ?? "gray"} className="absolute left-3 top-3 text-[13px]" />
            </button>
          ) : (
            <div className="relative">
              <Evidence className="h-40 w-full rounded-2xl" />
              <StatusPill label={item.status} tone={STATUS_TONE[item.status] ?? "gray"} className="absolute left-3 top-3" />
              <p className="mt-2 text-sm text-[#6b7280]">Ocorrência sem foto.</p>
            </div>
          )}
          <dialog ref={photoDialog} aria-label="Foto da ocorrência" className="fixed inset-0 m-auto h-dvh max-h-none w-full max-w-none bg-[#0d0d0d] text-white backdrop:bg-black">
            <div className="flex h-full flex-col gap-3 p-4">
              <button type="button" className="min-h-11 self-end rounded-full bg-[#262626] px-4 text-sm font-semibold"
                onClick={() => photoDialog.current?.close()}>Fechar foto</button>
              {!photoFailed && <img src={item.photoUrl} alt="Evidência da ocorrência"
                className="min-h-0 flex-1 object-contain" onError={() => setPhotoFailed(true)} />}
              {photoFailed && <>
                <p role="alert">Não foi possível carregar a foto.</p>
                <button type="button" className="min-h-11 rounded-full bg-[#262626] px-4" onClick={() => { setPhotoFailed(false); detail.retry(); }}>Atualizar evidência</button>
              </>}
            </div>
          </dialog>
          <div className={`${fieldCard} break-words`}>
            <h2 className="text-xl font-bold">{item.logradouro || "Endereço sem registro"}</h2>
            {place(item) && <p className="text-sm text-[#6b7280]">{place(item)}</p>}
            <p className="mt-1.5 text-sm tabular-nums text-[#374151]">{fieldWhen(item.timestamp)} (Recife)</p>
          </div>
          <div className="grid grid-cols-3 gap-2">
            {coordinates ? (
              <a className={`${tile} bg-[#ccff33]`} target="_blank" rel="noreferrer"
                href={`https://www.google.com/maps/dir/?api=1&destination=${item.latitude},${item.longitude}`}>
                <Navigation size={20} aria-hidden="true" />Como chegar
              </a>
            ) : <span className={`${tile} bg-[#eceef0] text-[#6b7280]`}>Sem local</span>}
            <button type="button" className={`${tile} bg-white shadow-sm`} aria-expanded={video}
              onClick={() => setVideo((open) => !open)}>
              <Video size={20} aria-hidden="true" />{video ? "Ocultar vídeo" : "Ver vídeo"}
            </button>
            {coordinates ? (
              <a className={`${tile} bg-white shadow-sm`} target="_blank" rel="noreferrer"
                href={`https://www.google.com/maps/search/?api=1&query=${item.latitude},${item.longitude}`}>
                <MapPinned size={20} aria-hidden="true" />Ver no mapa
              </a>
            ) : <span className={`${tile} bg-[#eceef0] text-[#6b7280]`}>Sem mapa</span>}
          </div>
          {video && videoResult.loading && <FieldSkeleton label="Consultando vídeo…" rows={1} className="h-44" />}
          {video && videoResult.error && <FieldFailure retry={videoResult.retry} />}
          {video && videoResult.data && (
            videoResult.data.status === "available" && videoResult.data.video_url ? (
              <>
                <video key={videoResult.data.video_url} className="w-full rounded-2xl bg-black"
                  controls playsInline preload="none" src={videoResult.data.video_url}
                  onError={() => setVideoFailed(true)} />
                {videoFailed && <FieldFailure retry={() => { setVideoFailed(false); videoResult.retry(); }} />}
              </>
            ) : <p className={`${fieldCard} text-sm text-[#4b5563]`}>{videoResult.data.status === "requested" ? "Vídeo ainda em preparação." : "Vídeo indisponível."}</p>
          )}
          {facts.length > 0 && (
            <dl className="rounded-2xl bg-white px-4 shadow-sm">
              {facts.map(([label, value]) => (
                <div key={label} className="flex justify-between gap-3 border-b border-[#f0f1f3] py-3 text-sm last:border-0">
                  <dt className="text-[#6b7280]">{label}</dt><dd className="text-right font-semibold">{value}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}
    </section>
  );
}

export default function FieldDetections() {
  const [params, setParams] = useSearchParams();
  const { state } = useLocation();
  const navigate = useNavigate();
  const id = params.get("detection_id");
  return (
    <FieldLayout>
      {(!id || state?.fromList) && <OccurrenceList hidden={!!id} />}
      {id && <OccurrenceDetail key={id} id={id} back={() => {
        if (state?.fromList) navigate(-1);
        else {
          const query = new URLSearchParams(params);
          query.delete("detection_id");
          setParams(query, { replace: true });
        }
      }} />}
    </FieldLayout>
  );
}
