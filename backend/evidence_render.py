"""Deterministic synthetic visible & radiometric-preview PNG generator (clearly labelled SIMULATED)."""

from __future__ import annotations

from io import BytesIO
from typing import Tuple

from PIL import Image, ImageDraw

from backend.contracts import RiskAssessment


def _temp_color(temp_c: float | None, ambient_c: float) -> Tuple[int, int, int]:
    if temp_c is None:
        return (120, 128, 138)
    d = temp_c - ambient_c
    if d >= 70:
        return (168, 32, 32)  # muted crimson
    if d >= 42:
        return (217, 107, 16)  # saffron/amber hot
    if d <= 8:
        return (43, 98, 158)  # noticeably cold blue
    return (35, 118, 72)  # normal muted green


def render_visible_evidence(assessment: RiskAssessment) -> bytes:
    img = Image.new("RGB", (640, 280), (240, 243, 247))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 640, 34], fill=(11, 44, 102))
    draw.text((14, 10), f"VISIBLE EVIDENCE (SIMULATED) | {assessment.pass_id} | {assessment.plate_display}", fill=(255, 255, 255))
    draw.rectangle([0, 226, 640, 280], fill=(78, 86, 98))

    # Vehicle silhouette
    if assessment.vehicle_class == "bus":
        draw.rectangle([90, 96, 520, 212], fill=(228, 233, 240), outline=(11, 44, 102), width=3)
        for wx in range(118, 490, 62):
            draw.rectangle([wx, 114, wx + 46, 152], fill=(184, 203, 224), outline=(11, 44, 102))
    else:
        draw.rectangle([80, 102, 390, 206], fill=(216, 224, 232), outline=(11, 44, 102), width=3)
        draw.rectangle([398, 116, 520, 208], fill=(242, 244, 247), outline=(11, 44, 102), width=3)
        draw.rectangle([454, 128, 512, 162], fill=(180, 200, 224), outline=(11, 44, 102))

    # Engine box overlay
    if assessment.engine_rating.engine_position == "rear":
        ebox = (96, 164, 164, 206)
    else:
        ebox = (420, 164, 510, 206)
    draw.rectangle(ebox, outline=(230, 110, 0), width=3)
    draw.text((ebox[0] + 4, ebox[1] + 12), "ENG ROI", fill=(11, 44, 102))

    # Wheels
    n_axles = max(2, len({w.axle_index for w in assessment.wheel_rating.wheels}) or 2)
    xs = [145 + int(i * (300 / max(1, n_axles - 1))) for i in range(n_axles)]
    for x in xs:
        draw.ellipse([x - 24, 194, x + 24, 242], fill=(34, 40, 49), outline=(255, 255, 255), width=2)
        draw.ellipse([x - 9, 209, x + 9, 227], fill=(168, 176, 186))

    draw.text((16, 246), f"Site: {assessment.site_id} ({assessment.site_type}) | Speed: {assessment.speed_kmh:.0f} km/h | Ambient: {assessment.ambient_temp_c:.1f} C", fill=(255, 255, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_thermal_evidence(assessment: RiskAssessment) -> bytes:
    img = Image.new("RGB", (640, 280), (30, 38, 52))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 640, 34], fill=(11, 44, 102))
    draw.text((14, 10), f"RADIOMETRIC PREVIEW (SIMULATED FLOAT32 C) | {assessment.pass_id}", fill=(255, 255, 255))

    if assessment.engine_rating.status == "sensor_fault":
        draw.rectangle([40, 64, 600, 232], fill=(60, 46, 46), outline=(180, 72, 72), width=2)
        draw.text((195, 136), "THERMAL CAMERA OFFLINE — NO DATA", fill=(255, 220, 220))
    else:
        # Engine zone swatch
        ec = (120, 128, 138) if assessment.engine_rating.status == "not_visible" else _temp_color(assessment.engine_rating.measured_temp_c, assessment.ambient_temp_c)
        ebox = (70, 82, 220, 168) if assessment.engine_rating.engine_position == "rear" else (420, 82, 570, 168)
        draw.rectangle(ebox, fill=ec, outline=(255, 255, 255), width=2)
        elbl = "NOT VISIBLE" if assessment.engine_rating.status == "not_visible" else f"{assessment.engine_rating.measured_temp_c:.1f} C"
        draw.text((ebox[0] + 18, ebox[1] + 24), f"ENGINE ({assessment.engine_rating.engine_position})", fill=(255, 255, 255))
        draw.text((ebox[0] + 18, ebox[1] + 46), elbl, fill=(255, 255, 255))

        # Per-wheel swatches (L row top, R row bottom)
        axles = sorted({w.axle_index for w in assessment.wheel_rating.wheels}) or [1, 2]
        for idx, ax in enumerate(axles):
            x = 120 + idx * min(120, int(360 / max(1, len(axles))))
            for side, y in (("L", 190), ("R", 228)):
                match = next((w for w in assessment.wheel_rating.wheels if w.axle_index == ax and w.side == side), None)
                t = match.brake_temp_c if match else None
                col = _temp_color(t, assessment.ambient_temp_c)
                draw.rectangle([x, y, x + 94, y + 30], fill=col, outline=(255, 255, 255), width=1)
                txt = f"A{ax}-{side}: {t:.0f}C" if t is not None else f"A{ax}-{side}: N/V"
                draw.text((x + 8, y + 9), txt, fill=(255, 255, 255))

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
