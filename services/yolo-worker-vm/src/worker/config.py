"""Configuration for the worker (YOLO and Gemini modes)."""
import logging
import os

# Directory where esp32-server saves uploaded images.
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/app/uploads")

# Directory to persist per-device state (last_count + audits).
STATE_DIR = os.getenv("STATE_DIR", "/app/state")

# YOLO model paths.
_P1_DEFAULT_CANDIDATES = (
    "/app/models/yolov8_MDM_200_n.pt",
    "/app/models/yolov8_2142.pt",  # legacy model (fallback)
)


def _resolve_default_p1_model_path() -> str:
    for candidate in _P1_DEFAULT_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    return _P1_DEFAULT_CANDIDATES[0]


P1_MODEL_PATH = os.getenv("P1_MODEL_PATH", _resolve_default_p1_model_path())
P2_MODEL_PATH = os.getenv("P2_MODEL_PATH", "/app/models/yolov8_PeopleCar_200_n.pt")

# Detection confidence threshold (applies to YOLO detectors).
CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.25"))

# Inference mode:
#   yolo   -> YOLO only (legacy behavior)
#   shadow -> YOLO persists detections, Gemini runs only for audit/metrics
#   gemini -> Gemini persists detections
AI_MODE = os.getenv("AI_MODE", "yolo").strip().lower()
if AI_MODE not in {"yolo", "shadow", "gemini"}:
    logging.getLogger(__name__).warning("Invalid AI_MODE=%s. Falling back to 'yolo'.", AI_MODE)
    AI_MODE = "yolo"

# PostgreSQL connection string (sync - psycopg2).
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@db:5432/saira_db",
)

# Base URL of the esp32-server (used to build image_url for the frontend).
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:5002")

# How often to scan the uploads directory for new images (seconds).
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "10"))

# Prometheus metrics endpoint exposed by the worker process.
WORKER_METRICS_ENABLED = os.getenv("WORKER_METRICS_ENABLED", "true").strip().lower() in ("true", "1", "yes")
WORKER_METRICS_HOST = os.getenv("WORKER_METRICS_HOST", "0.0.0.0").strip()
WORKER_METRICS_PORT = int(os.getenv("WORKER_METRICS_PORT", "9108"))

# Processed images strategy:
#   "two_folders" - move to ocorrencias/ or sem_ocorrencia/ based on detection outcome (default)
#   "marker"      - create .jpg.processed sibling file (legacy)
PROCESSED_STRATEGY = os.getenv("PROCESSED_STRATEGY", "two_folders")

# Event coalescing window: when a detection is about to be persisted, if the
# same camera already has a detection within this many minutes, reuse that
# detection_id (merge frames + upgrade fields) instead of creating a new row.
# Set to 0 to disable coalescing entirely (every window becomes a new detection).
EVENT_WINDOW_MIN = int(os.getenv("EVENT_WINDOW_MIN", "10"))

# Event-driven devices (Pi relay with on-device motion gate): these devices
# upload frames tagged with an event_id and the esp32-server writes a JSON
# manifest per event. The worker processes the manifest's frame set the
# moment the event closes (skipping _collect_time_windows entirely), cutting
# disposal->detection latency from the fixed 120s window to ~one poll cycle.
EVENT_DRIVEN_DEVICES = {
    d.strip()
    for d in os.getenv("EVENT_DRIVEN_DEVICES", "").split(",")
    if d.strip()
}
# Manifest stuck in state=open with no update for this long is treated as
# closed (device died mid-event / lost end-frame).
EVENT_STALE_SECONDS = int(os.getenv("EVENT_STALE_SECONDS", "180"))
# Events with fewer resolved frames than this skip Gemini (GC only).
EVENT_MIN_FRAMES = int(os.getenv("EVENT_MIN_FRAMES", "3"))
# Processed event manifests older than this (s) move to events/arquivo/AAAAMM so
# the per-cycle glob does not grow forever (31,943 manifests = 0.85 s per glob on
# pi-cam-001 in 2026-11). Checked at most once an hour per device. 0 disables.
EVENT_MANIFEST_ARCHIVE_AFTER_SECONDS = int(os.getenv("EVENT_MANIFEST_ARCHIVE_AFTER_SECONDS", "0"))
# Frames of an event-driven device not referenced by any pending manifest
# (heartbeats, late spool retries) are marked processed without Gemini calls
# once older than this grace period.
ORPHAN_GRACE_SECONDS = int(os.getenv("ORPHAN_GRACE_SECONDS", "300"))

# Redis connection string (used for real-time notifications via SSE).
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Master switch - set WORKER_ENABLED=false to keep the container alive but idle.
WORKER_ENABLED = os.getenv("WORKER_ENABLED", "true").strip().lower() not in ("false", "0", "no")

# Google Drive daily sync settings.
GDRIVE_ENABLED = os.getenv("GDRIVE_ENABLED", "false").strip().lower() in ("true", "1", "yes")
GDRIVE_FOLDER_ID = os.getenv("GDRIVE_FOLDER_ID", "")
GDRIVE_SA_KEY_PATH = os.getenv("GDRIVE_SA_KEY_PATH", "/app/gdrive-sa-key.json")
GDRIVE_SYNC_HOUR = int(os.getenv("GDRIVE_SYNC_HOUR", "3"))  # 03:00 Brasilia by default

# esp32-server base URL - used to trigger history bulk-upload after detection.
ESP32_SERVER_URL = os.getenv("ESP32_SERVER_URL", "").strip().rstrip("/")
# Token de serviço do esp32-server (X-Admin-Token); vazio = não manda.
ESP32_ADMIN_TOKEN = os.getenv("ESP32_ADMIN_TOKEN", "").strip()

# Mock mode - set MOCK_MODE=true to run without real YOLO model files.
MOCK_MODE = os.getenv("MOCK_MODE", "false").strip().lower() in ("true", "1", "yes")

# Gemini settings.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
# Vertex AI (keyless via Workload Identity Federation). When true, the worker
# authenticates to Gemini through Vertex (Cloud Billing pay-as-you-go) instead
# of an AI Studio API key. project/location come from env (location "global").
# Ported from prod (main 788ed7e) so test mirrors prod; activation is via the
# server .env (GEMINI_USE_VERTEX=true + GCP_PROJECT). Default off keeps the
# AI Studio key path until the WIF cred-config is wired.
GEMINI_USE_VERTEX = os.getenv("GEMINI_USE_VERTEX", "false").strip().lower() in ("true", "1", "yes")
GCP_PROJECT = os.getenv("GCP_PROJECT", os.getenv("GOOGLE_CLOUD_PROJECT", "")).strip()
GCP_LOCATION = os.getenv("GCP_LOCATION", os.getenv("GOOGLE_CLOUD_LOCATION", "global")).strip()
# Fallback Vertex region used ONLY when the primary GCP_LOCATION returns 429
# RESOURCE_EXHAUSTED. The `global` endpoint pools capacity via Dynamic Shared
# Quota and can throttle project-wide during congestion (incident 2026-07-16);
# a regional endpoint has separate capacity. Empty (or == GCP_LOCATION) disables
# the fallback. See detector_gemini._call_model.
GCP_LOCATION_FALLBACK = os.getenv("GCP_LOCATION_FALLBACK", "us-central1").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
GEMINI_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
GEMINI_MAX_RETRIES = int(os.getenv("GEMINI_MAX_RETRIES", "2"))
GEMINI_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.0"))
GEMINI_MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "4096"))
GEMINI_SEQUENCE_SIZE = int(os.getenv("GEMINI_SEQUENCE_SIZE", "5"))
GEMINI_SEQUENCE_MAX_SPAN_SECONDS = int(os.getenv("GEMINI_SEQUENCE_MAX_SPAN_SECONDS", "4"))
GEMINI_ENABLE_BATCH = os.getenv("GEMINI_ENABLE_BATCH", "false").strip().lower() in ("true", "1", "yes")
GEMINI_DRY_RUN = os.getenv("GEMINI_DRY_RUN", "false").strip().lower() in ("true", "1", "yes")
GEMINI_MAX_PAYLOAD_BYTES = int(os.getenv("GEMINI_MAX_PAYLOAD_BYTES", "8000000"))
GEMINI_CASCADE_ENABLED = os.getenv("GEMINI_CASCADE_ENABLED", "false").strip().lower() in ("true", "1", "yes")
GEMINI_CASCADE_WINDOW_SECONDS = int(os.getenv("GEMINI_CASCADE_WINDOW_SECONDS", "120"))
GEMINI_CASCADE_MAX_FRAMES = int(os.getenv("GEMINI_CASCADE_MAX_FRAMES", "12"))
GEMINI_CASCADE_MIN_FRAMES = int(os.getenv("GEMINI_CASCADE_MIN_FRAMES", "6"))
GEMINI_AGENT1_MODEL = os.getenv("GEMINI_AGENT1_MODEL", GEMINI_MODEL).strip()
GEMINI_AGENT1_TIMEOUT_SECONDS = int(os.getenv("GEMINI_AGENT1_TIMEOUT_SECONDS", str(GEMINI_TIMEOUT_SECONDS)))
GEMINI_AGENT1_TRIGGER_MIN_CONFIDENCE = int(os.getenv("GEMINI_AGENT1_TRIGGER_MIN_CONFIDENCE", "85"))
GEMINI_AGENT1_MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_AGENT1_MAX_OUTPUT_TOKENS", "4096"))
GEMINI_AGENT1_THINKING_BUDGET = int(os.getenv("GEMINI_AGENT1_THINKING_BUDGET", "2048"))
# Detail (Agent-2) on Gemini 3 models: reasoning level and media resolution.
# Empty = do not send the parameter (historical behaviour; gemini-2.5-flash reasons
# by default). gemini-3.5-flash-lite — where gemini-2.5-flash requests are routed
# from 2026-12-01 — does NOT reason by default: in campaign 53 the unchanged request
# dropped detail recall from 15/19 to 9/19 on pi-cam-001, and thinking_level=high with
# media_resolution=low brought it back to 15/19 with fewer false positives.
# Values: thinking minimal|low|medium|high; media low|medium|high.
# With thinking on, keep GEMINI_MAX_OUTPUT_TOKENS >= 8192 and GEMINI_TIMEOUT_SECONDS >= 90.
GEMINI_DETAIL_THINKING_LEVEL = os.getenv("GEMINI_DETAIL_THINKING_LEVEL", "").strip().lower()
GEMINI_DETAIL_MEDIA_RESOLUTION = os.getenv("GEMINI_DETAIL_MEDIA_RESOLUTION", "").strip().lower()
# Gate (Agent-1) on Gemini 3 models: same two knobs. Empty = do not send (historical
# behaviour: thinking comes from GEMINI_AGENT1_THINKING_BUDGET). When the level is set,
# the budget is NOT sent (the API rejects both together).
GEMINI_AGENT1_THINKING_LEVEL = os.getenv("GEMINI_AGENT1_THINKING_LEVEL", "").strip().lower()
GEMINI_AGENT1_MEDIA_RESOLUTION = os.getenv("GEMINI_AGENT1_MEDIA_RESOLUTION", "").strip().lower()
# Gate prompt variant, applied only on the V1 ("current") gate path. "v1p" = V1 with ONE
# change of meaning: the deposit does not require a vehicle (on foot, wheelbarrow, cart).
# Campaign 54: with the literal V1 the Gemini 3 models miss on-foot deposits ("no vehicle
# is stopped"); v1p keeps the V1 schema and post-rule. Empty = V1 unchanged.
GEMINI_GATE_PROMPT_VARIANT = os.getenv("GEMINI_GATE_PROMPT_VARIANT", "").strip().lower()
if GEMINI_GATE_PROMPT_VARIANT not in ("", "v1p"):
    logging.getLogger(__name__).warning(
        "Invalid GEMINI_GATE_PROMPT_VARIANT=%s. Falling back to the V1 prompt.",
        GEMINI_GATE_PROMPT_VARIANT,
    )
    GEMINI_GATE_PROMPT_VARIANT = ""

# --- Gemini circuit breaker (G2, resilience) --------------------------------
# During a 429/RESOURCE_EXHAUSTED storm each window otherwise pays up to
# 3 attempts x 2 regions of blocking requests + backoff sleeps on the single
# processing thread, which is what turned the 2026-07-23 throttle into an ~8h
# backlog. The breaker trips after GEMINI_BREAKER_THRESHOLD exhausted failures
# within GEMINI_BREAKER_WINDOW_SECONDS and short-circuits Gemini calls for
# GEMINI_BREAKER_COOLDOWN_SECONDS (fail-fast → window kept for retry, no
# hammering). After cooldown a single probe call decides close vs reopen.
GEMINI_BREAKER_ENABLED = os.getenv("GEMINI_BREAKER_ENABLED", "true").strip().lower() in ("true", "1", "yes")
GEMINI_BREAKER_THRESHOLD = int(os.getenv("GEMINI_BREAKER_THRESHOLD", "5"))
GEMINI_BREAKER_WINDOW_SECONDS = int(os.getenv("GEMINI_BREAKER_WINDOW_SECONDS", "60"))
GEMINI_BREAKER_COOLDOWN_SECONDS = int(os.getenv("GEMINI_BREAKER_COOLDOWN_SECONDS", "60"))

# --- Scan-cycle fairness & freshness (G3/G4, resilience) --------------------
# Fairness: cap how many windows a single camera may process per scan cycle so a
# backlogged camera cannot monopolise the single-threaded loop and starve the
# others (esp32_002 starved esp32_003 for hours on 2026-07-23). Newest windows
# are processed first. 0 disables the cap (process every pending window).
MAX_WINDOWS_PER_DEVICE_PER_CYCLE = int(os.getenv("MAX_WINDOWS_PER_DEVICE_PER_CYCLE", "30"))
# Freshness: frames older than this are marked seen (moved to sem_ocorrencia)
# WITHOUT a Gemini call, so a throttle-induced backlog does not get reprocessed
# forever. "Flagrante em tempo real" — a frame from hours ago has no operational
# value. 0 disables (keep the legacy behaviour of processing all ages).
MAX_FRAME_AGE_SECONDS = int(os.getenv("MAX_FRAME_AGE_SECONDS", "0"))
# Devices with no active camera (inactive or never registered) are skipped by the
# scan, but their uploads keep piling up on disk (esp32_002: 14 GB in Oct/2026).
# Raw frames older than this go to sem_ocorrencia without any AI call, and the
# daily S3 sync removes them from the disk. 0 disables (legacy behaviour).
INACTIVE_DEVICE_MAX_FRAME_AGE_SECONDS = int(os.getenv("INACTIVE_DEVICE_MAX_FRAME_AGE_SECONDS", "0"))

# Number of interior ("mid") frames sent to the Agent-1 gate, evenly spaced across
# the window (in addition to first + last). Brief on-foot dumps (arrive-deposit-leave
# within one motion burst) are easily missed by sparse sampling: the deposition act
# can sit between sampled frames, so the gate sees only the static object afterwards
# and reads the person as a passer-by. More evenly-spaced mids raise the chance the
# crouch/deposit frames land in the window. Default 3 preserves the legacy 25/50/75%
# behavior; gate runs on flash-lite so extra frames are cheap. Override per-deploy.
GEMINI_GATE_MID_FRAMES = int(os.getenv("GEMINI_GATE_MID_FRAMES", "3"))

# Conditional gate re-vote. Flash-Lite is non-deterministic and occasionally hedges
# a real on-foot deposit to PARKED/passing on a single call (observed 2026-06-20
# 10:36 & 13:31 — offline the same window triggers 3-5/5). When enabled, a single
# NEGATIVE gate call that looks like a borderline "maybe a deposit" (new object on
# the ground, pile-related person posture, or gray-zone confidence) is re-run ONCE;
# if the re-vote triggers, the cascade escalates (OR logic). Clear negatives (EMPTY,
# pure passing, collection) are NOT re-voted, so cost stays ~one extra flash-lite
# call on ambiguous events only (detail/Agent-2 dominates cost). Default OFF.
GEMINI_GATE_REVOTE_ENABLED = os.getenv("GEMINI_GATE_REVOTE_ENABLED", "false").strip().lower() in ("true", "1", "yes")
# Confidence floor for the gray-zone re-vote trigger (a negative with conf in
# [floor, effective_threshold) is borderline). 0 disables the gray-zone path.
GEMINI_GATE_REVOTE_CONF_MIN = int(os.getenv("GEMINI_GATE_REVOTE_CONF_MIN", "40"))

# Dual gate (full-frame + pile-crop) — runs Agent-1 a SECOND time on a crop of the
# pile zone (cameras.pile_zone_polygon) and escalates if EITHER pass triggers.
# Catches small/zoom-dependent dumps (handcart) that the full frame misses, while the
# full frame keeps the context-dependent ones. Campaign 19: 92% TP recall / 15%
# baseline for esp32_002 (vs 76%/13% full-only). Scoped per-device; default OFF.
GEMINI_GATE_PILECROP_ENABLED = os.getenv("GEMINI_GATE_PILECROP_ENABLED", "false").strip().lower() in ("true", "1", "yes")
GATE_PILECROP_DEVICES = {
    d.strip().lower()
    for d in os.getenv("GATE_PILECROP_DEVICES", "esp32_002").split(",")
    if d.strip()
}
GEMINI_GATE_PILECROP_UPSCALE = int(os.getenv("GEMINI_GATE_PILECROP_UPSCALE", "2"))

# Detail-side pile-crop augmentation (Agent-2). Adds N hi-res crops of the pile
# zone alongside the standard 48 global frames, plus a per-camera prompt
# (MANGABEIRA_E_WITH_PILECROPS). Campaign 24 (2026-05-30) result for esp32_002:
# recall 91.7% (matches V1 baseline), specificity 35% (1.6× the 21% of V1),
# accuracy 67.5% (vs 53.8% V1). +30% input tokens (~$0.015/event vs $0.010).
# Scoped per-device via DETAIL_PILECROP_DEVICES; default OFF.
GEMINI_DETAIL_PILECROP_ENABLED = os.getenv("GEMINI_DETAIL_PILECROP_ENABLED", "false").strip().lower() in ("true", "1", "yes")
DETAIL_PILECROP_DEVICES = {
    d.strip().lower()
    for d in os.getenv("DETAIL_PILECROP_DEVICES", "esp32_002").split(",")
    if d.strip()
}
GEMINI_DETAIL_PILECROP_UPSCALE = int(os.getenv("GEMINI_DETAIL_PILECROP_UPSCALE", "2"))
GEMINI_DETAIL_PILECROP_N_FRAMES = int(os.getenv("GEMINI_DETAIL_PILECROP_N_FRAMES", "12"))

# Crop-to-zone (SUBSTITUTIVE, not additive like pile-crop above). For the listed
# devices, the gate AND detail receive ONLY the pile_zone bbox crop (upscaled)
# instead of the full frame — so the model never sees out-of-zone distractors
# (e.g. a public trash bin the model relativizes as "lixeira"). The ORIGINAL
# frames are kept for evidence/image_url. Reuses _pile_bbox + _make_pile_crops.
# Scoped per-device; default OFF (prod unaffected).
CROP_TO_ZONE_DEVICES = {
    d.strip().lower()
    for d in os.getenv("CROP_TO_ZONE_DEVICES", "").split(",")
    if d.strip()
}
CROP_TO_ZONE_UPSCALE = int(os.getenv("CROP_TO_ZONE_UPSCALE", "2"))

# -----------------------------------------------------------------------------
# Sliding-window SHADOW A/B (Camp 36, 2026-06-05). Runs an overlapping sliding
# window (window_s, stride) alongside the live fixed-window pipeline and ONLY
# LOGS what it would do — never creates detections/notifications nor mutates the
# prod cascade state / BGSUB baseline. Goal: measure FP/latency of the sliding
# strategy WITH the real BGSUB pre-filter, on live data, to compare vs the fixed
# pipeline. BGSUB suppresses empty windows BEFORE the gate, so the extra Gemini
# cost is proportional to scene activity (near-zero on idle cameras).
# Offline sim (camp 36) picked slide_120/stride60 as the best latency↔FP Pareto.
# Decisions persisted to STATE_DIR/sliding_shadow_audit/{date}/{device}.jsonl
# (survives container recreate — same pattern as DINOv2 shadow). Default OFF.
GEMINI_SLIDING_SHADOW_ENABLED = os.getenv("GEMINI_SLIDING_SHADOW_ENABLED", "false").strip().lower() in ("true", "1", "yes")
SLIDING_SHADOW_DEVICES = {
    d.strip().lower()
    for d in os.getenv("SLIDING_SHADOW_DEVICES", "esp32_002").split(",")
    if d.strip()
}
GEMINI_SLIDING_WINDOW_SECONDS = int(os.getenv("GEMINI_SLIDING_WINDOW_SECONDS", "120"))
GEMINI_SLIDING_STRIDE_SECONDS = int(os.getenv("GEMINI_SLIDING_STRIDE_SECONDS", "60"))
GEMINI_SLIDING_MIN_FRAMES = int(os.getenv("GEMINI_SLIDING_MIN_FRAMES", "12"))
GEMINI_SLIDING_MAX_FRAMES = int(os.getenv("GEMINI_SLIDING_MAX_FRAMES", "24"))
# Coalescing window for operator-facing FP counting (mirrors EVENT_WINDOW_MIN).
GEMINI_SLIDING_COALESCE_SECONDS = int(os.getenv("GEMINI_SLIDING_COALESCE_SECONDS", "600"))

# -----------------------------------------------------------------------------
# SHADOW de MODELO (Camp 47, 2026-07-22). Roda um cascade Gemini-3.1-flash-lite
# PARALELO (gate+detail, prompt g3 recall-first, media_resolution=low,
# thinking_level=high) alongside a prod, SÓ LOGA a decisão (persist=False) — nunca
# cria detecção/notificação. Objetivo: comparar 2.5 (prod) vs 3.1 em recall/FP/custo
# na pi-cam-001 antes da migração (2.5 desliga 16/out/2026). Custo isolado num
# projeto GCP dedicado via SHADOW_GEMINI_API_KEY. Audit em
# STATE_DIR/shadow_model_audit/{date}/{device}.jsonl. Default OFF.
SHADOW_MODEL_ENABLED = os.getenv("SHADOW_MODEL_ENABLED", "false").strip().lower() in ("true", "1", "yes")
SHADOW_MODEL_DEVICES = {
    d.strip().lower()
    for d in os.getenv("SHADOW_MODEL_DEVICES", "").split(",")
    if d.strip()
}
SHADOW_MODEL_GATE = os.getenv("SHADOW_MODEL_GATE", "gemini-3.1-flash-lite").strip()
SHADOW_MODEL_DETAIL = os.getenv("SHADOW_MODEL_DETAIL", "gemini-3.1-flash-lite").strip()
SHADOW_MODEL_MEDIA_RES = os.getenv("SHADOW_MODEL_MEDIA_RES", "low").strip()
SHADOW_MODEL_THINKING = os.getenv("SHADOW_MODEL_THINKING", "high").strip()
SHADOW_MODEL_PROMPT = os.getenv("SHADOW_MODEL_PROMPT", "g3").strip()
SHADOW_MODEL_MAX_OUTPUT_TOKENS = int(os.getenv("SHADOW_MODEL_MAX_OUTPUT_TOKENS", "8192"))
# Cliente dedicado (isolamento de custo): chave de API do PROJETO DEDICADO do shadow,
# ou Vertex no SHADOW_GCP_PROJECT. NUNCA a chave/projeto de produção.
SHADOW_GEMINI_API_KEY = os.getenv("SHADOW_GEMINI_API_KEY", "").strip()
SHADOW_GCP_PROJECT = os.getenv("SHADOW_GCP_PROJECT", "").strip()
SHADOW_GCP_LOCATION = os.getenv("SHADOW_GCP_LOCATION", "global").strip()

# -----------------------------------------------------------------------------
# SHADOW BEDROCK (Camp 49, 2026-07-31). Roda o candidato open-weight vencedor —
# `kimi-k2.5` em CHAMADA ÚNICA (sem gate), janela cheia a 640px q70, prompt V4
# flagrante+catador — alongside a prod, SÓ LOGA a decisão. Nunca cria detecção.
# Objetivo: verificar em tráfego real os 19/19 de recall a -9% de custo medidos no
# bench, antes da decisão de migração de 16/out/2026. Billing na conta AWS
# `codex-ops`, NÃO na GCP da Prefeitura. Audit em
# STATE_DIR/shadow_bedrock_audit/{date}/{device}.jsonl. Default OFF.
SHADOW_BEDROCK_ENABLED = os.getenv("SHADOW_BEDROCK_ENABLED", "false").strip().lower() in ("true", "1", "yes")
SHADOW_BEDROCK_DEVICES = {
    d.strip().lower()
    for d in os.getenv("SHADOW_BEDROCK_DEVICES", "").split(",")
    if d.strip()
}
# Alias do registro em detector_bedrock.MODELS (NÃO o modelId cru do Bedrock).
SHADOW_BEDROCK_ALIAS = os.getenv("SHADOW_BEDROCK_ALIAS", "kimi-k2.5").strip()
SHADOW_BEDROCK_REGION = os.getenv("SHADOW_BEDROCK_REGION", "us-east-1").strip()
SHADOW_BEDROCK_IMG_WIDTH = int(os.getenv("SHADOW_BEDROCK_IMG_WIDTH", "640"))
SHADOW_BEDROCK_IMG_QUALITY = int(os.getenv("SHADOW_BEDROCK_IMG_QUALITY", "70"))
SHADOW_BEDROCK_MAX_OUTPUT_TOKENS = int(os.getenv("SHADOW_BEDROCK_MAX_OUTPUT_TOKENS", "8192"))
# Guardrails de latência: o shadow roda INLINE na thread serial do pipeline, e o
# incidente de 23/07 (guardrails G2-G5) foi backlog por chamada lenta. Tentativas
# poucas, backoff com teto e um deadline absoluto para a chamada inteira.
SHADOW_BEDROCK_TIMEOUT_TRIES = int(os.getenv("SHADOW_BEDROCK_TIMEOUT_TRIES", "2"))
SHADOW_BEDROCK_BACKOFF_CAP_S = int(os.getenv("SHADOW_BEDROCK_BACKOFF_CAP_S", "8"))
SHADOW_BEDROCK_DEADLINE_S = int(os.getenv("SHADOW_BEDROCK_DEADLINE_S", "60"))
# Breaker local: após N falhas consecutivas, pula o shadow por um cooldown (mesma
# intenção do G2 do Gemini, sem tocar naquele caminho).
SHADOW_BEDROCK_BREAKER_FAILS = int(os.getenv("SHADOW_BEDROCK_BREAKER_FAILS", "5"))
SHADOW_BEDROCK_BREAKER_COOLDOWN_S = int(os.getenv("SHADOW_BEDROCK_BREAKER_COOLDOWN_S", "900"))

# ── Funil da campanha 54: etapas novas, todas DESLIGADAS por padrão ───────────
# Configuração congelada em benchmarks/campaigns/54-*/results/finalistas54__dev.md.
# Nada aqui muda o comportamento enquanto as chaves *_ENABLED estiverem em false.
#
# 1) Filtro antes do gate: API de Decisões (gemini-decision-1, só no AI Studio), uma
#    pergunta (`wl_v2`), os mesmos 5 frames do gate em resolução baixa. O evento segue
#    para o gate se a nota for >= GATE_PREFILTER_THRESHOLD. Falha sempre ABERTA: sem
#    chave, erro, timeout ou teto do dia estourado = o evento segue para o gate.
#    GATE_PREFILTER_LOG_ONLY=true (padrão) só registra a nota, sem barrar nada.
GATE_PREFILTER_ENABLED = os.getenv("GATE_PREFILTER_ENABLED", "false").strip().lower() in ("true", "1", "yes")
GATE_PREFILTER_DEVICES = {
    d.strip().lower()
    for d in os.getenv("GATE_PREFILTER_DEVICES", "").split(",")
    if d.strip()
}
GATE_PREFILTER_LOG_ONLY = os.getenv("GATE_PREFILTER_LOG_ONLY", "true").strip().lower() in ("true", "1", "yes")
GATE_PREFILTER_THRESHOLD = float(os.getenv("GATE_PREFILTER_THRESHOLD", "0.30"))
GATE_PREFILTER_API_KEY = os.getenv("GATE_PREFILTER_API_KEY", "").strip()
GATE_PREFILTER_ENDPOINT = os.getenv(
    "GATE_PREFILTER_ENDPOINT", "https://generativelanguage.googleapis.com/v1beta/decisions"
).strip()
GATE_PREFILTER_MODEL = os.getenv("GATE_PREFILTER_MODEL", "gemini-decision-1").strip()
GATE_PREFILTER_RESOLUTION = os.getenv("GATE_PREFILTER_RESOLUTION", "low").strip().lower()
# Roda INLINE antes do gate: uma tentativa só, timeout curto (p90 medido: ~2 s).
GATE_PREFILTER_TIMEOUT_SECONDS = int(os.getenv("GATE_PREFILTER_TIMEOUT_SECONDS", "10"))
GATE_PREFILTER_PRICE_IN_PER_1M = float(os.getenv("GATE_PREFILTER_PRICE_IN_PER_1M", "0.10"))
# Teto diário de gasto do filtro (US$). Estourou = falha aberta até o dia seguinte.
GATE_PREFILTER_DAILY_BUDGET_USD = float(os.getenv("GATE_PREFILTER_DAILY_BUDGET_USD", "1.00"))
GATE_PREFILTER_BREAKER_FAILS = int(os.getenv("GATE_PREFILTER_BREAKER_FAILS", "5"))
GATE_PREFILTER_BREAKER_COOLDOWN_S = int(os.getenv("GATE_PREFILTER_BREAKER_COOLDOWN_S", "900"))

# 2) Gate no AWS Bedrock (finalista A: Amazon Nova Lite, prompt v1p, imagens de 640 px).
#    Mesmo esquema e mesma pós-regra do gate V1. Qualquer falha do Bedrock cai no gate
#    Gemini configurado (GATE_BEDROCK_FALLBACK_GEMINI), para a janela não se perder.
#    Região e credenciais: as do cliente Bedrock do worker (SHADOW_BEDROCK_REGION, AWS_*).
GATE_BEDROCK_ENABLED = os.getenv("GATE_BEDROCK_ENABLED", "false").strip().lower() in ("true", "1", "yes")
GATE_BEDROCK_DEVICES = {
    d.strip().lower()
    for d in os.getenv("GATE_BEDROCK_DEVICES", "").split(",")
    if d.strip()
}
# Alias do registro em detector_bedrock.MODELS (NÃO o modelId cru do Bedrock).
GATE_BEDROCK_ALIAS = os.getenv("GATE_BEDROCK_ALIAS", "nova-lite").strip()
GATE_BEDROCK_PROMPT_VARIANT = os.getenv("GATE_BEDROCK_PROMPT_VARIANT", "v1p").strip().lower()
GATE_BEDROCK_IMG_WIDTH = int(os.getenv("GATE_BEDROCK_IMG_WIDTH", "640"))
GATE_BEDROCK_IMG_QUALITY = int(os.getenv("GATE_BEDROCK_IMG_QUALITY", "70"))
GATE_BEDROCK_MAX_OUTPUT_TOKENS = int(os.getenv("GATE_BEDROCK_MAX_OUTPUT_TOKENS", "2000"))
# Guardrails de latência (o gate roda na thread serial do pipeline; p90 medido: 4 s).
GATE_BEDROCK_TIMEOUT_TRIES = int(os.getenv("GATE_BEDROCK_TIMEOUT_TRIES", "2"))
GATE_BEDROCK_DEADLINE_S = int(os.getenv("GATE_BEDROCK_DEADLINE_S", "20"))
# Corte de CADA tentativa (tempo de leitura do cliente). Sem ele valiam os 60 s do shadow
# (SHADOW_BEDROCK_DEADLINE_S); 15 s é o corte do gate Gemini (GEMINI_AGENT1_TIMEOUT_SECONDS).
GATE_BEDROCK_ATTEMPT_TIMEOUT_S = int(os.getenv("GATE_BEDROCK_ATTEMPT_TIMEOUT_S", "15"))
GATE_BEDROCK_FALLBACK_GEMINI = os.getenv("GATE_BEDROCK_FALLBACK_GEMINI", "true").strip().lower() in ("true", "1", "yes")
GATE_BEDROCK_BREAKER_FAILS = int(os.getenv("GATE_BEDROCK_BREAKER_FAILS", "5"))
GATE_BEDROCK_BREAKER_COOLDOWN_S = int(os.getenv("GATE_BEDROCK_BREAKER_COOLDOWN_S", "900"))

# ── SHADOW Camp 51 Fase B (gate candidato + kimi no detail) ───────────────────
# Mede a taxa de passagem ABSOLUTA de dois gates candidatos em tráfego real — o
# número que faltava para dimensionar o custo da migração de out/2026, já que cada
# evento que passa custa uma chamada de detail ~25x mais cara que o gate.
# Audit em STATE_DIR/shadow_c51_audit/{date}/{device}.jsonl. Default OFF.
SHADOW_C51_ENABLED = os.getenv("SHADOW_C51_ENABLED", "false").strip().lower() in ("true", "1", "yes")
SHADOW_C51_DEVICES = {
    d.strip().lower()
    for d in os.getenv("SHADOW_C51_DEVICES", "").split(",")
    if d.strip()
}
# Braço A = modelo Gemini (cliente shadow dedicado). Braço B = alias de
# detector_bedrock.MODELS. Ambos com o MESMO prompt e os MESMOS bytes.
SHADOW_C51_GATE_A = os.getenv("SHADOW_C51_GATE_A", "gemini-3.1-flash-lite").strip()
SHADOW_C51_GATE_B = os.getenv("SHADOW_C51_GATE_B", "magistral-small").strip()
# g3 é obrigatório aqui: no magistral, V1=93% / g3=100% / V4=26% de recall de gate.
SHADOW_C51_GATE_PROMPT = os.getenv("SHADOW_C51_GATE_PROMPT", "g3").strip()
SHADOW_C51_DETAIL_ALIAS = os.getenv("SHADOW_C51_DETAIL_ALIAS", "kimi-k2.5").strip()
SHADOW_C51_GATE_MIDS = int(os.getenv("SHADOW_C51_GATE_MIDS", "3"))
SHADOW_C51_TRIGGER_THR = int(os.getenv("SHADOW_C51_TRIGGER_THR", "85"))
# Teto de gasto por dia (US$). Ao estourar, o shadow se cala e LOGA o corte — um
# corte silencioso faria os dados parecerem completos quando não estão.
SHADOW_C51_DAILY_BUDGET_USD = float(os.getenv("SHADOW_C51_DAILY_BUDGET_USD", "3.50"))

# Prompt version selector — "current" (V1, default) or "v2" (behavioral discriminators).
# V2 adds material_flow_direction + pile_volume_change + UNIFORM IS NOT A DISCRIMINATOR.
# Default stays on V1 until campanha 11 validates V2 against the official dataset.
GEMINI_PROMPT_VERSION = os.getenv("GEMINI_PROMPT_VERSION", "current").strip().lower()
if GEMINI_PROMPT_VERSION not in ("current", "v2", "v3", "audit"):
    logging.getLogger(__name__).warning(
        "Invalid GEMINI_PROMPT_VERSION=%s. Falling back to 'current'.", GEMINI_PROMPT_VERSION,
    )
    GEMINI_PROMPT_VERSION = "current"

# Separate flag for the Detail agent (Agent-2). Allows running gate with V1
# (default, validated) while testing the audit prompt only on the detail side.
# Values: "current" (V1) | "v2" | "v3" | "audit" | "audit_v2"
# - g3: Gemini-3 recall-first prompt (_prompts_g3), detail only. This is the ONLY value
#   the worker honours today (main._detail_prompt_version, campaign 53); the other values
#   have been inert since the audit experiments and stay inert, so deploying this change
#   cannot switch a prompt on by accident through a stale .env entry.
# - audit: V1 adversarial reviewer, force-false unless real_dumping (camp 15 FAIL)
# - audit_v2: relaxed, force-false only for 5 unambiguous FP patterns (camp 16)
GEMINI_DETAIL_PROMPT_VERSION = os.getenv("GEMINI_DETAIL_PROMPT_VERSION", "").strip().lower()
if GEMINI_DETAIL_PROMPT_VERSION not in ("", "current", "v2", "v3", "audit", "audit_v2", "g3"):
    logging.getLogger(__name__).warning(
        "Invalid GEMINI_DETAIL_PROMPT_VERSION=%s. Falling back to GEMINI_PROMPT_VERSION.",
        GEMINI_DETAIL_PROMPT_VERSION,
    )
    GEMINI_DETAIL_PROMPT_VERSION = ""
# Empty string means "use GEMINI_PROMPT_VERSION" (back-compat).

# Etiqueta do meio de transporte (worker/transport_label.py). Ligada, o detail g3 responde
# também `transport` na mesma chamada e o alerta ganha a fila (principal/secundaria). Só
# ordena: não muda o veredito nem esconde alerta. Só vale com o detail g3 (funil A); com
# qualquer outro prompt a variável não tem efeito. Padrão desligado = worker de hoje.
GEMINI_DETAIL_TRANSPORT_LABEL = os.getenv(
    "GEMINI_DETAIL_TRANSPORT_LABEL", "false").strip().lower() in ("true", "1", "yes")

# -----------------------------------------------------------------------------
# BGSUB pre-filter (OpenCV background subtraction) — suppresses Gemini gate
# calls for genuinely-empty windows. See docs/bgsub_prefilter.md.
# Spike validated: threshold=1000 px → 100% TP keep + 73% baseline supr.
# -----------------------------------------------------------------------------
BGSUB_PREFILTER_ENABLED = os.getenv("BGSUB_PREFILTER_ENABLED", "false").strip().lower() in ("true", "1", "yes")
BGSUB_PERSISTENCE_THRESHOLD = int(os.getenv("BGSUB_PERSISTENCE_THRESHOLD", "1000"))
BGSUB_MIN_PX_ACTIVE = int(os.getenv("BGSUB_MIN_PX_ACTIVE", "800"))
BGSUB_MIN_PERSISTENCE_FRAMES = float(os.getenv("BGSUB_MIN_PERSISTENCE_FRAMES", "0.6"))
BGSUB_MODELS_DIR = os.getenv("BGSUB_MODELS_DIR", os.path.join(STATE_DIR, "bgsub_models"))
# MOG2 training params (must match script/calibrate_bgsub.py)
BGSUB_MOG2_HISTORY = int(os.getenv("BGSUB_MOG2_HISTORY", "80"))
BGSUB_MOG2_VAR_THRESHOLD = float(os.getenv("BGSUB_MOG2_VAR_THRESHOLD", "40.0"))
# Threshold to convert MOG2 raw output to binary foreground mask.
# MOG2 outputs: 0=background, ~127=possible shadow, 255=definite foreground.
# Default 200 was filtering too aggressively — dark objects (black trash bags)
# get ambiguous MOG2 values (80-150) and were silently dropped, causing TP loss
# in esp32_002 (validated 2026-05-23 against today's 09:00:54 missed disposal
# + 7 official-dataset TPs). 100 recovers TPs without inflating FP on real
# empty windows.
BGSUB_SHADOW_THRESHOLD = int(os.getenv("BGSUB_SHADOW_THRESHOLD", "100"))

# Morphological post-processing mode (added 2026-05-25 smoke test).
# Modes:
#   "open_close" (default, preserva comportamento atual): MORPH_OPEN + MORPH_CLOSE
#       — reduz speckle noise mas pode eliminar objetos pequenos.
#   "area_min": substitui morpho por filtro de área mínima por contour (BGSUB_AREA_MIN).
#       Smoke test 25/05 com area_min=400 filtrou +2 FPs (tráfico esp32_001 09:30,
#       10:00) preservando 3/3 TPs. Recomendação Deep Research (paper Porikli):
#       morpho mata objetos <5% ROI.
#   "off": sem pós-processamento (modo experimental, alta noise).
BGSUB_MORPHO_MODE = os.getenv("BGSUB_MORPHO_MODE", "open_close").strip().lower()
BGSUB_AREA_MIN = int(os.getenv("BGSUB_AREA_MIN", "400"))

# Adaptive baseline — when enabled, the MOG2 background absorbs frames that
# the Gemini gate confirmed as "no new litter" with high confidence. This
# tolerates lighting shifts (sun angle, IR mode), pile collection by EMLURB,
# and slow changes to the scene without manual recalibration.
# Trade-off: if Gemini misclassifies a TP as negative (rare), the BGSUB will
# absorb the descarte into baseline and may filter future similar scenes.
BGSUB_ADAPTIVE_ENABLED = os.getenv("BGSUB_ADAPTIVE_ENABLED", "false").strip().lower() in ("true", "1", "yes")
BGSUB_ADAPTIVE_LEARNING_RATE = float(os.getenv("BGSUB_ADAPTIVE_LEARNING_RATE", "0.05"))
BGSUB_ADAPTIVE_MIN_CONFIDENCE = int(os.getenv("BGSUB_ADAPTIVE_MIN_CONFIDENCE", "90"))
BGSUB_ADAPTIVE_SAVE_EVERY_N = int(os.getenv("BGSUB_ADAPTIVE_SAVE_EVERY_N", "50"))
# Per-camera opt-out of the adaptive baseline. Cameras listed here keep the
# static (calibrated) baseline and never absorb gate-confirmed-empty windows,
# avoiding adaptive drift on chronic/busy points (e.g. esp32_005 Arruda, where
# the drift pinned persistence to 0.0 and suppressed real disposals — see camp
# 33). Such cameras rely on a frozen fresh baseline + periodic recalibration
# instead. Default empty → global BGSUB_ADAPTIVE_ENABLED behaviour unchanged.
BGSUB_ADAPTIVE_DISABLE_DEVICES = {
    d.strip().lower()
    for d in os.getenv("BGSUB_ADAPTIVE_DISABLE_DEVICES", "").split(",")
    if d.strip()
}

# Clean-zone-only adaptive (esp32_005 Arruda, 2026-06-10). Cameras listed here
# run the adaptive baseline BUT only absorb a window when the gate confirms the
# pile zone is genuinely CLEAN (no pre-existing pile AND no litter in the last
# frame) — not merely "no NEW litter". This makes drop-and-stay drift
# structurally impossible on chronic/busy points (the litter never enters the
# baseline), while still adapting during genuinely-empty intervals. Pair with a
# frequent mix-night re-anchor so the baseline stays fresh even when the zone is
# rarely clean. A device here must NOT also be in BGSUB_ADAPTIVE_DISABLE_DEVICES.
# Default empty → no behaviour change.
BGSUB_ADAPTIVE_CLEAN_ZONE_ONLY_DEVICES = {
    d.strip().lower()
    for d in os.getenv("BGSUB_ADAPTIVE_CLEAN_ZONE_ONLY_DEVICES", "").split(",")
    if d.strip()
}

# BGSUB shadow (log-only) devices. For cameras here, BGSUB still EVALUATES (and
# the adaptive baseline still updates), but a should_suppress decision is only
# LOGGED with "shadow": true — the window always proceeds to the Gemini gate (no
# enforcement). Lets us validate a new BGSUB config on real prod traffic with
# ZERO recall risk before flipping to enforce (same off/shadow/enforce pattern as
# DINOv2). Remove the device from this set to enforce. Default empty → enforce.
BGSUB_SHADOW_DEVICES = {
    d.strip().lower()
    for d in os.getenv("BGSUB_SHADOW_DEVICES", "").split(",")
    if d.strip()
}

# Weekly recalibration: night-frame mixing (item 6, 2026-06-09). esp32_005 (Arruda)
# has a frozen baseline biased to daytime — nighttime persistence sits near the
# threshold → spurious baseline alarms. For devices listed here, the recalibration
# samples across the last LOOKBACK_DAYS and forces a NIGHT_FRACTION of frames from
# NIGHT_HOURS so the baseline isn't day-biased. Empty set = legacy behavior
# (single latest day-dir, evenly spaced). Runs inside the worker container, so set
# this in the worker env (the cron does `docker exec ... python -m worker.recalibrate_bgsub`).
BGSUB_RECAL_MIX_NIGHT_DEVICES = {
    d.strip().lower()
    for d in os.getenv("BGSUB_RECAL_MIX_NIGHT_DEVICES", "").split(",")
    if d.strip()
}
BGSUB_RECAL_NIGHT_FRACTION = float(os.getenv("BGSUB_RECAL_NIGHT_FRACTION", "0.4"))
BGSUB_RECAL_NIGHT_HOURS = {
    int(h.strip())
    for h in os.getenv("BGSUB_RECAL_NIGHT_HOURS", "0,1,2,3,4,5").split(",")
    if h.strip().isdigit()
}
BGSUB_RECAL_LOOKBACK_DAYS = int(os.getenv("BGSUB_RECAL_LOOKBACK_DAYS", "7"))

# Dual-rate MOG2 — two background models per camera (fast + slow learning).
# Combines as `static_fg = slow_mask AND NOT fast_mask`, isolating objects that
# remain stationary while filtering out moving pedestrians/vehicles. Resolves
# the case (esp32_001, 25/05) where single-MOG2 produces 0% filter rate in
# scenes with constant pedestrian traffic. Default off (kill-switch).
BGSUB_DUAL_RATE_ENABLED = os.getenv("BGSUB_DUAL_RATE_ENABLED", "false").strip().lower() in ("true", "1", "yes")
BGSUB_LR_FAST = float(os.getenv("BGSUB_LR_FAST", "0.05"))
BGSUB_LR_SLOW = float(os.getenv("BGSUB_LR_SLOW", "0.001"))
BGSUB_MOG2_HISTORY_FAST = int(os.getenv("BGSUB_MOG2_HISTORY_FAST", str(BGSUB_MOG2_HISTORY)))
BGSUB_MOG2_HISTORY_SLOW = int(os.getenv("BGSUB_MOG2_HISTORY_SLOW", "400"))
# Adapt LRs default to evaluate LRs (kept separate for tuning flexibility).
BGSUB_LR_FAST_ADAPT = float(os.getenv("BGSUB_LR_FAST_ADAPT", str(BGSUB_LR_FAST)))
BGSUB_LR_SLOW_ADAPT = float(os.getenv("BGSUB_LR_SLOW_ADAPT", str(BGSUB_LR_SLOW)))
# Slow-model warm-up: when loading a v1 npz (single-rate) or building from cold,
# replay buffer N times with LR=LR_FAST to age the slow model quickly. Without
# this the slow model would need ~1000 frames to converge to the baseline.
BGSUB_SLOW_WARMUP_PASSES = int(os.getenv("BGSUB_SLOW_WARMUP_PASSES", "5"))

# Crop MOG2 input to polygon bbox — when true, MOG2 only runs on the bbox
# crop. NOTE: requires baseline to also be calibrated with crops (MOG2 state
# is bound to input shape). Default off until baseline-recalibration flow
# is wired. Pure optimization, no behavior change once correctly bootstrapped.
BGSUB_BBOX_CROP_ENABLED = os.getenv("BGSUB_BBOX_CROP_ENABLED", "false").strip().lower() in ("true", "1", "yes")

# -----------------------------------------------------------------------------
# DINOv2 post-detail FP filter (rejection-only) — re-julga um CON do Agent-2 e
# pode revertê-lo a REJ. Ortogonal ao BGSUB (que é supressão pré-Agent-1).
# Validado offline em cam_10 Imbiribeira (Camp 26/27): pile-zone separável por
# embedding (RepeatedSKF 95,6%, AUC 0,945). ⚠️ Camp 27 expôs DRIFT temporal →
# nasce em SHADOW + exige retreino periódico. Ver detector_dinov2.py.
#
# Modos:
#   "off"     — inerte (default).
#   "shadow"  — computa p_con e LOGA o que rejeitaria; NÃO altera a decisão.
#   "enforce" — p_con<threshold ⇒ disposal=False (evento não vira ocorrência).
# -----------------------------------------------------------------------------
DINOV2_FILTER_MODE = os.getenv("DINOV2_FILTER_MODE", "off").strip().lower()
if DINOV2_FILTER_MODE not in ("off", "shadow", "enforce"):
    DINOV2_FILTER_MODE = "off"
DINOV2_FILTER_DEVICES = {
    d.strip().lower()
    for d in os.getenv("DINOV2_FILTER_DEVICES", "esp32_001").split(",")
    if d.strip()
}
DINOV2_MODELS_DIR = os.getenv("DINOV2_MODELS_DIR", os.path.join(STATE_DIR, "dinov2_models"))
DINOV2_VARIANT = os.getenv("DINOV2_VARIANT", "dinov2_vits14").strip()
DINOV2_INPUT_SIZE = int(os.getenv("DINOV2_INPUT_SIZE", "224"))
DINOV2_N_FRAMES = int(os.getenv("DINOV2_N_FRAMES", "3"))
# Threshold operacional. Vazio ⇒ usa o threshold gravado no artefato (.npz).
# Camp 27: platô t≈0,4–0,5 domina o t=0,2 da Camp 26 (mesmo 1 TP de custo, +spec).
_dino_thr = os.getenv("DINOV2_THRESHOLD", "").strip()
DINOV2_THRESHOLD = float(_dino_thr) if _dino_thr else None
DINOV2_TORCH_THREADS = int(os.getenv("DINOV2_TORCH_THREADS", "2"))
# Retreino semanal (worker.retrain_dinov2). Refita o classifier nos rótulos atuais
# e promove só se passar o gate (AUC>=min E n não encolheu). Default = devices do filtro.
DINOV2_RETRAIN_DEVICES = {
    d.strip().lower()
    for d in os.getenv("DINOV2_RETRAIN_DEVICES", ",".join(sorted(DINOV2_FILTER_DEVICES))).split(",")
    if d.strip()
}
DINOV2_RETRAIN_MIN_AUC = float(os.getenv("DINOV2_RETRAIN_MIN_AUC", "0.85"))

# -----------------------------------------------------------------------------
# Structural-delta post-detail FP filter (Camp 41 — esp32_002 Mangabeira).
# Census-Hamming + micro-tiles, before(1º frame) vs after(último frame) na
# pile-zone. Medida determinística (cv2+numpy, SEM modelo treinado) ⇒ não sofre
# o drift do DINOv2; valida offline com holdout temporal estável (AUC 0,83).
# Modos: "off" (default) | "shadow" (loga o que rejeitaria) | "enforce"
# (n_tiles_changed < threshold ⇒ disposal=False). Fail-open em toda falha.
# -----------------------------------------------------------------------------
STRUCTURAL_FILTER_MODE = os.getenv("STRUCTURAL_FILTER_MODE", "off").strip().lower()
if STRUCTURAL_FILTER_MODE not in ("off", "shadow", "enforce"):
    STRUCTURAL_FILTER_MODE = "off"
STRUCTURAL_DEVICES = {
    d.strip().lower()
    for d in os.getenv("STRUCTURAL_DEVICES", "esp32_002").split(",")
    if d.strip()
}
STRUCTURAL_LEDGER_DIR = os.getenv(
    "STRUCTURAL_LEDGER_DIR", os.path.join(STATE_DIR, "structural")
)
STRUCTURAL_TILE = int(os.getenv("STRUCTURAL_TILE", "32"))
STRUCTURAL_TILE_FRAC = float(os.getenv("STRUCTURAL_TILE_FRAC", "0.50"))
STRUCTURAL_HAM_THR = int(os.getenv("STRUCTURAL_HAM_THR", "3"))
STRUCTURAL_MIN_TILE_COVER = int(os.getenv("STRUCTURAL_MIN_TILE_COVER", "24"))
# Reject (sem depósito) se n_tiles_changed < threshold. Camp 41: thr=2 mantém
# 86% TP e suprime 63% dos B3 (ponto de operação do piso de recall).
STRUCTURAL_NTILES_THR = int(os.getenv("STRUCTURAL_NTILES_THR", "2"))

# --- Structural-delta RECOVERY de janelas gate-REJEITADAS (Camp 41 follow-up 2026-07-02) ---
# Quando o gate flash-lite REJEITA uma janela mas o delta census-tile mostra estrutura
# NOVA forte na pile-zone (volumoso funde na pilha crônica ⇒ gate confabula "caçamba
# existente"), escala a janela REJEITADA para o Agent-2 (os pile-crops hi-res resolvem a
# confabulação — validado 2026-07-02: sofá gate=REJ conf50, structural=15 tiles, Agent-2
# CONF 95%). Ortogonal ao veto STRUCTURAL_FILTER_MODE, que só rejeita CONs (direção oposta).
#   off (default) | shadow (só loga/persiste o que recuperaria) | enforce (roda o Agent-2).
# Default OFF preserva o comportamento legado em prod.
STRUCTURAL_RECOVERY_MODE = os.getenv("STRUCTURAL_RECOVERY_MODE", "off").strip().lower()
if STRUCTURAL_RECOVERY_MODE not in ("off", "shadow", "enforce"):
    STRUCTURAL_RECOVERY_MODE = "off"
STRUCTURAL_RECOVERY_DEVICES = {
    d.strip().lower()
    for d in os.getenv("STRUCTURAL_RECOVERY_DEVICES", "esp32_002").split(",")
    if d.strip()
}
# Barra de recuperação (census_ntiles_t32). MAIOR que o veto (STRUCTURAL_NTILES_THR=2)
# porque recuperar ESCALA (custa uma chamada de Agent-2) — só estrutura NOVA forte deve
# reabrir uma rejeição do gate. Backtest 2026-07-02: FN do sofá=15; FP de sombra diurna≈11
# (o Agent-2 filtra o resíduo de sombra). Default 8.
STRUCTURAL_RECOVERY_NTILES_THR = int(os.getenv("STRUCTURAL_RECOVERY_NTILES_THR", "8"))

# Mosaic mode — compose frames into a single image before sending to Gemini.
# GEMINI_MOSAIC_AGENT1: "true"/"false" — 2x1 side-by-side for the gate.
# GEMINI_MOSAIC_AGENT2: "off" | "4x3" | "3x2split" — grid layout for detail agent.
GEMINI_MOSAIC_AGENT1: bool = os.getenv("GEMINI_MOSAIC_AGENT1", "false").strip().lower() in ("true", "1", "yes")
GEMINI_MOSAIC_AGENT2: str = os.getenv("GEMINI_MOSAIC_AGENT2", "off").strip().lower()

# Visual grounding — require bounding box for Agent 2 infraction confirmation.
GEMINI_REQUIRE_BBOX = os.getenv("GEMINI_REQUIRE_BBOX", "true").strip().lower() in ("true", "1", "yes")
# Smallest bbox area, as a fraction of the image, that _validate_bbox keeps. 0.01 is the
# historical value, tuned on ESP32 frames. On the HD Pi camera a person covers less than
# 1% of the frame and gemini-3.8-flash draws tight boxes (0.25% to 0.99% in campaign 53),
# so every box was dropped and, with GEMINI_REQUIRE_BBOX=true, real confirmations were
# turned into "no". This setting only decides which boxes are KEPT; whether a
# confirmation needs a box at all is GEMINI_REQUIRE_BBOX.
try:
    GEMINI_BBOX_MIN_AREA_RATIO = float(os.getenv("GEMINI_BBOX_MIN_AREA_RATIO", "0.01"))
except ValueError:
    GEMINI_BBOX_MIN_AREA_RATIO = 0.01
GEMINI_BBOX_MIN_AREA_RATIO = min(0.60, max(0.0, GEMINI_BBOX_MIN_AREA_RATIO))

# Token cost estimation (USD per 1M tokens) — gemini-2.5-flash pricing (non-thinking).
GEMINI_INPUT_TOKEN_PRICE_PER_1M = float(os.getenv("GEMINI_INPUT_TOKEN_PRICE_PER_1M", "0.15"))
GEMINI_OUTPUT_TOKEN_PRICE_PER_1M = float(os.getenv("GEMINI_OUTPUT_TOKEN_PRICE_PER_1M", "0.60"))

# Claude Haiku 4.5 via AWS Bedrock — alternative Detail-agent provider (A/B testing).
HAIKU_AWS_REGION = os.getenv("HAIKU_AWS_REGION", "us-east-1").strip()
HAIKU_AWS_PROFILE = os.getenv("HAIKU_AWS_PROFILE", "codex-ops").strip()
HAIKU_MODEL_ID = os.getenv(
    "HAIKU_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0"
).strip()
HAIKU_MAX_OUTPUT_TOKENS = int(os.getenv("HAIKU_MAX_OUTPUT_TOKENS", "4096"))
HAIKU_TIMEOUT_SECONDS = int(os.getenv("HAIKU_TIMEOUT_SECONDS", "30"))
HAIKU_MAX_RETRIES = int(os.getenv("HAIKU_MAX_RETRIES", "1"))
HAIKU_THINKING_BUDGET = int(os.getenv("HAIKU_THINKING_BUDGET", "0"))  # 0 = thinking OFF
HAIKU_INPUT_TOKEN_PRICE_PER_1M = float(os.getenv("HAIKU_INPUT_TOKEN_PRICE_PER_1M", "1.00"))
HAIKU_OUTPUT_TOKEN_PRICE_PER_1M = float(os.getenv("HAIKU_OUTPUT_TOKEN_PRICE_PER_1M", "5.00"))

# S3 daily migration settings.
S3_ENABLED = os.getenv("S3_ENABLED", "false").strip().lower() in ("true", "1", "yes")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "").strip()
S3_REGION = os.getenv("S3_REGION", "sa-east-1").strip()
S3_SYNC_HOUR = int(os.getenv("S3_SYNC_HOUR", "3"))  # 03:00 Brasilia by default
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "").strip()
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()

# Auto-enable mock mode when the YOLO model files are missing so the pipeline runs
# end-to-end for testing. Only relevant when AI_MODE uses local YOLO ("yolo"/"shadow");
# in "gemini" mode the P1/P2 weights are never loaded, so a missing model must NOT flip
# MOCK_MODE on — doing so was harmless but misleading in prod logs (the worker runs the
# Gemini cascade regardless). Guarded on AI_MODE so gemini-mode prod no longer auto-mocks.
if (
    not MOCK_MODE
    and AI_MODE in {"yolo", "shadow"}
    and (not os.path.exists(P1_MODEL_PATH) or not os.path.exists(P2_MODEL_PATH))
):
    logging.getLogger(__name__).warning(
        "Model file(s) not found (%s, %s) - MOCK_MODE activated automatically. "
        "Provide model weights or set MOCK_MODE=true to suppress this warning.",
        P1_MODEL_PATH,
        P2_MODEL_PATH,
    )
    MOCK_MODE = True

# -----------------------------------------------------------------------------
# Car-stopped shadow detector (Gabriel's CarDetectionModule, ported).
# Runs in parallel with the Gemini cascade for comparison; never persists to
# the `detections` table. Audit goes to STATE_DIR/car_shadow_audit/.
# -----------------------------------------------------------------------------
CAR_SHADOW_ENABLED = os.getenv("CAR_SHADOW_ENABLED", "false").strip().lower() in ("true", "1", "yes")
CAR_MODEL_PATH = os.getenv("CAR_MODEL_PATH", "/app/models/yolov8_Car_tesi_100_n.pt")
CAR_CONF_THRESHOLD = float(os.getenv("CAR_CONF_THRESHOLD", "0.35"))
CAR_STATIONARY_PIXELS = float(os.getenv("CAR_STATIONARY_PIXELS", "50.0"))
CAR_LOW_FRAMES = int(os.getenv("CAR_LOW_FRAMES", "3"))
CAR_MED_FRAMES = int(os.getenv("CAR_MED_FRAMES", "6"))
CAR_HIGH_FRAMES = int(os.getenv("CAR_HIGH_FRAMES", "12"))
CAR_TRACK_TTL_SECONDS = int(os.getenv("CAR_TRACK_TTL_SECONDS", "300"))
CAR_MAX_BUFFER_FRAMES = int(os.getenv("CAR_MAX_BUFFER_FRAMES", "12"))

# If the car model is missing, disable the shadow detector instead of crashing
# the worker on startup. The Gemini cascade keeps working unaffected.
if CAR_SHADOW_ENABLED and not os.path.exists(CAR_MODEL_PATH):
    logging.getLogger(__name__).warning(
        "CAR_SHADOW_ENABLED=true but model not found at %s — disabling car shadow.",
        CAR_MODEL_PATH,
    )
    CAR_SHADOW_ENABLED = False
