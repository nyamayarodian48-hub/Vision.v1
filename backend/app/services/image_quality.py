"""Phone / non-dermoscopy quality flags. Screening aid only."""

from __future__ import annotations

from PIL import Image, ImageFilter, ImageStat


QUALITY_LABELS = {
    "too_dark": "Too dark — lighting is not usable for screening",
    "too_bright": "Too bright — the frame is washed out",
    "blurry": "Blurry — hold still or tap to focus",
    "tiny_lesion": "Lesion looks tiny in the frame — fill more of the photo",
    "odd_framing": "Framing does not look like a close lesion photo",
    "face_detected": "This looks like a face, not a close-up of one skin spot. Move the camera close so the spot fills the frame",
    "not_skin_closeup": "This does not look like the skin close-ups the model was trained on",
    "not_dermoscopy": "This does not look like a close dermoscopic photo — do not treat a class name as the answer",
}


def assess_quality(image: Image.Image) -> dict:
    rgb = image.convert("RGB")
    orig_w, orig_h = rgb.size
    megapx = (orig_w * orig_h) / 1_000_000.0
    sample = rgb.copy()
    sample.thumbnail((256, 256))
    gray = sample.convert("L")
    stats = ImageStat.Stat(gray)
    mean = stats.mean[0] / 255.0
    extrema = gray.getextrema()
    spread = (extrema[1] - extrema[0]) / 255.0 if extrema else 0.0

    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_mean = ImageStat.Stat(edges).mean[0]
    blur_score = float(edge_mean)

    w, h = gray.size
    aspect = max(w, h) / max(min(w, h), 1)
    bbox = _contrast_bbox(gray)
    if bbox:
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        frac = (bw * bh) / max(w * h, 1)
    else:
        frac = 1.0

    flags: list[str] = []
    if mean < 0.16:
        flags.append("too_dark")
    if mean > 0.92:
        flags.append("too_bright")
    if blur_score < 5.5:
        flags.append("blurry")
    if frac < 0.08 and spread > 0.12:
        flags.append("tiny_lesion")
    if aspect > 2.4:
        flags.append("odd_framing")

    domain_hits = 0
    if frac < 0.28:
        domain_hits += 1
    if megapx >= 1.5:
        domain_hits += 1
    if blur_score > 16 and frac < 0.45:
        domain_hits += 1

    return {
        "flags": flags,
        "ok": len(flags) == 0,
        "mean_luminance": round(mean, 4),
        "blur_score": round(blur_score, 3),
        "lesion_frac": round(frac, 4),
        "aspect": round(aspect, 3),
        "megapx": round(megapx, 3),
        "domain_hits": domain_hits,
        "messages": [QUALITY_LABELS[f] for f in flags],
    }


def _contrast_bbox(gray: Image.Image) -> tuple[int, int, int, int] | None:
    med = ImageStat.Stat(gray).median[0]
    mask = gray.point(lambda p: 255 if abs(p - med) > 28 else 0)
    return mask.getbbox()
