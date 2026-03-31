import csv
import hashlib
import json
import os
import shutil
import sqlite3
import threading
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = Path(os.getenv("REVIEW_DB_PATH", BASE_DIR / "backend" / "review_events.sqlite3"))
DEFAULT_PIPELINE_ROOT = Path(
    os.getenv("REVIEW_PIPELINE_ROOT", BASE_DIR / "ai-vision" / "runs" / "review_pipeline")
)

CLASS_TO_ID = {"frelon": 0, "abeille": 1}
ACCEPTED_OUTCOMES = {"accepted", "accepted_qwen", "relabeled", "bbox_fixed"}
FINALIZED_STATES = {"reviewed", "skipped"}
REVIEWABLE_STATES = {"pending", "auto_accepted"}
PIPELINE_PRIORITIES = {
    "needs_manual_review": 22,
    "llm_disagrees": 26,
    "llm_confirmed": 12,
    "auto_accepted": -8,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_json_load(value: Any, fallback: Any) -> Any:
    if value in (None, "", "null"):
        return fallback
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback


def normalize_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def normalize_bool_string(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text in {"true", "1", "yes"}:
        return "true"
    if text in {"false", "0", "no"}:
        return "false"
    return ""


def parse_session_root(session_path: str | Path) -> tuple[Path, Path]:
    candidate = Path(session_path)
    if candidate.is_file():
        csv_path = candidate
        session_root = candidate.parents[1]
    else:
        session_root = candidate
        csv_path = session_root / "review" / "review.csv"

    if not csv_path.exists():
        raise FileNotFoundError(f"review.csv introuvable dans {session_root}")
    return session_root.resolve(), csv_path.resolve()


class ReviewStore:
    def __init__(self, db_path: Path | None = None, pipeline_root: Path | None = None) -> None:
        self.db_path = Path(db_path or DEFAULT_DB_PATH)
        self.pipeline_root = Path(pipeline_root or DEFAULT_PIPELINE_ROOT)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS review_events (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    session_name TEXT,
                    source_name TEXT,
                    source_path TEXT,
                    source_type TEXT,
                    frame_index INTEGER DEFAULT 0,
                    timestamp_sec REAL DEFAULT 0,
                    frame_path TEXT,
                    crop_path TEXT,
                    annotated_path TEXT,
                    label_path TEXT,
                    pred_label TEXT,
                    pred_confidence REAL DEFAULT 0,
                    qwen_label TEXT,
                    qwen_confidence REAL DEFAULT 0,
                    qwen_reason TEXT,
                    qwen_agrees TEXT,
                    pipeline_review_status TEXT,
                    bbox_xyxy_json TEXT,
                    bbox_xywhn_json TEXT,
                    final_label TEXT,
                    final_bbox_xywhn_json TEXT,
                    review_status TEXT DEFAULT 'pending',
                    review_outcome TEXT,
                    review_notes TEXT,
                    error_tag TEXT,
                    reviewer TEXT,
                    reviewed_at TEXT,
                    priority REAL DEFAULT 0,
                    model_version TEXT,
                    metadata_json TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_review_status_priority ON review_events(review_status, priority DESC, updated_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_review_session ON review_events(session_name, review_status)"
            )

    def list_pipeline_sessions(self) -> list[dict[str, Any]]:
        sessions: list[dict[str, Any]] = []
        if not self.pipeline_root.exists():
            return sessions

        for csv_path in sorted(
            self.pipeline_root.glob("*/review/review.csv"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        ):
            session_root = csv_path.parents[1]
            summary_path = session_root / "review" / "summary.json"
            summary = safe_json_load(summary_path.read_text(encoding="utf-8"), {}) if summary_path.exists() else {}
            session_name = session_root.name
            imported = self._get_session_counts(session_name)
            sessions.append(
                {
                    "name": session_name,
                    "path": str(session_root),
                    "csv_path": str(csv_path),
                    "updated_at": datetime.fromtimestamp(csv_path.stat().st_mtime, tz=timezone.utc).isoformat(),
                    "pipeline_records": summary.get("records"),
                    "pipeline_counters": summary.get("counters", {}),
                    "pipeline_elapsed_sec": summary.get("elapsed_sec"),
                    "imported_total": imported["total"],
                    "imported_pending": imported["pending"],
                    "imported_reviewed": imported["reviewed"],
                }
            )
        return sessions

    def _get_session_counts(self, session_name: str) -> dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT review_status, COUNT(*) AS count
                FROM review_events
                WHERE session_name = ?
                GROUP BY review_status
                """,
                (session_name,),
            ).fetchall()

        counts = Counter()
        for row in rows:
            counts[row["review_status"]] = row["count"]
        return {
            "total": sum(counts.values()),
            "pending": counts.get("pending", 0) + counts.get("auto_accepted", 0),
            "reviewed": counts.get("reviewed", 0),
        }

    def import_pipeline_session(self, session_path: str | Path) -> dict[str, Any]:
        session_root, csv_path = parse_session_root(session_path)
        session_name = session_root.name
        imported = 0
        updated = 0

        with self._lock:
            with self._connect() as conn:
                with csv_path.open("r", encoding="utf-8", newline="") as handle:
                    reader = csv.DictReader(handle)
                    for row in reader:
                        event_id = f"{session_name}:{row['item_id']}"
                        event = self._pipeline_row_to_event(row, session_root=session_root, session_name=session_name)
                        existing = conn.execute(
                            "SELECT review_status, review_outcome, final_label, final_bbox_xywhn_json, review_notes, error_tag, reviewer, reviewed_at FROM review_events WHERE id = ?",
                            (event_id,),
                        ).fetchone()
                        if existing is None:
                            imported += 1
                        else:
                            updated += 1
                            if existing["review_status"] in FINALIZED_STATES:
                                event["review_status"] = existing["review_status"]
                                event["review_outcome"] = existing["review_outcome"]
                                event["final_label"] = existing["final_label"]
                                event["final_bbox_xywhn_json"] = existing["final_bbox_xywhn_json"]
                                event["review_notes"] = existing["review_notes"]
                                event["error_tag"] = existing["error_tag"]
                                event["reviewer"] = existing["reviewer"]
                                event["reviewed_at"] = existing["reviewed_at"]

                        self._upsert_event(conn, event_id, event)

        return {
            "session_name": session_name,
            "imported": imported,
            "updated": updated,
            "csv_path": str(csv_path),
        }

    def create_events(self, events: list[dict[str, Any]]) -> dict[str, Any]:
        created_ids: list[str] = []
        with self._lock:
            with self._connect() as conn:
                for raw_event in events:
                    event = self._normalize_event_payload(raw_event)
                    event_id = event["id"]
                    self._upsert_event(conn, event_id, event)
                    created_ids.append(event_id)
        return {"created": len(created_ids), "ids": created_ids}

    def list_events(
        self,
        status: str = "pending",
        limit: int = 24,
        session_name: str | None = None,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM review_events"
        where: list[str] = []
        params: list[Any] = []

        if status == "pending":
            where.append("review_status IN ('pending', 'auto_accepted')")
        elif status == "reviewed":
            where.append("review_status = 'reviewed'")
        elif status == "auto_accepted":
            where.append("review_status = 'auto_accepted'")
        elif status == "skipped":
            where.append("review_status = 'skipped'")

        if session_name:
            where.append("session_name = ?")
            params.append(session_name)

        if where:
            query += " WHERE " + " AND ".join(where)

        query += " ORDER BY priority DESC, updated_at DESC LIMIT ?"
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_dict(row) for row in rows]

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM review_events WHERE id = ?", (event_id,)).fetchone()
        return self._row_to_dict(row) if row else None

    def review_event(
        self,
        event_id: str,
        outcome: str,
        final_label: str | None = None,
        final_bbox_xywhn: list[float] | None = None,
        notes: str = "",
        error_tag: str = "",
        reviewer: str = "mathis",
    ) -> dict[str, Any]:
        with self._lock:
            with self._connect() as conn:
                row = conn.execute("SELECT * FROM review_events WHERE id = ?", (event_id,)).fetchone()
                if row is None:
                    raise KeyError(f"Event introuvable: {event_id}")

                event = self._row_to_dict(row)
                review_status = "reviewed"
                normalized_outcome = outcome.strip().lower()

                if normalized_outcome == "skip":
                    review_status = "skipped"
                    final_value = event.get("final_label") or event.get("pred_label")
                    bbox_value = event.get("final_bbox_xywhn") or event.get("bbox_xywhn")
                    stored_outcome = "skipped"
                elif normalized_outcome == "accept_yolo":
                    final_value = event.get("pred_label")
                    bbox_value = event.get("bbox_xywhn")
                    stored_outcome = "accepted"
                elif normalized_outcome == "accept_qwen":
                    final_value = event.get("qwen_label") or event.get("pred_label")
                    bbox_value = event.get("bbox_xywhn")
                    stored_outcome = "accepted_qwen"
                elif normalized_outcome == "false_positive":
                    final_value = ""
                    bbox_value = None
                    stored_outcome = "rejected"
                elif normalized_outcome == "uncertain":
                    final_value = ""
                    bbox_value = None
                    stored_outcome = "uncertain"
                elif normalized_outcome == "relabel":
                    final_value = (final_label or "").strip().lower()
                    bbox_value = final_bbox_xywhn or event.get("bbox_xywhn")
                    stored_outcome = "relabeled"
                elif normalized_outcome == "bbox_fixed":
                    final_value = (final_label or event.get("pred_label") or "").strip().lower()
                    bbox_value = final_bbox_xywhn or event.get("bbox_xywhn")
                    stored_outcome = "bbox_fixed"
                else:
                    raise ValueError(f"Outcome non supporte: {outcome}")

                payload = {
                    "updated_at": utc_now(),
                    "review_status": review_status,
                    "review_outcome": stored_outcome,
                    "final_label": final_value,
                    "final_bbox_xywhn_json": json.dumps(bbox_value) if bbox_value else "",
                    "review_notes": notes.strip(),
                    "error_tag": error_tag.strip(),
                    "reviewer": reviewer.strip() or "mathis",
                    "reviewed_at": utc_now(),
                }

                conn.execute(
                    """
                    UPDATE review_events
                    SET updated_at = :updated_at,
                        review_status = :review_status,
                        review_outcome = :review_outcome,
                        final_label = :final_label,
                        final_bbox_xywhn_json = :final_bbox_xywhn_json,
                        review_notes = :review_notes,
                        error_tag = :error_tag,
                        reviewer = :reviewer,
                        reviewed_at = :reviewed_at
                    WHERE id = :id
                    """,
                    {**payload, "id": event_id},
                )

        result = self.get_event(event_id)
        if result is None:
            raise KeyError(f"Event introuvable apres mise a jour: {event_id}")
        return result

    def summary(self) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT review_status, COUNT(*) AS count FROM review_events GROUP BY review_status"
            ).fetchall()
            outcomes = conn.execute(
                "SELECT review_outcome, COUNT(*) AS count FROM review_events WHERE review_outcome IS NOT NULL AND review_outcome != '' GROUP BY review_outcome"
            ).fetchall()
            classes = conn.execute(
                "SELECT COALESCE(final_label, pred_label, '') AS label, COUNT(*) AS count FROM review_events GROUP BY label"
            ).fetchall()
            tags = conn.execute(
                "SELECT error_tag, COUNT(*) AS count FROM review_events WHERE error_tag IS NOT NULL AND error_tag != '' GROUP BY error_tag ORDER BY count DESC LIMIT 6"
            ).fetchall()
            latest = conn.execute(
                "SELECT updated_at FROM review_events ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()

        counts = Counter()
        for row in rows:
            counts[row["review_status"]] = row["count"]

        return {
            "total": sum(counts.values()),
            "pending": counts.get("pending", 0),
            "auto_accepted": counts.get("auto_accepted", 0),
            "reviewed": counts.get("reviewed", 0),
            "skipped": counts.get("skipped", 0),
            "queue_size": counts.get("pending", 0) + counts.get("auto_accepted", 0),
            "outcomes": {row["review_outcome"]: row["count"] for row in outcomes if row["review_outcome"]},
            "labels": {row["label"] or "none": row["count"] for row in classes},
            "top_error_tags": [{"tag": row["error_tag"], "count": row["count"]} for row in tags],
            "last_updated": latest["updated_at"] if latest else "",
        }

    def export_yolo_dataset(self, output_dir: str | Path) -> dict[str, Any]:
        output_root = Path(output_dir).resolve()
        images_dir = output_root / "images"
        labels_dir = output_root / "labels"
        meta_dir = output_root / "meta"
        images_dir.mkdir(parents=True, exist_ok=True)
        labels_dir.mkdir(parents=True, exist_ok=True)
        meta_dir.mkdir(parents=True, exist_ok=True)

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT *
                FROM review_events
                ORDER BY frame_path, id
                """
            ).fetchall()

        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            event = self._row_to_dict(row)
            if not event.get("frame_path_abs"):
                continue
            grouped[event["frame_path_abs"]].append(event)

        exported_frames = 0
        positive_boxes = 0
        manifest: list[dict[str, Any]] = []

        for frame_path, events in grouped.items():
            frame_file = Path(frame_path)
            if not frame_file.exists():
                continue
            if any(event["review_status"] not in FINALIZED_STATES for event in events):
                continue
            if all(event["review_status"] == "skipped" for event in events):
                continue

            frame_hash = hashlib.sha1(frame_path.encode("utf-8")).hexdigest()[:10]
            frame_name = f"{frame_file.stem}_{frame_hash}{frame_file.suffix.lower() or '.jpg'}"
            target_image = images_dir / frame_name
            shutil.copy2(frame_file, target_image)

            label_lines: list[str] = []
            for event in events:
                if event["review_outcome"] not in ACCEPTED_OUTCOMES:
                    continue
                label = (event.get("final_label") or "").strip().lower()
                bbox = event.get("final_bbox_xywhn") or event.get("bbox_xywhn")
                if label not in CLASS_TO_ID or not bbox:
                    continue
                label_lines.append(
                    f"{CLASS_TO_ID[label]} {bbox[0]:.6f} {bbox[1]:.6f} {bbox[2]:.6f} {bbox[3]:.6f}"
                )
                positive_boxes += 1

            target_label = labels_dir / f"{Path(frame_name).stem}.txt"
            target_label.write_text("\n".join(label_lines), encoding="utf-8")

            manifest.append(
                {
                    "frame": str(target_image),
                    "label": str(target_label),
                    "events": [event["id"] for event in events],
                    "positive_boxes": len(label_lines),
                }
            )
            exported_frames += 1

        data_yaml = output_root / "data.yaml"
        data_yaml.write_text(
            "\n".join(
                [
                    f"path: {output_root}",
                    "train: images",
                    "val: images",
                    "",
                    "nc: 2",
                    "names: ['frelon', 'abeille']",
                ]
            ),
            encoding="utf-8",
        )
        (meta_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        return {
            "output_dir": str(output_root),
            "frames": exported_frames,
            "positive_boxes": positive_boxes,
            "manifest": str(meta_dir / "manifest.json"),
            "data_yaml": str(data_yaml),
        }

    def resolve_asset(self, event_id: str, kind: str) -> Path:
        event = self.get_event(event_id)
        if event is None:
            raise KeyError(f"Event introuvable: {event_id}")

        key_map = {
            "crop": "crop_path_abs",
            "frame": "frame_path_abs",
            "annotated": "annotated_path_abs",
        }
        key = key_map.get(kind)
        if key is None:
            raise ValueError(f"Asset non supporte: {kind}")

        path = Path(event.get(key, ""))
        if not path.exists():
            raise FileNotFoundError(f"Asset introuvable: {path}")
        return path

    def _pipeline_row_to_event(
        self,
        row: dict[str, str],
        session_root: Path,
        session_name: str,
    ) -> dict[str, Any]:
        pred_label = str(row.get("predicted_class", "")).strip().lower()
        pred_conf = normalize_float(row.get("predicted_confidence"))
        qwen_label = str(row.get("llm_label", "")).strip().lower()
        qwen_conf = normalize_float(row.get("llm_confidence"))
        pipeline_status = str(row.get("review_status", "")).strip()
        review_status = "auto_accepted" if pipeline_status == "auto_accepted" else "pending"

        return {
            "id": f"{session_name}:{row['item_id']}",
            "created_at": utc_now(),
            "updated_at": utc_now(),
            "session_name": session_name,
            "source_name": row.get("source_name", ""),
            "source_path": row.get("source_path", ""),
            "source_type": row.get("source_type", ""),
            "frame_index": normalize_int(row.get("frame_index")),
            "timestamp_sec": normalize_float(row.get("timestamp_sec")),
            "frame_path": self._resolve_session_asset(session_root, row.get("frame_path", "")),
            "crop_path": self._resolve_session_asset(session_root, row.get("crop_path", "")),
            "annotated_path": self._resolve_session_asset(session_root, row.get("annotated_path", "")),
            "label_path": self._resolve_session_asset(session_root, row.get("label_path", "")),
            "pred_label": pred_label,
            "pred_confidence": pred_conf,
            "qwen_label": qwen_label,
            "qwen_confidence": qwen_conf,
            "qwen_reason": row.get("llm_reason", ""),
            "qwen_agrees": normalize_bool_string(row.get("llm_agrees")),
            "pipeline_review_status": pipeline_status,
            "bbox_xyxy_json": json.dumps(safe_json_load(row.get("bbox_xyxy"), [])),
            "bbox_xywhn_json": json.dumps(safe_json_load(row.get("bbox_xywhn"), [])),
            "final_label": "",
            "final_bbox_xywhn_json": "",
            "review_status": review_status,
            "review_outcome": "",
            "review_notes": row.get("manual_notes", ""),
            "error_tag": "",
            "reviewer": "",
            "reviewed_at": "",
            "priority": self._compute_priority(
                pred_label=pred_label,
                pred_confidence=pred_conf,
                qwen_label=qwen_label,
                pipeline_review_status=pipeline_status,
            ),
            "model_version": "best.pt",
            "metadata_json": json.dumps(
                {
                    "manual_label": row.get("manual_label", ""),
                }
            ),
        }

    def _normalize_event_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        event_id = str(payload.get("id") or f"evt_{uuid.uuid4().hex[:12]}")
        pred_label = str(payload.get("pred_label", "")).strip().lower()
        pred_confidence = normalize_float(payload.get("pred_confidence"))
        qwen_label = str(payload.get("qwen_label", "")).strip().lower()
        pipeline_review_status = str(payload.get("pipeline_review_status", "")).strip()

        return {
            "id": event_id,
            "created_at": payload.get("created_at") or utc_now(),
            "updated_at": utc_now(),
            "session_name": payload.get("session_name", "live"),
            "source_name": payload.get("source_name", ""),
            "source_path": payload.get("source_path", ""),
            "source_type": payload.get("source_type", "stream"),
            "frame_index": normalize_int(payload.get("frame_index")),
            "timestamp_sec": normalize_float(payload.get("timestamp_sec")),
            "frame_path": str(payload.get("frame_path", "") or ""),
            "crop_path": str(payload.get("crop_path", "") or ""),
            "annotated_path": str(payload.get("annotated_path", "") or ""),
            "label_path": str(payload.get("label_path", "") or ""),
            "pred_label": pred_label,
            "pred_confidence": pred_confidence,
            "qwen_label": qwen_label,
            "qwen_confidence": normalize_float(payload.get("qwen_confidence")),
            "qwen_reason": str(payload.get("qwen_reason", "")),
            "qwen_agrees": normalize_bool_string(payload.get("qwen_agrees")),
            "pipeline_review_status": pipeline_review_status,
            "bbox_xyxy_json": json.dumps(safe_json_load(payload.get("bbox_xyxy"), [])),
            "bbox_xywhn_json": json.dumps(safe_json_load(payload.get("bbox_xywhn"), [])),
            "final_label": str(payload.get("final_label", "")),
            "final_bbox_xywhn_json": json.dumps(safe_json_load(payload.get("final_bbox_xywhn"), []))
            if payload.get("final_bbox_xywhn")
            else "",
            "review_status": payload.get("review_status", "pending"),
            "review_outcome": payload.get("review_outcome", ""),
            "review_notes": payload.get("review_notes", ""),
            "error_tag": payload.get("error_tag", ""),
            "reviewer": payload.get("reviewer", ""),
            "reviewed_at": payload.get("reviewed_at", ""),
            "priority": normalize_float(
                payload.get(
                    "priority",
                    self._compute_priority(
                        pred_label=pred_label,
                        pred_confidence=pred_confidence,
                        qwen_label=qwen_label,
                        pipeline_review_status=pipeline_review_status,
                    ),
                )
            ),
            "model_version": payload.get("model_version", "best.pt"),
            "metadata_json": json.dumps(payload.get("metadata", {})),
        }

    def _upsert_event(self, conn: sqlite3.Connection, event_id: str, event: dict[str, Any]) -> None:
        conn.execute(
            """
            INSERT INTO review_events (
                id, created_at, updated_at, session_name, source_name, source_path, source_type,
                frame_index, timestamp_sec, frame_path, crop_path, annotated_path, label_path,
                pred_label, pred_confidence, qwen_label, qwen_confidence, qwen_reason, qwen_agrees,
                pipeline_review_status, bbox_xyxy_json, bbox_xywhn_json,
                final_label, final_bbox_xywhn_json, review_status, review_outcome,
                review_notes, error_tag, reviewer, reviewed_at, priority, model_version, metadata_json
            )
            VALUES (
                :id, :created_at, :updated_at, :session_name, :source_name, :source_path, :source_type,
                :frame_index, :timestamp_sec, :frame_path, :crop_path, :annotated_path, :label_path,
                :pred_label, :pred_confidence, :qwen_label, :qwen_confidence, :qwen_reason, :qwen_agrees,
                :pipeline_review_status, :bbox_xyxy_json, :bbox_xywhn_json,
                :final_label, :final_bbox_xywhn_json, :review_status, :review_outcome,
                :review_notes, :error_tag, :reviewer, :reviewed_at, :priority, :model_version, :metadata_json
            )
            ON CONFLICT(id) DO UPDATE SET
                updated_at = excluded.updated_at,
                session_name = excluded.session_name,
                source_name = excluded.source_name,
                source_path = excluded.source_path,
                source_type = excluded.source_type,
                frame_index = excluded.frame_index,
                timestamp_sec = excluded.timestamp_sec,
                frame_path = excluded.frame_path,
                crop_path = excluded.crop_path,
                annotated_path = excluded.annotated_path,
                label_path = excluded.label_path,
                pred_label = excluded.pred_label,
                pred_confidence = excluded.pred_confidence,
                qwen_label = excluded.qwen_label,
                qwen_confidence = excluded.qwen_confidence,
                qwen_reason = excluded.qwen_reason,
                qwen_agrees = excluded.qwen_agrees,
                pipeline_review_status = excluded.pipeline_review_status,
                bbox_xyxy_json = excluded.bbox_xyxy_json,
                bbox_xywhn_json = excluded.bbox_xywhn_json,
                final_label = excluded.final_label,
                final_bbox_xywhn_json = excluded.final_bbox_xywhn_json,
                review_status = excluded.review_status,
                review_outcome = excluded.review_outcome,
                review_notes = excluded.review_notes,
                error_tag = excluded.error_tag,
                reviewer = excluded.reviewer,
                reviewed_at = excluded.reviewed_at,
                priority = excluded.priority,
                model_version = excluded.model_version,
                metadata_json = excluded.metadata_json
            """,
            {**event, "id": event_id},
        )

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        event = dict(row)
        event["bbox_xyxy"] = safe_json_load(event.pop("bbox_xyxy_json"), [])
        event["bbox_xywhn"] = safe_json_load(event.pop("bbox_xywhn_json"), [])
        event["final_bbox_xywhn"] = safe_json_load(event.pop("final_bbox_xywhn_json"), [])
        event["metadata"] = safe_json_load(event.pop("metadata_json"), {})
        event["pred_confidence"] = round(normalize_float(event["pred_confidence"]), 4)
        event["qwen_confidence"] = round(normalize_float(event["qwen_confidence"]), 4)
        event["frame_path_abs"] = event.get("frame_path", "")
        event["crop_path_abs"] = event.get("crop_path", "")
        event["annotated_path_abs"] = event.get("annotated_path", "")
        event["label_path_abs"] = event.get("label_path", "")
        return event

    @staticmethod
    def _resolve_session_asset(session_root: Path, raw_path: str) -> str:
        if not raw_path:
            return ""
        candidate = Path(raw_path)
        if candidate.is_absolute():
            return str(candidate)
        return str((session_root / raw_path).resolve())

    @staticmethod
    def _compute_priority(
        pred_label: str,
        pred_confidence: float,
        qwen_label: str,
        pipeline_review_status: str,
    ) -> float:
        priority = max(0.0, 100.0 - (pred_confidence * 100.0))
        priority += PIPELINE_PRIORITIES.get(pipeline_review_status, 0)
        if pred_label == "frelon":
            priority += 25
        if qwen_label == "uncertain":
            priority += 12
        elif qwen_label and qwen_label != pred_label:
            priority += 20
        return round(priority, 2)
