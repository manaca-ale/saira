"""Database operations for the worker (sync psycopg2 pool + Redis notifications)."""
import json
import logging
import time
from typing import Optional
from uuid import uuid4

import psycopg2
import psycopg2.extras
import psycopg2.pool
import redis
from saira_notification_policy import format_rpa_label, is_same_rpa

from . import config
from .models import CameraInfo, DetectionRecord, OffenderRecord

logger = logging.getLogger(__name__)

psycopg2.extras.register_uuid()

_pool: Optional[psycopg2.pool.ThreadedConnectionPool] = None
_redis: Optional[redis.Redis] = None


def init_connections(max_retries: int = 12, base_delay: float = 2.0) -> None:
    """Initialize DB connection pool and Redis client.

    Retries with exponential backoff (up to 60 s per attempt) so the worker
    survives a slow DB startup without crashing the container.
    """
    global _pool, _redis

    for attempt in range(1, max_retries + 1):
        try:
            _pool = psycopg2.pool.ThreadedConnectionPool(
                minconn=1,
                maxconn=5,
                dsn=config.DATABASE_URL,
            )
            logger.info("DB connection pool initialized (min=1, max=5).")
            break
        except Exception as exc:
            delay = min(base_delay * (2 ** (attempt - 1)), 60.0)
            if attempt == max_retries:
                logger.error(
                    "Could not connect to DB after %d attempts — giving up: %s",
                    max_retries, exc,
                )
                raise
            logger.warning(
                "DB connection failed (attempt %d/%d): %s — retrying in %.0fs",
                attempt, max_retries, exc, delay,
            )
            time.sleep(delay)

    try:
        _redis = redis.Redis.from_url(config.REDIS_URL, decode_responses=True)
        _redis.ping()
        logger.info("Redis connected: %s", config.REDIS_URL)
    except Exception:
        logger.warning("Redis unavailable — real-time notifications will be skipped.")
        _redis = None


def _get_conn():
    return _pool.getconn()


def _put_conn(conn) -> None:
    _pool.putconn(conn)


# ==========================================
# CAMERA
# ==========================================

def resolve_camera(device_id: str) -> Optional[CameraInfo]:
    """Lookup camera by device_id. Returns None if not found."""
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, device_id, logradouro, bairro, rpa, latitude, longitude, "
            "pile_zone_polygon, bgsub_calibrated_at, "
            "bgsub_lr_fast, bgsub_lr_slow, bgsub_mog2_history_fast, "
            "bgsub_mog2_history_slow, bgsub_persistence_threshold, "
            "bgsub_min_persistence_frames, bgsub_min_px_active "
            "FROM cameras WHERE device_id = %s AND is_active = true LIMIT 1",
            (device_id,),
        )
        row = cur.fetchone()
        cur.close()
        if not row:
            return None
        return CameraInfo(
            id=row[0], name=row[1], device_id=row[2],
            logradouro=row[3], bairro=row[4], rpa=row[5],
            latitude=row[6], longitude=row[7],
            pile_zone_polygon=row[8],
            bgsub_calibrated_at=row[9],
            bgsub_lr_fast=row[10],
            bgsub_lr_slow=row[11],
            bgsub_mog2_history_fast=row[12],
            bgsub_mog2_history_slow=row[13],
            bgsub_persistence_threshold=row[14],
            bgsub_min_persistence_frames=row[15],
            bgsub_min_px_active=row[16],
        )
    except Exception:
        logger.exception("Error resolving camera for device_id=%s", device_id)
        return None
    finally:
        _put_conn(conn)


def update_camera_last_capture(camera_id: int) -> None:
    """Update cameras.last_capture_at to NOW() for the given camera."""
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE cameras SET last_capture_at = NOW() WHERE id = %s",
            (camera_id,),
        )
        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        logger.exception("Error updating last_capture_at for camera_id=%s", camera_id)
    finally:
        _put_conn(conn)


# ==========================================
# DETECTIONS
# ==========================================

def update_detection_event_ref(detection_id: str, event_ref: str) -> None:
    """Link a detection to its device-side motion event (clip correlation key).

    Coalesced detections keep the FIRST event's ref — only the primary
    event's clip is requestable from the UI (secondary refs live in the
    detection_frames index).
    """
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE detections SET event_ref = %s, updated_at = NOW()
            WHERE id = %s AND (event_ref IS NULL OR event_ref = '')
            """,
            (event_ref, detection_id),
        )
        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        logger.exception(
            "Error updating event_ref=%s for detection_id=%s", event_ref, detection_id
        )
    finally:
        _put_conn(conn)

def update_detection_gate_stats(
    detection_id: str,
    gate_fg_px: Optional[int],
    gate_delta_px: Optional[int],
    gate_config_version: Optional[str],
) -> None:
    """Stamp the device motion-gate stats (at event open) onto the detection.

    Auditoria de threshold: guarda com que fg_px/delta_px o evento disparou e
    sob qual config_version. First-wins (AND gate_fg_px IS NULL), como o
    event_ref, para detecções coalescidas manterem o primeiro evento.
    No-op se não houver nada a gravar (evento sem gate stats)."""
    if gate_fg_px is None and gate_delta_px is None and not gate_config_version:
        return
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE detections
               SET gate_fg_px = %s, gate_delta_px = %s,
                   gate_config_version = %s, updated_at = NOW()
             WHERE id = %s AND gate_fg_px IS NULL
            """,
            (gate_fg_px, gate_delta_px, gate_config_version, detection_id),
        )
        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        logger.exception(
            "Error updating gate stats for detection_id=%s", detection_id
        )
    finally:
        _put_conn(conn)


def update_detection_transport(detection_id: str, transport: Optional[str],
                               alert_queue: Optional[str]) -> None:
    """Grava a etiqueta do meio de transporte e a fila do alerta (transport_label.py).

    UPDATE à parte, depois do INSERT, de propósito: se a coluna ainda não existir (worker
    implantado antes da migração) ou o UPDATE falhar, o alerta já está gravado e segue
    para o operador sem etiqueta. A etiqueta nunca pode custar um alerta.

    Detecção coalescida (várias janelas do mesmo evento): a primeira etiqueta vale, e uma
    janela seguinte só troca a fila para promover a 'principal' (basta uma janela com
    veículo ou carrinho); nunca rebaixa.
    No-op sem etiqueta."""
    if not detection_id or not transport or not alert_queue:
        return
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE detections
               SET transport = %s, alert_queue = %s, updated_at = NOW()
             WHERE id = %s
               AND (alert_queue IS NULL
                    OR (alert_queue <> 'principal' AND %s = 'principal'))
            """,
            (transport, alert_queue, detection_id, alert_queue),
        )
        conn.commit()
        cur.close()
    except Exception:
        conn.rollback()
        logger.exception(
            "Error updating transport label for detection_id=%s", detection_id
        )
    finally:
        _put_conn(conn)


def insert_detection(det: DetectionRecord) -> bool:
    """Insert a detection record. Returns True on success."""
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO detections (
                id, camera_id, timestamp, logradouro, bairro, rpa,
                latitude, longitude, waste_type, material_type,
                volume_m3, offenders, status, image_url, confidence_score,
                waste_bbox, agent1_request_id, agent2_request_id, agent1_confidence,
                created_at, updated_at
            ) VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s::jsonb, %s, %s, %s,
                NOW(), NOW()
            )
            """,
            (
                det.id, det.camera_id, det.timestamp,
                det.logradouro, det.bairro, det.rpa,
                det.latitude, det.longitude,
                det.waste_type, det.material_type,
                det.volume_m3, det.offenders,
                det.status, det.image_url, det.confidence_score,
                json.dumps(det.waste_bbox) if det.waste_bbox is not None else None,
                det.agent1_request_id,
                det.agent2_request_id,
                det.agent1_confidence,
            ),
        )
        conn.commit()
        cur.close()
        logger.info("Inserted detection %s (camera=%s, waste=%s)", det.id, det.camera_id, det.waste_type)
        return True
    except Exception:
        conn.rollback()
        logger.exception("Error inserting detection")
        return False
    finally:
        _put_conn(conn)


def find_recent_detection_for_camera(camera_id: int, since_minutes: int) -> Optional[dict]:
    """Return the most recent detection for ``camera_id`` within the last
    ``since_minutes`` minutes, or None if no candidate is in the window.

    Used by the worker to coalesce consecutive windows that belong to the same
    physical event (a single dumping incident producing multiple Gemini
    windows). The caller decides whether to merge or create a new detection.
    """
    if since_minutes <= 0 or camera_id is None:
        return None
    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, waste_type, material_type, volume_m3,
                   confidence_score, image_url, created_at
              FROM detections
             WHERE camera_id = %s
               AND created_at >= NOW() - (%s || ' minutes')::interval
             ORDER BY created_at DESC
             LIMIT 1
            """,
            (camera_id, str(since_minutes)),
        )
        row = cur.fetchone()
        cur.close()
        if not row:
            return None
        return {
            "id": row[0],
            "waste_type": row[1],
            "material_type": row[2],
            "volume_m3": row[3],
            "confidence_score": row[4],
            "image_url": row[5],
            "created_at": row[6],
        }
    except Exception:
        logger.exception("Error finding recent detection for camera_id=%s", camera_id)
        return None
    finally:
        _put_conn(conn)


def update_detection_on_merge(
    detection_id,
    *,
    waste_type: Optional[str] = None,
    material_type: Optional[str] = None,
    volume_m3=None,
    confidence_score=None,
    image_url: Optional[str] = None,
    waste_bbox=None,
) -> bool:
    """Update specific fields of an existing detection on coalescing merge.

    Always bumps ``updated_at`` to NOW(). Only columns whose argument is not
    None are written, so callers can selectively upgrade waste_type/confidence
    when the new window classifies the event with higher confidence.
    """
    sets: list[str] = ["updated_at = NOW()"]
    params: list = []
    if waste_type is not None:
        sets.append("waste_type = %s"); params.append(waste_type)
    if material_type is not None:
        sets.append("material_type = %s"); params.append(material_type)
    if volume_m3 is not None:
        sets.append("volume_m3 = %s"); params.append(volume_m3)
    if confidence_score is not None:
        sets.append("confidence_score = %s"); params.append(confidence_score)
    if image_url is not None:
        sets.append("image_url = %s"); params.append(image_url)
    if waste_bbox is not None:
        sets.append("waste_bbox = %s::jsonb")
        params.append(json.dumps(waste_bbox))
    params.append(detection_id)

    conn = _get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            f"UPDATE detections SET {', '.join(sets)} WHERE id = %s",
            tuple(params),
        )
        conn.commit()
        cur.close()
        logger.info(
            "Merged into detection %s (fields=%s)",
            detection_id,
            [s.split(" =")[0] for s in sets[1:]],
        )
        return True
    except Exception:
        conn.rollback()
        logger.exception("Error updating detection %s on merge", detection_id)
        return False
    finally:
        _put_conn(conn)


def insert_offenders(offenders: list[OffenderRecord]) -> None:
    """Insert rows into detection_offenders (one per detected person/vehicle)."""
    if not offenders:
        return
    conn = _get_conn()
    try:
        cur = conn.cursor()
        for o in offenders:
            cur.execute(
                """
                INSERT INTO detection_offenders (
                    id, detection_id, offender_type,
                    plate, vehicle_color, waste_type, estimated_volume_m3,
                    source, confidence_score, notes, offender_bbox, created_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, 'ai', %s, %s, %s::jsonb, NOW())
                """,
                (
                    o.id,
                    o.detection_id,
                    o.offender_type,
                    o.plate,
                    o.vehicle_color,
                    o.waste_type,
                    o.estimated_volume_m3,
                    o.confidence_score,
                    o.notes,
                    json.dumps(o.offender_bbox) if o.offender_bbox is not None else None,
                ),
            )
        conn.commit()
        cur.close()
        logger.info("Inserted %d offender(s) for detection %s", len(offenders), offenders[0].detection_id)
    except Exception:
        conn.rollback()
        logger.exception("Error inserting offenders")
    finally:
        _put_conn(conn)


# ==========================================
# REDIS NOTIFICATIONS
# ==========================================

def insert_notifications(detection: DetectionRecord, camera: CameraInfo) -> int:
    """Insert Notification records for all active users that share the same RPA.

    Returns the number of rows inserted for the worker-created detection.
    """
    conn = _get_conn()
    count = 0
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, rpa FROM users WHERE is_active = true")
        users = cur.fetchall()

        rpa_label = format_rpa_label(camera.rpa)
        location = ", ".join(filter(None, [camera.logradouro, camera.bairro]))
        meta = json.dumps({
            "rpa": camera.rpa,
            "detection_id": str(detection.id),
            "bairro": camera.bairro,
            "timestamp": detection.timestamp.isoformat() if detection.timestamp else None,
        })

        for user_id, user_rpa in users:
            if not is_same_rpa(user_rpa, camera.rpa):
                continue
            cur.execute(
                """
                INSERT INTO notifications (
                    id, user_id, detection_id, type,
                    title, message, metadata, is_read, created_at
                ) VALUES (
                    %s, %s, %s, 'nova_ocorrencia',
                    %s, %s, %s::jsonb, false, NOW()
                )
                """,
                (uuid4(), user_id, detection.id,
                 f"Nova ocorrência - {rpa_label}", location, meta),
            )
            count += 1

        conn.commit()
        cur.close()
        if count:
            logger.info("Inserted %d notification(s) for detection %s", count, detection.id)
    except Exception:
        conn.rollback()
        logger.exception("Error inserting notifications for detection %s", detection.id)
    finally:
        _put_conn(conn)
    return count


# ==========================================
# GEMINI CALL LOG
# ==========================================

def insert_gemini_call_log(
    *,
    camera_id: Optional[int],
    device_id: Optional[str],
    agent: str,
    model: str,
    request_id: Optional[str],
    input_tokens: int,
    output_tokens: int,
    total_tokens: int,
    estimated_cost_usd: float,
    latency_ms: Optional[int],
    success: bool,
    error_message: Optional[str] = None,
) -> None:
    """Best-effort insert into gemini_call_log. Never raises.

    Records every Gemini API call (gate or detail) with token usage,
    estimated cost and camera attribution so we can produce daily billing reports.
    """
    if _pool is None:
        return
    conn = None
    try:
        conn = _get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO gemini_call_log (
                called_at, camera_id, device_id, agent, model, request_id,
                input_tokens, output_tokens, total_tokens,
                estimated_cost_usd, latency_ms, success, error_message
            ) VALUES (
                NOW(), %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s
            )
            """,
            (
                camera_id, device_id, agent, model, request_id,
                int(input_tokens or 0), int(output_tokens or 0), int(total_tokens or 0),
                float(estimated_cost_usd or 0.0),
                int(latency_ms) if latency_ms is not None else None,
                bool(success),
                (error_message[:1000] if error_message else None),
            ),
        )
        conn.commit()
        cur.close()
    except Exception:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        logger.exception("insert_gemini_call_log failed (non-fatal)")
    finally:
        if conn is not None:
            _put_conn(conn)


def insert_cascade_decision(rec: dict) -> None:
    """Best-effort insert into cascade_decisions. Never raises.

    Persiste cada avaliação do Agent-2 (inclusive REJEIÇÕES, que antes só viviam
    no gemini_cascade_audit/*.jsonl) para alimentar os indicadores I4a
    (assertividade do modelo) e I3 (qualidade da identificação). ``rec`` é o
    mesmo dict do audit JSONL (ver main.py:_audit_record).
    """
    if _pool is None:
        return
    conn = None
    try:
        conn = _get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO cascade_decisions (
                evaluated_at, camera_id, device_id, agent1_confidence,
                agent2_success, agent2_disposal, offender_present,
                offender_crop_extracted, detection_id
            ) VALUES (
                NOW(), %s, %s, %s,
                %s, %s, %s,
                %s, %s
            )
            """,
            (
                rec.get("camera_id"),
                rec.get("device_id"),
                rec.get("agent1_confidence"),
                bool(rec.get("agent2_success")),
                rec.get("agent2_disposal"),
                rec.get("agent2_offender_detected"),
                rec.get("agent2_has_offender_bbox"),
                rec.get("detection_id"),
            ),
        )
        conn.commit()
        cur.close()
    except Exception:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        logger.exception("insert_cascade_decision failed (non-fatal)")
    finally:
        if conn is not None:
            _put_conn(conn)


def publish_detection_event(detection: DetectionRecord, camera: CameraInfo) -> None:
    """Publish a new_detection event to Redis so the backend SSE stream delivers
    it to the frontend NotificationToastContainer."""
    if _redis is None:
        return

    rpa_label = f"RPA {camera.rpa}" if camera.rpa else "RPA ?"
    location = ", ".join(filter(None, [camera.logradouro, camera.bairro]))

    payload = json.dumps({
        "type": "new_detection",
        "title": f"Nova ocorrência - {rpa_label}",
        "message": location,
        "detection_id": str(detection.id),
        "metadata": {
            "rpa": camera.rpa,
            "detection_id": str(detection.id),
            "bairro": camera.bairro,
            "timestamp": detection.timestamp.isoformat() if detection.timestamp else None,
        },
    })

    try:
        _redis.publish("notifications:all", payload)
        logger.info("Redis event published for detection %s", detection.id)
    except Exception:
        logger.exception("Failed to publish detection event to Redis")
