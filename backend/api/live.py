"""Live frame analysis. Frames are processed in memory and never saved."""
import os
import threading
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

router = APIRouter()
_lock = threading.Lock()
SMOKE = Path(os.getenv("KRSIP_SMOKE_MODEL", r"D:\acci guard new\runs\classify\smoke\weights\best.pt"))


@lru_cache(maxsize=1)
def models():
    from fast_alpr import ALPR
    from ultralytics import YOLO
    return YOLO("yolo11n.pt"), ALPR(), YOLO(str(SMOKE)) if SMOKE.exists() else None


def people_in_truck(boxes):
    """People seen inside the largest truck, or None if no truck was found."""
    trucks = [b.xyxy[0].tolist() for b in boxes if int(b.cls) == 7]
    if not trucks:
        return None
    tx1, ty1, tx2, ty2 = max(trucks, key=lambda t: (t[2] - t[0]) * (t[3] - t[1]))
    count = 0
    for b in boxes:
        if int(b.cls) != 0 or float(b.conf) < 0.35:
            continue
        x1, y1, x2, y2 = b.xyxy[0].tolist()
        inside = max(0, min(x2, tx2) - max(x1, tx1)) * max(0, min(y2, ty2) - max(y1, ty1))
        area = (x2 - x1) * (y2 - y1)
        # Mostly inside the truck and in its upper part, to skip people on the road.
        if area > 0 and inside / area >= 0.8 and (y1 + y2) / 2 <= ty1 + 0.7 * (ty2 - ty1):
            count += 1
    return count


def analyse(data: bytes):
    try:
        import cv2
        import numpy as np
        from detector.anpr import check
        with _lock:
            detector, alpr, smoke = models()
            image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise HTTPException(400, "Not a readable image")
            boxes = detector(image, classes=[0, 2, 5, 7], verbose=False)[0].boxes
            found = [b for b in boxes if int(b.cls) != 0]
            people = people_in_truck(boxes)
            vehicles = [{"type": detector.names[int(b.cls)], "confidence": round(float(b.conf), 2)} for b in found]
            plates = []
            for r in alpr.predict(image):
                if r.ocr:
                    text, ok = check(r.ocr.text)
                    conf = float(np.mean(r.ocr.confidence))
                    plates.append({"text": text, "review": not ok or conf < 0.8})
            scores = None
            if smoke is not None and found:
                box = max(found, key=lambda b: float(b.xywh[0][2] * b.xywh[0][3]))
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                px, py = int((x2 - x1) * 0.4), int((y2 - y1) * 0.25)
                p = smoke(image[max(0, y1 - py):y2 + py, max(0, x1 - px):x2 + px], verbose=False)[0].probs
                scores = {name: round(float(p.data[i]), 2) for i, name in smoke.names.items()}
    except ImportError as exc:
        raise HTTPException(503, f"Analysis libraries missing: {exc.name}") from exc
    return {"vehicles": vehicles, "plates": plates, "smoke": scores, "smoke_model": smoke is not None, "people": people}


@router.post("/api/v1/analyze/frame")
async def frame(request: Request):
    data = await request.body()
    if not data or len(data) > 5_000_000:
        raise HTTPException(413, "Frame must be between 1 byte and 5 MB")
    return await run_in_threadpool(analyse, data)
