import { useCallback, useState } from "react";
import { getCameraStatuses, getLatestCameraImageFromFolder, type CameraFieldStatus } from "../../services/cameraService";
import { action, fieldCard, fieldDate, FieldFailure, FieldLayout, useFieldRequest } from "./FieldLayout";

const STATE_LABELS = {
  online: "No ar",
  offline: "Sem comunicação",
  paused: "Pausada",
  unknown: "Sem leitura recente",
} satisfies Record<CameraFieldStatus["state"], string>;

function CameraCard({ camera }: { camera: CameraFieldStatus }) {
  const [showImage, setShowImage] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const loadImage = useCallback((signal: AbortSignal) => getLatestCameraImageFromFolder(camera.id, signal), [camera.id]);
  const image = useFieldRequest(showImage ? loadImage : null);
  const retry = () => {
    setImageFailed(false);
    image.retry();
  };

  return (
    <li className={`${fieldCard} space-y-2 break-words`}>
      <h2 className="font-bold">{camera.name}</h2>
      <p>{[camera.bairro, camera.rpa].filter(Boolean).join(" · ")}</p>
      <p className="font-semibold">{STATE_LABELS[camera.state]}</p>
      {camera.checked_at && <p className="text-sm text-slate-700">Última checagem: {fieldDate(camera.checked_at)} (Recife)</p>}
      <button type="button" className={action} aria-expanded={showImage}
        onClick={() => setShowImage((open) => !open)}>
        {showImage ? "Ocultar imagem" : "Abrir última imagem"}
      </button>
      {showImage && (
        <>
          {image.loading && <p role="status">Consultando última imagem…</p>}
          {(image.error || imageFailed) && <FieldFailure retry={retry} />}
          {image.data?.image_url && !imageFailed && (
            <figure>
              <img src={image.data.image_url} alt={`Última imagem de ${camera.name}`}
                className="w-full rounded-lg" onError={() => setImageFailed(true)} />
              <figcaption className="mt-1 text-sm">Registro da imagem: {fieldDate(image.data.captured_at)} (Recife)</figcaption>
            </figure>
          )}
          {image.data && !image.data.image_url && <p>Sem foto disponível.</p>}
        </>
      )}
    </li>
  );
}

function CameraStatuses() {
  const list = useFieldRequest(getCameraStatuses);
  return (
    <div className="space-y-3">
      <button className={action} type="button" onClick={list.retry} disabled={list.loading}>Atualizar status</button>
      {list.loading && <p role="status">Carregando status das câmeras…</p>}
      {list.error && <FieldFailure retry={list.retry} />}
      {list.data && (
        list.data.length ? <ul className="space-y-3">
          {list.data.map((camera) => <CameraCard key={camera.id} camera={camera} />)}
        </ul> : <p>Nenhuma câmera cadastrada.</p>
      )}
    </div>
  );
}

export default function FieldCameras() {
  return <FieldLayout title="Câmeras"><CameraStatuses /></FieldLayout>;
}
