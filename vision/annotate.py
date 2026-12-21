"""Annoter une vidéo de ruche filmée de loin ou à la main.

L'image est découpée en zones agrandies pour que les abeilles soient assez
grandes pour le modèle. Sont écartées les détections trop grandes, trop brèves,
immobiles, ou déjà présentes sur le décor vide (la médiane des images).

    python annotate.py ruche.mp4 sortie.webp --start 4 --duration 6 --crop 270 930 800 500
"""
import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO

TILES = ((200, 416), (266, 640))  # côté de la zone en pixels, taille donnée au modèle
CONFIDENCE = 0.25
MIN_SIZE, MAX_SIZE = 12, 75       # côté d'un insecte, en pixels
MIN_MOTION = 0.15                 # part du cadre qui diffère du décor fixe
DECOR_RADIUS = 32                 # distance à un faux insecte du décor, en pixels
MIN_HITS, MAX_GAP = 3, 4          # images détectées, images manquées tolérées
COLORS = {0: (60, 60, 235), 1: (60, 200, 255)}


def read(path, start, duration, crop, step):
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS) or 25
    capture.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    frames = []
    for index in range(int(duration * fps)):
        ok, frame = capture.read()
        if not ok:
            break
        if index % step == 0:
            if crop:
                x, y, w, h = crop
                frame = frame[y:y + h, x:x + w]
            frames.append(frame)
    capture.release()
    if not frames:
        raise SystemExit(f"Aucune image lue dans {path}")
    return frames, fps / step


def stabilise(frames):
    """Matrices qui ramènent chaque image sur celle du milieu."""
    sift, matcher = cv2.SIFT_create(1500), cv2.BFMatcher()
    points, reference = sift.detectAndCompute(cv2.cvtColor(frames[len(frames) // 2], cv2.COLOR_BGR2GRAY), None)
    matrices = []
    for frame in frames:
        keys, desc = sift.detectAndCompute(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), None)
        good = [a for a, b in matcher.knnMatch(desc, reference, k=2) if a.distance < 0.7 * b.distance]
        matrix = None
        if len(good) >= 4:
            matrix, _ = cv2.estimateAffinePartial2D(np.float32([keys[m.queryIdx].pt for m in good]),
                                                    np.float32([points[m.trainIdx].pt for m in good]))
        matrices.append(np.eye(2, 3) if matrix is None else matrix)
    return matrices


def detect(model, frame):
    height, width = frame.shape[:2]
    boxes, scores, classes = [], [], []
    for side, size in TILES:
        side = min(side, height, width)
        corners = [(min(x, width - side), min(y, height - side))
                   for y in range(0, max(1, height - side // 2), side // 2)
                   for x in range(0, max(1, width - side // 2), side // 2)]
        tiles = [frame[y:y + side, x:x + side] for x, y in corners]
        for result, (x, y) in zip(model.predict(tiles, imgsz=size, conf=CONFIDENCE, verbose=False), corners):
            for box, score, label in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist(), result.boxes.cls.tolist()):
                w, h = box[2] - box[0], box[3] - box[1]
                if min(w, h) >= MIN_SIZE and max(w, h) <= MAX_SIZE:
                    boxes.append([box[0] + x, box[1] + y, w, h])
                    scores.append(score)
                    classes.append(int(label))
    keep = cv2.dnn.NMSBoxes(boxes, scores, CONFIDENCE, 0.3) if boxes else []
    return [(np.array(boxes[i]), classes[i]) for i in np.array(keep).flatten()]


def motion(box, matrix, difference):
    x, y, w, h = box
    corners = matrix @ np.array([[x, x + w], [y, y + h], [1, 1]])
    (x0, x1), (y0, y1) = np.clip(corners, 0, None).astype(int)
    area = difference[y0:y1 + 1, x0:x1 + 1]
    return float((area > 45).mean()) if area.size else 0.0


def centre_on_reference(box, matrix):
    return matrix @ np.array([box[0] + box[2] / 2, box[1] + box[3] / 2, 1])


def track(detections):
    """Relie les détections proches d'une image à l'autre et comble les petits trous."""
    tracks = []
    for index, found in enumerate(detections):
        free = [t for t in tracks if index - max(t["boxes"]) <= MAX_GAP]
        for box, label in found:
            centre = box[:2] + box[2:] / 2
            distances = [(np.linalg.norm(t["boxes"][max(t["boxes"])][:2] + t["boxes"][max(t["boxes"])][2:] / 2 - centre), i)
                         for i, t in enumerate(free)]
            distance, best = min(distances, default=(np.inf, None))
            if distance < 40:
                target = free.pop(best)
            else:
                target = {"boxes": {}, "labels": []}
                tracks.append(target)
            target["boxes"][index] = box
            target["labels"].append(label)
    output = [[] for _ in detections]
    for item in tracks:
        seen = sorted(item["boxes"])
        if len(seen) < MIN_HITS:
            continue
        label = max(set(item["labels"]), key=item["labels"].count)
        for index in range(seen[0], seen[-1] + 1):
            box = [np.interp(index, seen, [item["boxes"][s][k] for s in seen]) for k in range(4)]
            output[index].append((box, label))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="fichier .webp animé")
    parser.add_argument("--model", default=str(Path(__file__).parent / "models" / "best.pt"))
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--duration", type=float, default=6)
    parser.add_argument("--crop", type=int, nargs=4, metavar=("X", "Y", "L", "H"))
    parser.add_argument("--step", type=int, default=2, help="garder une image sur N")
    args = parser.parse_args()

    frames, fps = read(args.source, args.start, args.duration, args.crop, args.step)
    model = YOLO(args.model)
    height, width = frames[0].shape[:2]
    matrices = stabilise(frames)
    fixed = [cv2.warpAffine(f, m, (width, height), borderMode=cv2.BORDER_REPLICATE) for f, m in zip(frames, matrices)]
    background = np.median(np.stack(fixed[::3]), axis=0).astype(np.uint8)
    decor = [box[:2] + box[2:] / 2 for box, _ in detect(model, background)]
    detections = []
    for frame, matrix, still in zip(frames, matrices, fixed):
        difference = cv2.absdiff(still, background).max(axis=2)
        detections.append([
            (box, label) for box, label in detect(model, frame)
            if motion(box, matrix, difference) >= MIN_MOTION
            and all(np.linalg.norm(centre_on_reference(box, matrix) - point) > DECOR_RADIUS for point in decor)
        ])

    images, counts = [], {name: 0 for name in model.names.values()}
    for frame, found in zip(frames, track(detections)):
        for (x, y, w, h), label in found:
            counts[model.names[label]] += 1
            cv2.rectangle(frame, (int(x) - 2, int(y) - 2), (int(x + w) + 2, int(y + h) + 2), COLORS[label], 2, cv2.LINE_AA)
        images.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
    images[0].save(args.output, save_all=True, append_images=images[1:], duration=round(1000 / fps), loop=0, quality=40, method=3)
    print(f"{len(images)} images, cadres dessinés : {counts}")


if __name__ == "__main__":
    main()
