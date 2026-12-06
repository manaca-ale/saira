import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import {
  getDetectionById, getDetectionVideo, searchDetections, type PoiData,
} from "../../services/detectionService";
import { getCameraStatuses } from "../../services/cameraService";
import {
  action, fieldCard, fieldDate, fieldInput, FieldFailure, FieldLayout, useFieldRequest,
} from "./FieldLayout";

const PAGE_SIZE = 10;
const STATUS = ["Pendente", "Confirmado", "Rejeitado", "Indeterminado"];
const filterButton = `${action} aria-pressed:bg-slate-900 aria-pressed:text-white`;
const todayInRecife = () => new Intl.DateTimeFormat("sv-SE", { timeZone: "America/Recife" }).format();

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

  return (
    <div hidden={hidden} ref={el}>
      <div className="mb-4 flex flex-wrap gap-2">
        <button type="button" className={filterButton} onClick={clear} aria-pressed={!filtered}>Recentes</button>
        <button
          type="button" className={filterButton} aria-pressed={start === today && end === today}
          onClick={() => update({ start_date: today, end_date: today })}
        >Hoje</button>
        <button type="button" className={filterButton} aria-pressed={status === "Pendente"}
          onClick={() => update({ status: status === "Pendente" ? "" : "Pendente" })}>Pendentes</button>
        <button type="button" className={action} aria-expanded={filtersOpen}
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
          <label>De<input className={fieldInput} type="date" name="start_date" defaultValue={start} /></label>
          <label>Até<input className={fieldInput} type="date" name="end_date" defaultValue={end} /></label>
          <div>
            <label htmlFor="field-status">Status</label>
            <select id="field-status" className={fieldInput} name="status" defaultValue={status}>
              <option value="">Todos</option>
              {STATUS.map((item) => <option key={item}>{item}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="field-rpa">RPA</label>
            <select id="field-rpa" className={fieldInput} name="rpa" defaultValue={rpa}>
              <option value="">Todas</option>
              {Array.from({ length: 6 }, (_, i) => `RPA ${i + 1}`).map((item) => <option key={item}>{item}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="field-camera">Câmera</label>
            <select id="field-camera" className={fieldInput} name="camera" defaultValue={camera}>
              <option value="">Todas</option>
              {camera && !cameras.data?.some((item) => String(item.id) === camera) && <option value={camera}>Câmera selecionada</option>}
              {cameras.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </div>
          {cameras.error && <FieldFailure retry={cameras.retry} />}
          <button type="submit" className={action}>Aplicar filtros</button>
        </form>
      )}
      {filtered && <p className="mb-2 text-sm text-slate-700">Filtros ativos{
        [status, rpa, camera && (cameras.data?.find((item) => String(item.id) === camera)?.name ?? "Câmera selecionada"),
          start && `de ${start.split("-").reverse().join("/")}`, end && `até ${end.split("-").reverse().join("/")}`]
          .filter(Boolean).map((value) => ` · ${value}`)
      }</p>}
      {list.loading && <p role="status">Carregando ocorrências…</p>}
      {list.error && <FieldFailure retry={list.retry} />}
      {list.data && (
        <>
          {list.data.items.length === 0 && (
            <div className={fieldCard}>
              <p>Nenhuma ocorrência encontrada.</p>
              {filtered && <button type="button" onClick={clear} className={`${action} mt-3`}>Limpar filtros</button>}
            </div>
          )}
          <ul className="space-y-3">
            {list.data.items.map((item) => {
              const query = new URLSearchParams(params);
              query.set("detection_id", item.id);
              return (
                <li key={item.id}>
                  <Link to={`?${query}`} state={{ fromList: true }} onClick={() => {
                    scrollTop.current = el.current?.closest("main")?.scrollTop ?? 0;
                  }} className={`${fieldCard} block break-words`}>
                    <p className="font-bold">{item.logradouro || "Endereço sem registro"}</p>
                    <p>{[item.bairro, item.rpa, item.cameraName].filter(Boolean).join(" · ")}</p>
                    <p className="mt-1 text-sm text-slate-700">{fieldDate(item.timestamp)} · {item.status}</p>
                  </Link>
                </li>
              );
            })}
          </ul>
          {(page > 1 || page * PAGE_SIZE < list.data.total) && (
            <div className="mt-4 flex flex-wrap gap-2">
              {page > 1 && <button type="button" className={action} onClick={() => update({ page: String(page - 1) })}>Anteriores</button>}
              {page * PAGE_SIZE < list.data.total && <button type="button" className={action} onClick={() => update({ page: String(page + 1) })}>Próximas</button>}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function OccurrenceMedia({ item, refresh }: { item: PoiData; refresh: () => void }) {
  const photoDialog = useRef<HTMLDialogElement>(null);
  const [photo, setPhoto] = useState(false);
  const [photoFailed, setPhotoFailed] = useState(false);
  const [video, setVideo] = useState(false);
  const [videoFailed, setVideoFailed] = useState(false);
  const loadVideo = useCallback((signal: AbortSignal) => getDetectionVideo(item.id, signal), [item.id]);
  const videoResult = useFieldRequest(video ? loadVideo : null);
  return (
    <div className="space-y-3">
      {item.photoUrl ? (
        <button type="button" className={action} onClick={() => {
          setPhoto(true);
          photoDialog.current?.showModal();
        }}>Abrir foto</button>
      ) : <p>Ocorrência sem foto.</p>}
      <dialog ref={photoDialog} className="fixed inset-0 m-auto h-dvh max-h-none w-full max-w-none bg-slate-950 text-white">
        <div className="flex h-full flex-col gap-3 p-4">
          <button type="button" className="min-h-11 self-end rounded-lg border px-4"
            onClick={() => photoDialog.current?.close()}>Fechar foto</button>
          {photo && !photoFailed && <img src={item.photoUrl} alt="Evidência da ocorrência"
            className="min-h-0 flex-1 object-contain" onError={() => setPhotoFailed(true)} />}
          {photoFailed && <>
            <p role="alert">Não foi possível carregar a foto.</p>
            <button type="button" className="min-h-11 rounded-lg border px-4" onClick={refresh}>Atualizar evidência</button>
          </>}
        </div>
      </dialog>
      <div>
        <button type="button" className={action} onClick={() => setVideo((open) => !open)}>
          {video ? "Ocultar vídeo" : "Ver vídeo"}
        </button>
      </div>
      {video && videoResult.loading && <p role="status">Consultando vídeo…</p>}
      {video && videoResult.error && <FieldFailure retry={videoResult.retry} />}
      {video && videoResult.data && (
        videoResult.data.status === "available" && videoResult.data.video_url ? (
          <>
            <video key={videoResult.data.video_url} className="w-full rounded-lg bg-black"
              controls playsInline preload="none" src={videoResult.data.video_url}
              onError={() => setVideoFailed(true)} />
            {videoFailed && <FieldFailure retry={() => { setVideoFailed(false); videoResult.retry(); }} />}
          </>
        ) : <p>{videoResult.data.status === "requested" ? "Vídeo ainda em preparação." : "Vídeo indisponível."}</p>
      )}
    </div>
  );
}

function OccurrenceDetail({ id, back }: { id: string; back: () => void }) {
  const load = useCallback((signal: AbortSignal) => getDetectionById(id, signal), [id]);
  const detail = useFieldRequest(load);
  const [copied, setCopied] = useState<"copied" | "manual">();
  const shareUrl = new URL("/detections", window.location.origin);
  shareUrl.searchParams.set("detection_id", id);
  const item = detail.data;
  const coordinates = item && Math.abs(item.latitude) <= 90 && Math.abs(item.longitude) <= 180
    && (item.latitude !== 0 || item.longitude !== 0);
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap justify-between gap-2">
        <button type="button" className={action} onClick={back}>Voltar</button>
        {item && <button type="button" className={action} onClick={async () => {
          try { await navigator.clipboard.writeText(shareUrl.href); setCopied("copied"); }
          catch { setCopied("manual"); }
        }}>Copiar link</button>}
      </div>
      {copied === "copied" && <p role="status">Link copiado. A abertura exige acesso ao SAÍRA.</p>}
      {copied === "manual" && <label>Copie o link da ocorrência
        <input readOnly className={fieldInput} value={shareUrl.href} onFocus={(event) => event.currentTarget.select()} />
      </label>}
      {detail.loading && <p role="status">Carregando ocorrência…</p>}
      {detail.error && <FieldFailure retry={detail.retry} />}
      {item && (
        <>
          <div className={`${fieldCard} space-y-2 break-words`}>
            <p className="font-semibold">{item.status}</p>
            <p>{fieldDate(item.timestamp)} (Recife)</p>
            <p className="font-bold">{item.logradouro || "Endereço sem registro"}</p>
            <p>{[item.bairro, item.rpa, item.cameraName].filter(Boolean).join(" · ")}</p>
            {coordinates && <a className={action} href={`https://www.google.com/maps/dir/?api=1&destination=${item.latitude},${item.longitude}`}
              target="_blank" rel="noreferrer">Abrir mapa</a>}
          </div>
          <OccurrenceMedia item={item} refresh={detail.retry} />
        </>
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
    <FieldLayout title={id ? "Ocorrência" : "Ocorrências"}>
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
