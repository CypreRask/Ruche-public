import argparse
import base64
import csv
import json
import re
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import requests
from ultralytics import YOLO


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}
DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "models" / "best.pt"


@dataclass
class DetectionRecord:
    item_id: str
    source_name: str
    source_path: str
    source_type: str
    frame_index: int
    timestamp_sec: float
    frame_path: str
    annotated_path: str
    label_path: str
    crop_path: str
    predicted_class: str
    predicted_confidence: float
    bbox_xyxy: str
    bbox_xywhn: str
    review_status: str
    llm_label: str
    llm_confidence: str
    llm_agrees: str
    llm_reason: str
    manual_label: str
    manual_notes: str


def sanitize_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    return cleaned.strip("._") or "item"


def ensure_dirs(base_dir: Path) -> dict[str, Path]:
    paths = {
        "base": base_dir,
        "frames": base_dir / "frames",
        "annotated": base_dir / "annotated",
        "labels": base_dir / "labels",
        "crops": base_dir / "crops",
        "review": base_dir / "review",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def dump_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def relative_to(base_dir: Path, path: Path) -> str:
    return path.relative_to(base_dir).as_posix()


class OllamaVisionVerifier:
    def __init__(self, base_url: str, model: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def is_available(self) -> tuple[bool, str]:
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=self.timeout)
            response.raise_for_status()
            return True, ""
        except requests.RequestException as exc:
            return False, str(exc)

    def verify_crop(self, crop_path: Path) -> dict[str, Any]:
        image_b64 = base64.b64encode(crop_path.read_bytes()).decode("utf-8")
        prompt = (
            "Tu verifies un crop centre sur un insecte pour un projet de ruche. "
            "Classes autorisees: abeille, frelon, uncertain. "
            "Reponds en JSON strict avec les cles label, confidence, reason. "
            "confidence doit etre un nombre entre 0 et 1. "
            "Si l'image est trop floue, trop petite ou ambigue, reponds uncertain."
        )
        payload = {
            "model": self.model,
            "prompt": prompt,
            "images": [image_b64],
            "stream": False,
            "format": "json",
        }
        response = requests.post(
            f"{self.base_url}/api/generate",
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        raw = body.get("response", "")
        parsed = self._extract_json(raw)
        label = str(parsed.get("label", "uncertain")).strip().lower()
        if label not in {"abeille", "frelon", "uncertain"}:
            label = "uncertain"

        confidence = parsed.get("confidence", 0.0)
        try:
            confidence = max(0.0, min(1.0, float(confidence)))
        except (TypeError, ValueError):
            confidence = 0.0

        reason = str(parsed.get("reason", "")).strip()
        return {
            "label": label,
            "confidence": confidence,
            "reason": reason,
            "raw": raw,
        }

    @staticmethod
    def _extract_json(raw: str) -> dict[str, Any]:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if not match:
                return {}
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {}


def write_labels(label_path: Path, yolo_rows: list[str]) -> None:
    label_path.write_text("\n".join(yolo_rows), encoding="utf-8")


def save_frame(path: Path, frame) -> None:
    cv2.imwrite(str(path), frame)


def should_send_to_llm(class_name: str, confidence: float, args, verifier_enabled: bool, llm_reviews_used: int) -> bool:
    if not verifier_enabled:
        return False
    if llm_reviews_used >= args.max_llm_reviews:
        return False
    if confidence < args.review_threshold:
        return True
    if class_name in args.priority_classes:
        return True
    return False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pipeline d'auto-annotation YOLO + verification Qwen/Ollama"
    )
    parser.add_argument("--source", required=True, help="Video, image, dossier, webcam index ou URL")
    parser.add_argument("--output", default="runs/review_pipeline/session", help="Dossier de sortie")
    parser.add_argument("--model", default=str(DEFAULT_MODEL), help="Chemin vers le modele YOLO .pt")
    parser.add_argument("--imgsz", type=int, default=640, help="Resolution d'inference YOLO")
    parser.add_argument("--conf", type=float, default=0.25, help="Seuil de confiance YOLO")
    parser.add_argument("--iou", type=float, default=0.45, help="Seuil IoU/NMS YOLO")
    parser.add_argument("--frame-step", type=int, default=15, help="Traiter 1 frame toutes les N frames")
    parser.add_argument("--max-frames", type=int, default=0, help="Limiter le nombre de frames traitees (0 = illimite)")
    parser.add_argument("--save-all-sampled-frames", action="store_true", help="Sauver aussi les frames sans detection")
    parser.add_argument("--write-empty-labels", action="store_true", help="Creer un .txt vide pour les frames sans detection")
    parser.add_argument("--review-threshold", type=float, default=0.55, help="Seuil sous lequel on demande une verification LLM")
    parser.add_argument("--priority-classes", nargs="*", default=["frelon"], help="Classes toujours prioritaires pour revue")
    parser.add_argument("--max-llm-reviews", type=int, default=20, help="Nombre max de crops envoyes a Ollama")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434", help="URL du serveur Ollama")
    parser.add_argument("--ollama-model", default="qwen3.5:9b", help="Modele Ollama vision")
    parser.add_argument("--ollama-timeout", type=float, default=120.0, help="Timeout Ollama par requete")
    parser.add_argument("--disable-llm", action="store_true", help="Desactiver la verification Ollama")
    return parser.parse_args()


def resolve_sources(source_arg: str) -> list[tuple[str, str, Any]]:
    source_path = Path(source_arg)
    if source_path.exists():
        if source_path.is_dir():
            entries: list[tuple[str, str, Any]] = []
            for child in sorted(source_path.iterdir()):
                suffix = child.suffix.lower()
                if child.is_file() and suffix in IMAGE_SUFFIXES:
                    entries.append(("image", child.name, child))
                elif child.is_file() and suffix in VIDEO_SUFFIXES:
                    entries.append(("video", child.name, child))
            return entries
        suffix = source_path.suffix.lower()
        if suffix in IMAGE_SUFFIXES:
            return [("image", source_path.name, source_path)]
        return [("video", source_path.name, source_path)]

    if source_arg.isdigit():
        return [("stream", f"webcam_{source_arg}", int(source_arg))]

    return [("stream", sanitize_name(source_arg), source_arg)]


def process_image(
    source_path: Path,
    model: YOLO,
    args: argparse.Namespace,
    out_dirs: dict[str, Path],
    verifier: OllamaVisionVerifier | None,
    llm_state: dict[str, int],
    records: list[DetectionRecord],
    counters: Counter,
) -> None:
    frame = cv2.imread(str(source_path))
    if frame is None:
        print(f"[WARN] Impossible de lire l'image {source_path}")
        return
    process_frame(
        frame=frame,
        model=model,
        args=args,
        out_dirs=out_dirs,
        verifier=verifier,
        llm_state=llm_state,
        records=records,
        counters=counters,
        source_name=source_path.name,
        source_path=str(source_path),
        source_type="image",
        frame_index=0,
        timestamp_sec=0.0,
    )


def process_video_like(
    source_value: Any,
    source_name: str,
    source_type: str,
    model: YOLO,
    args: argparse.Namespace,
    out_dirs: dict[str, Path],
    verifier: OllamaVisionVerifier | None,
    llm_state: dict[str, int],
    records: list[DetectionRecord],
    counters: Counter,
) -> None:
    capture = cv2.VideoCapture(source_value)
    if not capture.isOpened():
        print(f"[WARN] Impossible d'ouvrir {source_name}")
        return

    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        fps = 0.0

    raw_frame_index = -1
    processed_frames = 0

    while True:
        ok, frame = capture.read()
        if not ok:
            break

        raw_frame_index += 1
        if args.frame_step > 1 and raw_frame_index % args.frame_step != 0:
            continue

        processed_frames += 1
        if args.max_frames and processed_frames > args.max_frames:
            break

        timestamp_sec = raw_frame_index / fps if fps > 0 else float(raw_frame_index)
        process_frame(
            frame=frame,
            model=model,
            args=args,
            out_dirs=out_dirs,
            verifier=verifier,
            llm_state=llm_state,
            records=records,
            counters=counters,
            source_name=source_name,
            source_path=str(source_value),
            source_type=source_type,
            frame_index=raw_frame_index,
            timestamp_sec=timestamp_sec,
        )

    capture.release()


def process_frame(
    frame,
    model: YOLO,
    args: argparse.Namespace,
    out_dirs: dict[str, Path],
    verifier: OllamaVisionVerifier | None,
    llm_state: dict[str, int],
    records: list[DetectionRecord],
    counters: Counter,
    source_name: str,
    source_path: str,
    source_type: str,
    frame_index: int,
    timestamp_sec: float,
) -> None:
    source_slug = sanitize_name(Path(source_name).stem)
    frame_stem = f"{source_slug}_f{frame_index:06d}"

    result = model.predict(
        frame,
        imgsz=args.imgsz,
        conf=args.conf,
        iou=args.iou,
        verbose=False,
    )[0]

    boxes = result.boxes
    has_detections = boxes is not None and len(boxes) > 0

    frame_path = out_dirs["frames"] / f"{frame_stem}.jpg"
    annotated_path = out_dirs["annotated"] / f"{frame_stem}.jpg"
    label_path = out_dirs["labels"] / f"{frame_stem}.txt"

    should_save_frame = has_detections or args.save_all_sampled_frames or args.write_empty_labels
    if should_save_frame:
        save_frame(frame_path, frame)

    yolo_rows: list[str] = []
    if boxes is not None:
        for box in boxes:
            xywhn = box.xywhn[0].tolist()
            cls_id = int(box.cls[0])
            yolo_rows.append(
                f"{cls_id} {xywhn[0]:.6f} {xywhn[1]:.6f} {xywhn[2]:.6f} {xywhn[3]:.6f}"
            )

    if has_detections or args.write_empty_labels:
        write_labels(label_path, yolo_rows)

    if has_detections:
        save_frame(annotated_path, result.plot())
        counters["frames_with_detections"] += 1
    else:
        counters["frames_without_detections"] += 1
        return

    names = result.names if isinstance(result.names, dict) else {}
    height, width = frame.shape[:2]

    for det_idx, box in enumerate(boxes):
        cls_id = int(box.cls[0])
        class_name = str(names.get(cls_id, cls_id))
        confidence = float(box.conf[0])
        xyxy = box.xyxy[0].tolist()
        xywhn = box.xywhn[0].tolist()

        x1 = max(0, min(width - 1, int(round(xyxy[0]))))
        y1 = max(0, min(height - 1, int(round(xyxy[1]))))
        x2 = max(0, min(width, int(round(xyxy[2]))))
        y2 = max(0, min(height, int(round(xyxy[3]))))
        if x2 <= x1 or y2 <= y1:
            continue

        crop = frame[y1:y2, x1:x2]
        class_dir = out_dirs["crops"] / sanitize_name(class_name)
        class_dir.mkdir(parents=True, exist_ok=True)
        crop_path = class_dir / f"{frame_stem}_d{det_idx:02d}.jpg"
        save_frame(crop_path, crop)

        review_status = "auto_accepted"
        llm_label = ""
        llm_confidence = ""
        llm_agrees = ""
        llm_reason = ""

        requires_manual_review = confidence < args.review_threshold or class_name in args.priority_classes
        should_use_llm = should_send_to_llm(
            class_name=class_name,
            confidence=confidence,
            args=args,
            verifier_enabled=verifier is not None,
            llm_reviews_used=llm_state["used"],
        )

        if should_use_llm and verifier is not None:
            try:
                llm_result = verifier.verify_crop(crop_path)
                llm_state["used"] += 1
                llm_label = llm_result["label"]
                llm_confidence = f"{llm_result['confidence']:.2f}"
                llm_agrees = str(llm_label == class_name).lower()
                llm_reason = llm_result["reason"]

                if llm_label == class_name:
                    review_status = "llm_confirmed"
                elif llm_label == "uncertain":
                    review_status = "needs_manual_review"
                else:
                    review_status = "llm_disagrees"
            except requests.RequestException as exc:
                review_status = "needs_manual_review"
                llm_reason = f"ollama_error: {exc}"
        elif requires_manual_review:
            review_status = "needs_manual_review"

        record = DetectionRecord(
            item_id=f"{frame_stem}_d{det_idx:02d}",
            source_name=source_name,
            source_path=source_path,
            source_type=source_type,
            frame_index=frame_index,
            timestamp_sec=round(timestamp_sec, 3),
            frame_path=relative_to(out_dirs["base"], frame_path) if frame_path.exists() else "",
            annotated_path=relative_to(out_dirs["base"], annotated_path) if annotated_path.exists() else "",
            label_path=relative_to(out_dirs["base"], label_path) if label_path.exists() else "",
            crop_path=relative_to(out_dirs["base"], crop_path),
            predicted_class=class_name,
            predicted_confidence=round(confidence, 4),
            bbox_xyxy=json.dumps([x1, y1, x2, y2]),
            bbox_xywhn=json.dumps([round(v, 6) for v in xywhn]),
            review_status=review_status,
            llm_label=llm_label,
            llm_confidence=llm_confidence,
            llm_agrees=llm_agrees,
            llm_reason=llm_reason,
            manual_label="",
            manual_notes="",
        )
        records.append(record)
        counters["detections_total"] += 1
        counters[f"class_{class_name}"] += 1
        counters[f"review_{review_status}"] += 1


def write_csv(records: list[DetectionRecord], output_path: Path) -> None:
    fieldnames = list(DetectionRecord.__dataclass_fields__.keys())
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(record.__dict__)


def write_jsonl(records: list[DetectionRecord], output_path: Path) -> None:
    with output_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record.__dict__, ensure_ascii=False) + "\n")


def build_html_report(records: list[DetectionRecord], output_path: Path) -> None:
    review_items = [r for r in records if r.review_status != "auto_accepted"]
    rows = []
    for record in review_items:
        rows.append(
            f"""
            <tr>
              <td><img src="{record.crop_path}" alt="{record.item_id}"></td>
              <td>{record.item_id}</td>
              <td>{record.predicted_class}</td>
              <td>{record.predicted_confidence:.2f}</td>
              <td>{record.review_status}</td>
              <td>{record.llm_label or '-'}</td>
              <td>{record.llm_confidence or '-'}</td>
              <td>{record.llm_reason or '-'}</td>
              <td>{record.source_name}</td>
            </tr>
            """
        )

    html = f"""<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <title>Review Queue</title>
  <style>
    body {{
      font-family: Arial, sans-serif;
      background: #f4f4f4;
      color: #111;
      margin: 0;
      padding: 24px;
    }}
    h1 {{
      margin-top: 0;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: #fff;
    }}
    th, td {{
      border: 1px solid #ddd;
      padding: 8px;
      vertical-align: top;
      text-align: left;
    }}
    th {{
      background: #f0f0f0;
    }}
    img {{
      width: 180px;
      height: auto;
      display: block;
      background: #000;
    }}
    .note {{
      margin-bottom: 16px;
      color: #444;
    }}
  </style>
</head>
<body>
  <h1>Review Queue</h1>
  <p class="note">Items a verifier manuellement: {len(review_items)}. Le CSV de reference est dans <code>review/review.csv</code>.</p>
  <table>
    <thead>
      <tr>
        <th>Crop</th>
        <th>ID</th>
        <th>YOLO</th>
        <th>Conf</th>
        <th>Status</th>
        <th>LLM</th>
        <th>LLM conf</th>
        <th>Raison</th>
        <th>Source</th>
      </tr>
    </thead>
    <tbody>
      {''.join(rows) if rows else '<tr><td colspan="9">Aucun item a revoir.</td></tr>'}
    </tbody>
  </table>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")


def main() -> None:
    args = parse_args()
    args.priority_classes = {name.strip().lower() for name in args.priority_classes if name.strip()}
    out_dirs = ensure_dirs(Path(args.output).resolve())

    model_path = Path(args.model)
    if not model_path.exists():
        raise FileNotFoundError(f"Modele introuvable: {model_path}")

    print(f"[INFO] Chargement modele: {model_path}")
    model = YOLO(str(model_path))

    verifier: OllamaVisionVerifier | None = None
    if not args.disable_llm:
        candidate = OllamaVisionVerifier(args.ollama_url, args.ollama_model, args.ollama_timeout)
        ok, message = candidate.is_available()
        if ok:
            verifier = candidate
            print(f"[INFO] Ollama disponible: {args.ollama_model}")
        else:
            print(f"[WARN] Ollama indisponible, revue manuelle uniquement: {message}")

    sources = resolve_sources(args.source)
    if not sources:
        raise FileNotFoundError(f"Aucune source exploitable trouvee dans {args.source}")

    records: list[DetectionRecord] = []
    counters: Counter = Counter()
    llm_state = {"used": 0}
    started = time.time()

    for source_type, source_name, source_value in sources:
        print(f"[INFO] Traitement {source_type}: {source_name}")
        if source_type == "image":
            process_image(
                source_path=source_value,
                model=model,
                args=args,
                out_dirs=out_dirs,
                verifier=verifier,
                llm_state=llm_state,
                records=records,
                counters=counters,
            )
        else:
            process_video_like(
                source_value=source_value,
                source_name=source_name,
                source_type=source_type,
                model=model,
                args=args,
                out_dirs=out_dirs,
                verifier=verifier,
                llm_state=llm_state,
                records=records,
                counters=counters,
            )

    review_csv = out_dirs["review"] / "review.csv"
    review_jsonl = out_dirs["review"] / "review.jsonl"
    summary_json = out_dirs["review"] / "summary.json"
    report_html = out_dirs["base"] / "review_report.html"

    write_csv(records, review_csv)
    write_jsonl(records, review_jsonl)
    build_html_report(records, report_html)

    summary = {
        "source": args.source,
        "model": str(model_path),
        "ollama_model": args.ollama_model if verifier is not None else "",
        "elapsed_sec": round(time.time() - started, 2),
        "records": len(records),
        "llm_reviews_used": llm_state["used"],
        "counters": dict(counters),
        "artifacts": {
            "csv": str(review_csv),
            "jsonl": str(review_jsonl),
            "report_html": str(report_html),
        },
    }
    dump_json(summary_json, summary)

    print("[OK] Pipeline termine")
    print(f"[OK] Records: {len(records)}")
    print(f"[OK] CSV: {review_csv}")
    print(f"[OK] HTML: {report_html}")
    print(f"[OK] LLM reviews: {llm_state['used']}")


if __name__ == "__main__":
    main()
