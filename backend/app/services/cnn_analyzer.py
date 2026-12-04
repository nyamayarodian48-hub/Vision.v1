"""ONNX EfficientNet trained on HAM10000 dermoscopy plus darker-skin Fitzpatrick17k photos."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from app.schemas import (
    DISCLAIMER,
    TIER_LABELS,
    AnatomicalSite,
    AnalyzeResponse,
    RiskTier,
)
from app.services.africa_dataset import (
    CANCERISH,
    DATASET_ID,
    DIAGNOSIS_LABELS,
    DIAGNOSIS_TIER,
    SEEK_CARE,
    SITE_CONTEXT,
    build_detailed_report,
)
from app.services.analyzer import ACTIONS, EDUCATION, _image_stats, _open_rgb
from app.services.image_quality import QUALITY_LABELS, assess_quality
from app.services.photo_check import face_in_frame, unlike_training

OOD_HEADLINE = "Uncertain from this photo — get this checked"
OOD_VERDICT = (
    "Uncertain from this photo — get this checked. Phone snapshots are often unlike the "
    "dermoscopy images this model trained on. Names below are guesses, not a diagnosis."
)
WEAK_TOP = 0.45

CNN_DIR = Path(__file__).resolve().parents[2] / "data"
ONNX_PATH = CNN_DIR / "vision_cnn.onnx"
META_PATH = CNN_DIR / "vision_cnn_meta.json"
CNN_LIMITATIONS = (
    "This classifier was trained on HAM10000 dermoscopy (Africa EHR, all phototypes) plus "
    "Fitzpatrick17k clinical photos of darker skin (EfficientNet-B0). Africa EHR phototype "
    "tags are provisional. Fitzpatrick17k labels are atlas labels, not a new biopsy. Phone "
    "photos, blur, and odd framing are out of distribution. It is not a diagnosis and cannot "
    "confirm or rule out cancer."
)
CANCER_FLOOR = 0.12
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 1, 3)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 1, 3)

_session = None
_classes: list[str] = []


def cnn_available() -> bool:
    return ONNX_PATH.exists() and META_PATH.exists()


def _session_load():
    global _session, _classes
    if _session is not None:
        return _session, _classes
    import onnxruntime as ort

    meta = json.loads(META_PATH.read_text())
    _classes = list(meta["classes"])
    _session = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])
    return _session, _classes


def _preprocess(image: Image.Image) -> np.ndarray:
    im = image.convert("RGB").resize((224, 224))
    arr = np.asarray(im).astype(np.float32) / 255.0
    arr = (arr - MEAN) / STD
    arr = np.transpose(arr, (2, 0, 1))[None, ...]
    return arr


def _softmax(logits: np.ndarray) -> np.ndarray:
    z = logits - np.max(logits)
    e = np.exp(z)
    return e / np.sum(e)


def cnn_votes_to_tier(probs: dict[str, float]) -> RiskTier:
    top = max(probs, key=probs.get)
    cancer = sum(probs.get(code, 0.0) for code in CANCERISH)
    if top in CANCERISH or cancer >= 0.20:
        return RiskTier.clinical_evaluation
    return DIAGNOSIS_TIER.get(top, RiskTier.monitor)


class HamIiCnnAnalyzer:
    """EfficientNet-B0 ONNX on HAM10000 plus darker-skin Fitzpatrick17k. Screening only."""

    def analyze(self, image_bytes: bytes, site: AnatomicalSite) -> AnalyzeResponse:
        image = _open_rgb(image_bytes)
        stats = _image_stats(image)
        session, classes = _session_load()
        inp = _preprocess(image)
        logits = session.run(None, {"input": inp})[0][0]
        probs = _softmax(np.asarray(logits, dtype=np.float32))
        votes = {code: float(p) for code, p in zip(classes, probs)}
        top = max(votes, key=votes.get)
        tier = cnn_votes_to_tier(votes)
        report = build_detailed_report(
            votes,
            site,
            cancer_floor=CANCER_FLOOR,
            limitations=CNN_LIMITATIONS,
        )
        report.headline = (
            f"CNN screening impression: {DIAGNOSIS_LABELS.get(top, top).lower()} "
            f"({votes[top]:.0%}) — trained on HAM10000 dermoscopy plus Fitzpatrick17k photos of darker skin, not a diagnosis"
        )
        report.plain_verdict = report.plain_verdict.replace(
            "from color matching",
            "from this mixed dermoscopy and darker-skin clinical CNN",
        )
        vote_labels = {
            DIAGNOSIS_LABELS.get(code, code): round(p, 4)
            for code, p in sorted(votes.items(), key=lambda x: -x[1])
        }
        quality = assess_quality(image)
        if not quality["ok"]:
            tier = RiskTier.clinical_evaluation
            report.plain_verdict = (
                "This photo is not reliable for screening ("
                + "; ".join(quality["messages"])
                + "). Get it checked in person — do not trust a class name from a poor photo."
            )
            report.headline = "Unreliable photo — get this checked"
        else:
            domain_hits = int(quality.get("domain_hits") or 0)
            if votes[top] < WEAK_TOP:
                domain_hits += 1
            off_topic = "face_detected" if face_in_frame(image) else None
            if off_topic is None and unlike_training(image):
                off_topic = "not_skin_closeup"
            if off_topic:
                quality["flags"] = list(quality["flags"]) + [off_topic, "not_dermoscopy"]
                quality["messages"] = list(quality["messages"]) + [QUALITY_LABELS[off_topic]]
                report.plain_verdict = OOD_VERDICT
                report.headline = OOD_HEADLINE
                tier = RiskTier.monitor
            elif domain_hits >= 2:
                quality["flags"] = list(quality["flags"]) + ["not_dermoscopy"]
                quality["messages"] = list(quality["messages"]) + [QUALITY_LABELS["not_dermoscopy"]]
                report.plain_verdict = OOD_VERDICT
                report.headline = OOD_HEADLINE
                cancer = sum(votes.get(code, 0.0) for code in CANCERISH)
                if top in CANCERISH or cancer >= 0.20:
                    tier = RiskTier.clinical_evaluation
                else:
                    tier = RiskTier.monitor
        return AnalyzeResponse(
            analysis_mode="ham10000_cnn_mixed",
            risk_tier=tier,
            label=TIER_LABELS[tier],
            rationale=(
                "EfficientNet-B0 fine-tuned on HAM10000 dermoscopy plus Fitzpatrick17k "
                "clinical photos of darker skin. Africa EHR phototype tags are provisional. "
                "Fitzpatrick17k labels are atlas labels. This is not a diagnosis."
            ),
            educational_context=EDUCATION[tier],
            recommended_actions=ACTIONS[tier],
            disclaimer=DISCLAIMER,
            site=site,
            latency_ms=0,
            image_stats=stats,
            dataset=DATASET_ID,
            index_size=None,
            diagnosis_votes=vote_labels,
            nearest_matches=[],
            detailed_report=report,
            quality_ok=quality["ok"],
            quality_flags=quality["flags"],
            quality_messages=quality["messages"],
        )
