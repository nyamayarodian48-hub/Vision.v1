from __future__ import annotations

from abc import ABC, abstractmethod
from io import BytesIO
from statistics import pstdev

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import settings
from app.schemas import (
    DISCLAIMER,
    TIER_LABELS,
    AnatomicalSite,
    AnalyzeResponse,
    RiskTier,
)

EDUCATION: dict[RiskTier, str] = {
    RiskTier.low: (
        "On melanated skin, concerning lesions often appear on palms, soles, nail beds, "
        "and mucosal surfaces—not only on sun-exposed areas. A lower demo tier does not "
        "mean the spot is harmless. Re-photograph monthly and compare size, border, and color."
    ),
    RiskTier.monitor: (
        "Pigmented lesions on darker skin can show subtle border and color change that is "
        "easy to miss. Photograph the same site over time. Melanin does not confer immunity "
        "to skin cancer; new or evolving spots deserve follow-up."
    ),
    RiskTier.clinical_evaluation: (
        "Similar photos in the reference set include cancer-tagged cases (melanoma, "
        "basal cell carcinoma, or actinic keratosis). That is not a diagnosis and cannot "
        "confirm cancer — it is a reason to see a clinician, especially for palms, soles, "
        "nails, mucosa, or any rapidly changing spot."
    ),
}

ACTIONS: dict[RiskTier, list[str]] = {
    RiskTier.low: [
        "Save this scan and recheck the same site in 30 days.",
        "Include hidden areas (palms, soles, nails, mouth) in self-exams.",
        "Use daily photo-protection; melanin is not complete UV protection.",
    ],
    RiskTier.monitor: [
        "Photograph this site again in 2–4 weeks under similar lighting.",
        "Note bleeding, pain, ulceration, or rapid growth—those warrant a visit now.",
        "Export a dermatology intake summary if you already have a clinician.",
    ],
    RiskTier.clinical_evaluation: [
        "Book an in-person dermatology or primary-care evaluation.",
        "Export the intake summary with site, date, and photos for the visit.",
        "Do not wait if the lesion is on a nail, palm, sole, or mucosa and is changing.",
    ],
}


class Analyzer(ABC):
    @abstractmethod
    def analyze(self, image_bytes: bytes, site: AnatomicalSite) -> AnalyzeResponse:
        raise NotImplementedError


def get_analyzer() -> Analyzer:
    if settings.africa_dataset_enabled:
        try:
            from app.services.cnn_analyzer import HamIiCnnAnalyzer, cnn_available

            if cnn_available():
                return HamIiCnnAnalyzer()  # type: ignore[return-value]
        except Exception:
            pass
        try:
            from app.services.africa_dataset import AfricaEhrKnnAnalyzer, INDEX_PATH, warmup_index

            if INDEX_PATH.exists():
                warmup_index()
                return AfricaEhrKnnAnalyzer()  # type: ignore[return-value]
        except Exception:
            pass
    return StubAnalyzer()


class StubAnalyzer(Analyzer):
    """Deterministic image-stat heuristic. Not a clinical model."""

    def analyze(self, image_bytes: bytes, site: AnatomicalSite) -> AnalyzeResponse:
        image = _open_rgb(image_bytes)
        stats = _image_stats(image)
        tier = _tier_from_stats(stats, site)
        return AnalyzeResponse(
            analysis_mode="stub",
            risk_tier=tier,
            label=TIER_LABELS[tier],
            rationale=(
                "Demo heuristic from luminance, contrast, and color variance. "
                "Same photo yields the same tier. Not a clinical assessment."
            ),
            educational_context=EDUCATION[tier],
            recommended_actions=ACTIONS[tier],
            disclaimer=DISCLAIMER,
            site=site,
            latency_ms=0,
            image_stats=stats,
        )


def _open_rgb(image_bytes: bytes) -> Image.Image:
    try:
        image = Image.open(BytesIO(image_bytes))
        image = ImageOps.exif_transpose(image)
        return image.convert("RGB")
    except UnidentifiedImageError as exc:
        raise ValueError("Unreadable image. Use JPEG, PNG, or WebP.") from exc


def _image_stats(image: Image.Image) -> dict[str, float]:
    sample = image.copy()
    sample.thumbnail((256, 256))
    pixels = list(sample.getdata())
    n = max(len(pixels), 1)
    luminances = [(0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0 for r, g, b in pixels]
    mean_luma = sum(luminances) / n
    contrast = pstdev(luminances) if n > 1 else 0.0
    chroma = [
        ((r / 255.0 - mean_luma) ** 2 + (g / 255.0 - mean_luma) ** 2 + (b / 255.0 - mean_luma) ** 2)
        ** 0.5
        for r, g, b in pixels
    ]
    chroma_var = pstdev(chroma) if n > 1 else 0.0
    return {
        "mean_luminance": round(mean_luma, 4),
        "contrast": round(contrast, 4),
        "chroma_variance": round(chroma_var, 4),
        "width": float(image.width),
        "height": float(image.height),
    }


def _tier_from_stats(stats: dict[str, float], site: AnatomicalSite) -> RiskTier:
    score = stats["contrast"] * 1.4 + stats["chroma_variance"] * 1.8
    if site in {AnatomicalSite.nail, AnatomicalSite.mucosa}:
        score += 0.04
    if stats["mean_luminance"] < 0.18:
        score += 0.03
    if score >= 0.22:
        return RiskTier.clinical_evaluation
    if score >= 0.12:
        return RiskTier.monitor
    return RiskTier.low
