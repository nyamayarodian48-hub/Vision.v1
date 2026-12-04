"""Flags photos that are not skin close-ups (faces, rooms, objects) before a CNN guess is shown."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

DATA = Path(__file__).resolve().parents[2] / "data"
FACE_MODEL = DATA / "face_detection_yunet.onnx"
CHECK_ONNX = DATA / "photo_check.onnx"
CHECK_BANK = DATA / "photo_check_bank.npy"
CHECK_META = DATA / "photo_check_meta.json"
FACE_SCORE = 0.9
FACE_MIN_FRAC = 0.2
MEAN = np.array([0.485, 0.456, 0.406], np.float32).reshape(1, 1, 3)
STD = np.array([0.229, 0.224, 0.225], np.float32).reshape(1, 1, 3)

_face = None
_check = None


def _face_detector():
    global _face
    if _face is None:
        import cv2

        _face = cv2.FaceDetectorYN.create(str(FACE_MODEL), "", (320, 320), FACE_SCORE)
    return _face


def face_in_frame(image: Image.Image) -> bool:
    if not FACE_MODEL.exists():
        return False
    try:
        import cv2
    except ImportError:
        return False
    rgb = image.convert("RGB")
    rgb.thumbnail((640, 640))
    bgr = cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2BGR)
    h, w = bgr.shape[:2]
    det = _face_detector()
    det.setInputSize((w, h))
    _, faces = det.detect(bgr)
    if faces is None:
        return False
    return any(f[2] >= FACE_MIN_FRAC * min(w, h) for f in faces)


def _check_load():
    global _check
    if _check is None:
        import onnxruntime as ort

        meta = json.loads(CHECK_META.read_text())
        bank = np.load(CHECK_BANK).astype(np.float32)
        session = ort.InferenceSession(str(CHECK_ONNX), providers=["CPUExecutionProvider"])
        _check = (session, bank, int(meta["k"]), float(meta["threshold"]))
    return _check


def unlike_training(image: Image.Image) -> bool:
    if not (CHECK_ONNX.exists() and CHECK_BANK.exists() and CHECK_META.exists()):
        return False
    session, bank, k, threshold = _check_load()
    arr = np.asarray(image.convert("RGB").resize((224, 224)), np.float32) / 255.0
    arr = ((arr - MEAN) / STD).transpose(2, 0, 1)[None, ...]
    feat = session.run(None, {"input": arr})[0][0]
    feat = feat / np.linalg.norm(feat)
    sims = bank @ feat
    distance = 1.0 - float(np.sort(sims)[-k:].mean())
    return distance > threshold


def warmup() -> None:
    if FACE_MODEL.exists():
        try:
            _face_detector()
        except Exception:
            pass
    if CHECK_ONNX.exists():
        _check_load()
