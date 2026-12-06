import { useCallback, useRef, useState } from "react";
import { Camera, RefreshCw } from "lucide-react";
import { getCameraStatuses, getLatestCameraImageFromFolder, type CameraFieldStatus } from "../../services/cameraService";
import {
  fieldCard, fieldDate, fieldWhen, FieldFailure, FieldHeader, FieldLayout, FieldSkeleton, StatusPill, useFieldRequest,
  type Tone,
} from "./FieldLayout";

const STATE: Record<CameraFieldStatus["state"], { label: string; tone: Tone; bar: string }> = {
  online: { label: "No ar", tone: "green", bar: "bg-[#22c55e]" },
  offline: { label: "Sem comunicação", tone: "red", bar: "bg-[#ef4444]" },
  paused: { label: "Pausada", tone: "gray", bar: "bg-[#9ca3af]" },
  unknown: { label: "Sem leitura recente", tone: "orange", bar: "bg-[#f97316]" },
};
const ORDER: CameraFieldStatus["state"][] = ["online", "offline", "unknown", "paused"];
// Na grade, o que precisa de atenção vem primeiro.
const SORT: CameraFieldStatus["state"][] = ["offline", "unknown", "online", "paused"];

/** Cartão da câmera: a última imagem só é buscada quando a pessoa toca (economia de 4G). */
function CameraTile({ camera }: { camera: CameraFieldStatus }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const loadImage = useCallback((signal: AbortSignal) => getLatestCameraImageFromFolder(camera.id, signal), [camera.id]);
  const image = useFieldRequest(open ? loadImage : null);
  const state = STATE[camera.state];
  return (
    <li className="min-w-0">
      <button type="button" aria-label={`Abrir última imagem de ${camera.name}`}
        onClick={() => { setImageFailed(false); setOpen(true); dialog.current?.showModal(); }}
        className="flex h-full w-full flex-col overflow-hidden rounded-2xl bg-white text-left shadow-sm active:scale-[0.98]">
        <span className="relative flex h-24 w-full items-center justify-center bg-[#e5e7eb] text-[#6b7280]">
          <span className="mt-6 flex flex-col items-center gap-1 text-sm font-medium"><Camera size={22} aria-hidden="true" />Ver imagem</span>
          <StatusPill label={state.label} tone={state.tone} className="absolute left-2 top-2 max-w-[calc(100%-1rem)]" />
        </span>
        <span className="block w-full px-2.5 pb-3 pt-2">
          <span className="block truncate text-sm font-semibold">{camera.name}</span>
          <span className="block text-sm text-[#6b7280]">
            {camera.checked_at ? `Checada ${fieldWhen(camera.checked_at).toLowerCase()}` : [camera.bairro, camera.rpa].filter(Boolean).join(" · ") || "Sem checagem"}
          </span>
        </span>
      </button>
      <dialog ref={dialog} aria-label={`Última imagem de ${camera.name}`} onClose={() => setOpen(false)}
        className="fixed inset-0 m-auto h-dvh max-h-none w-full max-w-none bg-[#0d0d0d] text-white backdrop:bg-black">
        <div className="flex h-full flex-col gap-3 p-4">
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0">
              <p className="truncate font-semibold">{camera.name}</p>
              <p className="text-sm text-[#a3a3a3]">{state.label}</p>
            </div>
            <button type="button" className="min-h-11 shrink-0 rounded-full bg-[#262626] px-4 text-sm font-semibold"
              onClick={() => dialog.current?.close()}>Fechar</button>
          </div>
          {image.loading && <FieldSkeleton label="Consultando última imagem…" rows={1} className="aspect-video" />}
          {(image.error || imageFailed) && (
            <div className="space-y-2">
              <p role="alert">Não foi possível carregar a imagem.</p>
              <button type="button" className="min-h-11 rounded-full bg-[#262626] px-4 text-sm font-semibold"
                onClick={() => { setImageFailed(false); image.retry(); }}>Tentar novamente</button>
            </div>
          )}
          {image.data?.image_url && !imageFailed && (
            <figure className="flex min-h-0 flex-1 flex-col gap-2">
              <img src={image.data.image_url} alt={`Última imagem de ${camera.name}`}
                className="min-h-0 flex-1 rounded-xl object-contain" onError={() => setImageFailed(true)} />
              <figcaption className="text-sm text-[#a3a3a3]">Registro da imagem: {fieldDate(image.data.captured_at)} (Recife)</figcaption>
            </figure>
          )}
          {image.data && !image.data.image_url && <p>Sem foto disponível.</p>}
        </div>
      </dialog>
    </li>
  );
}

export default function FieldCameras() {
  const list = useFieldRequest(getCameraStatuses);
  const cameras = list.data ?? [];
  const counts = ORDER.map((key) => ({ key, n: cameras.filter((c) => c.state === key).length })).filter((c) => c.n);
  const online = cameras.filter((c) => c.state === "online").length;
  return (
    <FieldLayout header={(
      <FieldHeader>
        <div className="flex items-center justify-between gap-3">
          <h1 className="text-[22px] font-bold">Câmeras</h1>
          <button type="button" onClick={list.retry} disabled={list.loading}
            className="inline-flex min-h-11 items-center gap-2 rounded-full bg-[#ccff33] px-4 text-sm font-semibold text-[#1a1a1a] disabled:opacity-60">
            <RefreshCw size={16} aria-hidden="true" className={list.loading ? "animate-spin" : ""} />Atualizar status
          </button>
        </div>
        {cameras.length > 0 && (
          <div className="mt-4 space-y-2">
            <p className="text-sm text-[#a3a3a3]"><span className="font-semibold text-[#f5f5f5]">{online} de {cameras.length}</span> no ar</p>
            <div className="flex h-2 gap-0.5 overflow-hidden rounded-full" aria-hidden="true">
              {counts.map(({ key, n }) => <span key={key} className={STATE[key].bar} style={{ flex: n }} />)}
            </div>
            <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-[#a3a3a3]">
              {counts.map(({ key, n }) => (
                <li key={key} className="flex items-center gap-1.5">
                  <span className={`size-2 rounded-full ${STATE[key].bar}`} aria-hidden="true" />{STATE[key].label}: {n}
                </li>
              ))}
            </ul>
          </div>
        )}
      </FieldHeader>
    )}>
      {list.loading && <FieldSkeleton label="Carregando status das câmeras…" rows={2} className="h-36" />}
      {list.error && <FieldFailure retry={list.retry} />}
      {list.data && (
        list.data.length ? (
          <ul className="grid grid-cols-2 gap-2.5">
            {[...list.data].sort((a, b) => SORT.indexOf(a.state) - SORT.indexOf(b.state))
              .map((camera) => <CameraTile key={camera.id} camera={camera} />)}
          </ul>
        ) : <p className={`${fieldCard} text-center text-sm`}>Nenhuma câmera cadastrada.</p>
      )}
    </FieldLayout>
  );
}
