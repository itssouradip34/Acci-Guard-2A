"""Exhaust smoke screening.  python smoke.py collect|split|train|run [video or camera]
Needs anpr.py in the same folder."""
import csv
import random
import shutil
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

CLASSES = ["very_dark", "dark", "greyish", "whitish", "normal", "no_smoke"]
RAW, DATA, OUT = Path("smoke_raw"), Path("smoke_data"), Path("smoke_alerts")
MODEL = Path("runs/classify/smoke/weights/best.pt")


def vehicles(source):
    """Yield (frame_no, frame, [(track_id, crop)]) for cars, buses and trucks."""
    from ultralytics import YOLO
    detector = YOLO("yolo11n.pt")
    video = cv2.VideoCapture(int(source) if source.isdigit() else source)
    if not video.isOpened():
        sys.exit(f"Cannot open {source}")
    n = 0
    while True:
        ok, frame = video.read()
        if not ok:
            break
        n += 1
        boxes = detector.track(frame, persist=True, classes=[2, 5, 7], verbose=False)[0].boxes
        found = []
        if boxes.id is not None:
            h, w = frame.shape[:2]
            for (x1, y1, x2, y2), tid in zip(boxes.xyxy.tolist(), boxes.id.int().tolist()):
                px, py = (x2 - x1) * 0.4, (y2 - y1) * 0.25  # margin so smoke is inside
                crop = frame[int(max(0, y1 - py)):int(min(h, y2 + py)),
                             int(max(0, x1 - px)):int(min(w, x2 + px))].copy()
                found.append((tid, crop))
        yield n, frame, found
    video.release()


def collect(source):
    RAW.mkdir(exist_ok=True)
    for c in CLASSES:
        (RAW / "sorted" / c).mkdir(parents=True, exist_ok=True)
    name = Path(source).stem if not source.isdigit() else datetime.now().strftime("cam%Y%m%d%H%M")
    for n, frame, found in vehicles(source):
        if n % 10 == 0:
            for tid, crop in found:
                cv2.imwrite(str(RAW / f"{name}__{tid}_{n}.jpg"), crop)
        if source.isdigit() or "://" in source:
            cv2.imshow("collect (press q to stop)", frame)
            if cv2.waitKey(1) == ord("q"):
                break
    print(f"Saved crops in {RAW}. Move them into {RAW / 'sorted'}/<class>.")


def split():
    """Split by video, so near-identical frames never land in both train and val."""
    files = [(c, f) for c in CLASSES for f in (RAW / "sorted" / c).glob("*.jpg")]
    videos = sorted({f.name.split("__")[0] for _, f in files})
    if len(videos) < 2:
        sys.exit("Need sorted crops from at least 2 different videos.")
    random.seed(0)
    random.shuffle(videos)
    val = set(videos[:max(1, len(videos) // 5)])
    if DATA.exists():
        shutil.rmtree(DATA)
    count = {(s, c): 0 for s in ("train", "val") for c in CLASSES}
    for c, f in files:
        s = "val" if f.name.split("__")[0] in val else "train"
        (DATA / s / c).mkdir(parents=True, exist_ok=True)
        shutil.copy(f, DATA / s / c / f.name)
        count[s, c] += 1
    for c in CLASSES:
        print(f"{c:10} train {count['train', c]:5}  val {count['val', c]:5}")
    if 0 in count.values():
        print("WARNING: every class needs images in both train and val. Add videos before training.")


def train():
    from ultralytics import YOLO
    YOLO("yolo11n-cls.pt").train(data=str(DATA), epochs=30, imgsz=224, batch=32, device=0,
                                 workers=0, project=str(Path("runs/classify").resolve()),
                                 name="smoke", exist_ok=True, hsv_v=0.1, hsv_s=0.2, erasing=0.0)


def report(tid, v):
    if len(v["scores"]) < 10:  # too few frames to judge
        return
    mean = np.mean(v["scores"], axis=0)
    s = dict(zip(v["names"], mean))
    black = s["very_dark"] + s["dark"]
    pale = s["greyish"] + s["whitish"]
    if black >= 0.6:
        alert = ("Heavy black smoke: inspect." if s["very_dark"] > s["dark"]
                 else "Black smoke: inspect.")
    elif pale >= 0.6:
        alert = "Grey or white smoke: check."
    else:
        alert = ""
    when = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    plate = v["plate"] or "UNREAD"
    image = ""
    if alert:
        image = str(OUT / f"{datetime.now():%Y%m%d_%H%M%S}_{tid}.jpg")
        cv2.imwrite(image, v["image"])
        print(f"\a[{when}] {plate}: {alert}")
    log = OUT / "log.csv"
    new = not log.exists()
    with log.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "plate", "plate_ok", *CLASSES, "alert", "image"])
        w.writerow([when, plate, v["ok"], *[f"{s[c]:.2f}" for c in CLASSES], alert, image])


def run(source):
    from fast_alpr import ALPR
    from ultralytics import YOLO
    from anpr import check
    model, alpr = YOLO(str(MODEL)), ALPR()
    OUT.mkdir(exist_ok=True)
    tracks = {}
    for n, frame, found in vehicles(source):
        for tid, crop in found:
            probs = model(crop, verbose=False)[0].probs.data.cpu().numpy()
            v = tracks.setdefault(tid, {"scores": [], "names": [model.names[i] for i in range(len(probs))],
                                        "plate": "", "ok": False, "conf": 0, "dark": -1})
            v["scores"].append(probs)
            v["seen"] = n
            dark = sum(p for p, c in zip(probs, v["names"]) if c in ("very_dark", "dark"))
            if dark > v["dark"]:
                v["dark"], v["image"] = dark, crop
            if n % 5 == 0:
                for r in alpr.predict(crop):
                    if r.ocr is None:
                        continue
                    conf = float(np.mean(r.ocr.confidence))
                    if conf > v["conf"]:
                        v["plate"], v["ok"] = check(r.ocr.text)
                        v["conf"] = conf
        for tid in [t for t, v in tracks.items() if n - v["seen"] > 30]:
            report(tid, tracks.pop(tid))
        cv2.imshow("smoke screening (press q to stop)", frame)
        if cv2.waitKey(1) == ord("q"):
            break
    for tid, v in tracks.items():
        report(tid, v)


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    source = sys.argv[2] if len(sys.argv) > 2 else "0"
    if step == "collect":
        collect(source)
    elif step == "split":
        split()
    elif step == "train":
        train()
    elif step == "run":
        run(source)
    else:
        print(__doc__)
