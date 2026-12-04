"""Build the "is this a skin close-up?" check used before trusting a CNN guess.

Writes:
  backend/data/photo_check.onnx       ImageNet EfficientNet-B0 feature extractor
  backend/data/photo_check_bank.npy   normalized features of training photos
  backend/data/photo_check_meta.json  similarity threshold

A photo far from every training photo (a face, a room, an object) is flagged instead of guessed.
Needs the local training caches from train_darker_skin_cnn.py.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MANIFEST = ROOT / "data" / "cnn_all" / "manifest.jsonl"
ONNX_PATH = ROOT / "data" / "photo_check.onnx"
BANK_PATH = ROOT / "data" / "photo_check_bank.npy"
META_PATH = ROOT / "data" / "photo_check_meta.json"
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
K = 10


def main() -> None:
    import torch
    from PIL import Image
    from torchvision import models

    net = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT).eval()
    net.classifier = torch.nn.Identity()

    def feats(paths: list[str]) -> np.ndarray:
        out = []
        with torch.no_grad():
            for i in range(0, len(paths), 32):
                batch = []
                for p in paths[i : i + 32]:
                    im = Image.open(p).convert("RGB").resize((224, 224))
                    batch.append(((np.asarray(im, np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1))
                out.append(net(torch.from_numpy(np.stack(batch))).numpy())
        f = np.concatenate(out)
        return f / np.linalg.norm(f, axis=1, keepdims=True)

    rows = [json.loads(line) for line in MANIFEST.read_text().splitlines() if line.strip()]
    rng = random.Random(0)
    ehr = [r["path"] for r in rows if r["source"] == "africa_ehr"]
    fitz = [r["path"] for r in rows if r["source"] == "fitzpatrick17k"]
    rng.shuffle(ehr)
    rng.shuffle(fitz)
    bank_paths = ehr[:2500] + fitz[:150]
    held_ehr, held_fitz = ehr[2500:3500], fitz[150:]

    print(f"Embedding {len(bank_paths)} reference photos…")
    bank = feats(bank_paths)

    def distance(paths: list[str]) -> np.ndarray:
        sims = feats(paths) @ bank.T
        return 1 - np.sort(sims, axis=1)[:, -K:].mean(1)

    d_ehr, d_fitz = distance(held_ehr), distance(held_fitz)
    threshold = float(max(np.percentile(d_ehr, 99), np.percentile(d_fitz, 95)))
    print(f"threshold={threshold:.4f} held dermoscopy flagged={np.mean(d_ehr > threshold):.3f} "
          f"held darker-skin flagged={np.mean(d_fitz > threshold):.3f}")

    torch.onnx.export(
        net,
        torch.randn(1, 3, 224, 224),
        str(ONNX_PATH),
        input_names=["input"],
        output_names=["features"],
        opset_version=17,
        dynamo=False,
    )
    np.save(BANK_PATH, bank.astype(np.float16))
    META_PATH.write_text(
        json.dumps(
            {
                "backbone": "efficientnet_b0_imagenet",
                "k": K,
                "threshold": round(threshold, 4),
                "bank_size": len(bank_paths),
                "held_dermoscopy_flagged": round(float(np.mean(d_ehr > threshold)), 4),
                "held_darker_skin_flagged": round(float(np.mean(d_fitz > threshold)), 4),
            },
            indent=2,
        )
    )
    print("wrote", ONNX_PATH, BANK_PATH, META_PATH)


if __name__ == "__main__":
    main()
