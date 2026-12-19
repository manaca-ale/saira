import api from './api';
import type { PoiData as FrontendPoiData, WasteType } from './mockData';
import type { RejectionReason } from '../utils/rejectionReason';

export interface Detection {
  id: string;
  camera_id?: number;
  timestamp: string;
  logradouro?: string;
  bairro?: string;
  rpa?: string;
  latitude: number;
  longitude: number;
  waste_type?: string;
  material_type?: string;
  volume_m3?: number;
  offenders?: string;
  status: string;
  image_url?: string;
  confidence_score?: number;
  classified_at?: string | null;
  classified_by?: number | null;
  validity_comment?: string | null;
  /** Motivo da rejeição escolhido pelo operador (null = não marcado). */
  rejection_reason?: string | null;
  camera_name?: string | null;
  camera_device_id?: string | null;
  offender_types?: string[];
  /** Etiqueta do meio de transporte e fila do alerta (só ordena; null = sem etiqueta). */
  transport?: string | null;
  alert_queue?: string | null;
}

export type ClassifyStatus = "Confirmado" | "Rejeitado" | "Indeterminado";

export type PoiData = FrontendPoiData;

export interface DetectionSearchParams {
  skip?: number;
  limit?: number;
  rpa?: string | string[];
  status?: string | string[];
  start_date?: string;
  end_date?: string;
  bairro?: string;
  logradouro?: string;
  waste_type?: WasteType | WasteType[];
  volume_min?: number;
  volume_max?: number;
  has_offender?: boolean;
  has_manual_offender?: boolean;
  camera_id?: number;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
}

interface DetectionSearchApiResponse {
  items: Detection[];
  total: number;
  skip: number;
  limit: number;
}

export interface PaginatedDetections {
  items: PoiData[];
  total: number;
  skip: number;
  limit: number;
}

export interface DetectionAnalyzedFrame {
  frame_name: string;
  image_url: string;
  is_default: boolean;
}

export interface DetectionAnalyzedFramesResponse {
  detection_id: string;
  selected_frame_name?: string | null;
  frames: DetectionAnalyzedFrame[];
}

export type DetectionVideoStatus = 'none' | 'requested' | 'available' | 'unavailable';

export interface DetectionVideoResponse {
  detection_id: string;
  event_ref?: string | null;
  status: DetectionVideoStatus;
  video_url?: string | null;
  requested_at?: string | null;
}

function normalizeImageUrl(url?: string | null): string {
  if (!url) return '';
  // Local uploads → same-origin proxy via /uploads/ → esp32-server:5000
  const uploadsMatch = url.match(/(\/uploads\/.+)/);
  if (uploadsMatch) return uploadsMatch[1];
  // S3 images → same-origin proxy via /s3-images/{key} → S3 bucket
  const s3Match = url.match(/https?:\/\/[^/]+\.s3\.[^/]+\.amazonaws\.com\/(.+)/);
  if (s3Match) return `/s3-images/${s3Match[1]}`;
  return url;
}

function toNumber(value: unknown, fallback = 0): number {
  const parsed =
    typeof value === 'number'
      ? value
      : typeof value === 'string'
        ? Number.parseFloat(value)
        : Number.NaN;
  return Number.isFinite(parsed) ? parsed : fallback;
}

function normalizeWasteType(raw?: string): WasteType {
  const value = (raw || '').trim().toLowerCase();
  if (value === 'lixo domiciliar' || value === 'household waste') return 'Lixo domiciliar';
  if (value === 'poda' || value === 'pruning') return 'Poda';
  if (value === 'plastico' || value === 'plástico' || value === 'plastic') return 'Plástico';
  if (value === 'entulho' || value === 'construcao' || value === 'construção' || value === 'debris') return 'Entulho';
  if (value.includes('residuo') || value.includes('resíduo') || value.includes('lixo') || value === 'solid waste')
    return 'Lixo domiciliar';
  return 'Entulho';
}

function normalizeStatus(raw?: string): FrontendPoiData['status'] {
  const value = (raw || '').trim().toLowerCase();
  if (value === 'confirmado') return 'Confirmado';
  if (value === 'rejeitado') return 'Rejeitado';
  if (value === 'indeterminado') return 'Indeterminado';
  return 'Pendente';
}

function normalizeStatusFilter(raw?: string): string | undefined {
  const value = (raw || '').trim().toLowerCase();
  if (!value) return undefined;
  if (value === 'pendente') return 'Pendente';
  if (value === 'confirmado') return 'Confirmado';
  if (value === 'rejeitado') return 'Rejeitado';
  if (value === 'indeterminado') return 'Indeterminado';
  return raw;
}

function normalizeWasteTypeFilter(raw: string): string {
  const value = raw.trim().toLowerCase();
  if (value === 'plástico' || value === 'plastico') return 'plastico';
  if (value === 'lixo domiciliar') return 'lixo domiciliar';
  if (value === 'poda') return 'poda';
  if (value === 'entulho') return 'entulho';
  return value;
}

function ensureStringArray(value?: string | string[]): string[] | undefined {
  if (!value) return undefined;
  return Array.isArray(value) ? value.filter(Boolean) : [value];
}

function toCsv(values?: string[]): string | undefined {
  if (!values || values.length === 0) return undefined;
  return values.join(',');
}

function toFrontendFormat(d: Detection): PoiData {
  return {
    id: d.id,
    bairro: d.bairro || '',
    logradouro: d.logradouro || '',
    rpa: d.rpa,
    latitude: toNumber(d.latitude),
    longitude: toNumber(d.longitude),
    timestamp: d.timestamp,
    wasteType: normalizeWasteType(d.waste_type),
    volume: toNumber(d.volume_m3),
    status: normalizeStatus(d.status),
    photoUrl: normalizeImageUrl(d.image_url),
    hasOffender: !!d.offenders,
    validityComment: d.validity_comment ?? undefined,
    rejectionReason: d.rejection_reason ?? null,
    offenderTypes: d.offender_types ?? [],
    cameraId: d.camera_id,
    cameraName: d.camera_name ?? undefined,
    cameraDeviceId: d.camera_device_id ?? undefined,
    transport: d.transport ?? null,
    alertQueue: d.alert_queue ?? null,
  };
}

export async function getDetections(params?: {
  skip?: number;
  limit?: number;
  rpa?: string;
  status?: string;
  start_date?: string;
  end_date?: string;
  bairro?: string;
}): Promise<PoiData[]> {
  const safeLimit = Math.min(Math.max(params?.limit ?? 100, 1), 100);
  const queryParams = {
    skip: params?.skip ?? 0,
    limit: safeLimit,
    rpa: params?.rpa,
    status_filter: normalizeStatusFilter(params?.status),
    start_date: params?.start_date,
    end_date: params?.end_date,
    bairro: params?.bairro,
  };

  const response = await api.get('/detections/', { params: queryParams });
  return response.data.map(toFrontendFormat);
}

export async function searchDetections(params?: DetectionSearchParams, signal?: AbortSignal): Promise<PaginatedDetections> {
  const safeLimit = Math.min(Math.max(params?.limit ?? 10, 1), 100);
  const statusValues = ensureStringArray(params?.status)?.map((value) =>
    normalizeStatusFilter(value) ?? value,
  );
  const wasteTypeValues = ensureStringArray(params?.waste_type as string | string[] | undefined)
    ?.map(normalizeWasteTypeFilter);

  const queryParams = {
    skip: params?.skip ?? 0,
    limit: safeLimit,
    rpa: toCsv(ensureStringArray(params?.rpa)),
    status_filter: toCsv(statusValues),
    start_date: params?.start_date,
    end_date: params?.end_date,
    bairro: params?.bairro,
    logradouro: params?.logradouro,
    waste_type: toCsv(wasteTypeValues),
    volume_min: params?.volume_min,
    volume_max: params?.volume_max,
    has_offender: params?.has_offender,
    has_manual_offender: params?.has_manual_offender,
    camera_id: params?.camera_id,
    sort_by: params?.sort_by,
    sort_order: params?.sort_order,
  };

  const response = await api.get<DetectionSearchApiResponse>('/detections/search', { params: queryParams, signal });
  return {
    items: response.data.items.map(toFrontendFormat),
    total: response.data.total,
    skip: response.data.skip,
    limit: response.data.limit,
  };
}

interface GetAllDetectionsParams extends DetectionSearchParams {
  pageSize?: number;
  maxRecords?: number;
}

export async function getAllDetections(params?: GetAllDetectionsParams): Promise<PoiData[]> {
  const pageSize = Math.min(Math.max(params?.pageSize ?? 100, 1), 100);
  const maxRecords = Math.max(params?.maxRecords ?? 10000, pageSize);
  const { pageSize: _pageSize, maxRecords: _maxRecords, ...searchParams } = params ?? {};
  const all: PoiData[] = [];
  let skip = 0;

  while (all.length < maxRecords) {
    const page = await searchDetections({
      ...searchParams,
      skip,
      limit: pageSize,
    });

    all.push(...page.items);

    if (page.items.length < pageSize || all.length >= page.total) {
      break;
    }

    skip += pageSize;
  }

  return all.slice(0, maxRecords);
}

export interface DetectionFilterOptions {
  bairros: string[];
  logradouros: string[];
}

export async function getFilterOptions(): Promise<DetectionFilterOptions> {
  const response = await api.get<DetectionFilterOptions>('/detections/filter-options');
  return {
    bairros: response.data.bairros ?? [],
    logradouros: response.data.logradouros ?? [],
  };
}

export async function getDetectionById(id: string, signal?: AbortSignal): Promise<PoiData> {
  const response = await api.get<Detection>(`/detections/${id}`, { signal });
  return toFrontendFormat(response.data);
}

export async function updateDetectionStatus(id: string, status: string): Promise<Detection> {
  const response = await api.patch(`/detections/${id}`, { status });
  return response.data;
}

export async function updateDetectionImage(id: string, image_url: string): Promise<Detection> {
  const response = await api.patch(`/detections/${id}`, { image_url });
  return response.data;
}

export async function getDetectionAnalyzedFrames(id: string): Promise<DetectionAnalyzedFramesResponse> {
  const response = await api.get<DetectionAnalyzedFramesResponse>(`/detections/${id}/analyzed-frames`);
  return {
    ...response.data,
    frames: (response.data.frames || []).map((frame) => ({
      ...frame,
      image_url: normalizeImageUrl(frame.image_url),
    })),
  };
}

/**
 * Frames vizinhos (mesma câmera, janela de tempo em torno do frame da detecção),
 * buscados do S3 — dá contexto temporal para a rotulagem. Cai no analyzed-frames
 * no backend quando não há frame de ocorrência no S3.
 */
export async function getDetectionContextFrames(
  id: string,
  windowSeconds?: number,
): Promise<DetectionAnalyzedFramesResponse> {
  const response = await api.get<DetectionAnalyzedFramesResponse>(
    `/detections/${id}/context-frames`,
    { params: windowSeconds ? { window_seconds: windowSeconds } : undefined },
  );
  return {
    ...response.data,
    frames: (response.data.frames || []).map((frame) => ({
      ...frame,
      image_url: normalizeImageUrl(frame.image_url),
    })),
  };
}

export async function getDetectionVideo(id: string, signal?: AbortSignal): Promise<DetectionVideoResponse> {
  const response = await api.get<DetectionVideoResponse>(`/detections/${id}/video`, { signal });
  return {
    ...response.data,
    video_url: response.data.video_url ? normalizeImageUrl(response.data.video_url) : response.data.video_url,
  };
}

export async function requestDetectionVideo(id: string): Promise<DetectionVideoResponse> {
  const response = await api.post<DetectionVideoResponse>(`/detections/${id}/request-video`);
  return response.data;
}

export async function classifyDetection(
  id: string,
  status: ClassifyStatus,
  validity_comment?: string,
  rejection_reason?: RejectionReason,
): Promise<Detection> {
  const payload: {
    status: ClassifyStatus;
    validity_comment?: string;
    rejection_reason?: RejectionReason;
  } = { status };
  const trimmed = validity_comment?.trim();
  if (trimmed) {
    payload.validity_comment = trimmed;
  }
  // O motivo só existe na rejeição; o backend recusa com outro status.
  if (rejection_reason && status === "Rejeitado") {
    payload.rejection_reason = rejection_reason;
  }
  const response = await api.post(`/detections/${id}/classify`, payload);
  return response.data;
}
