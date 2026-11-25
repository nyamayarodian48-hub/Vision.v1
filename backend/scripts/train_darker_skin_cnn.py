"""Train EfficientNet-B0 on Africa EHR plus darker-skin Fitzpatrick17k lesions.

Writes:
  backend/data/cnn_all/          extra Africa EHR JPEGs (III–VI, and any missing I–II)
  backend/data/vision_cnn.onnx
  backend/data/vision_cnn_meta.json

Fitzpatrick17k photos stay under backend/data/fitzpatrick17k/ and are not committed.
The previous I–II weights are copied to vision_cnn_ii.onnx.bak before overwrite.
"""

from __future__ import annotations

import csv
import json
import random
import shutil
import sys
from collections import Counter
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATASET_ID = "electricsheepafrica/Africa-skin-cancer-images-EHR"
FITZ_RECORD = "10.5281/zenodo.11101338"
CLASSES = ["nv", "mel", "bkl", "bcc", "akiec", "vasc", "df"]
CLASS_TO_IDX = {name: i for i, name in enumerate(CLASSES)}
DARK_GROUPS = {"iii_iv", "v_vi", "fitz46"}
GROUP_BOOST = {"ii": 1.0, "iii_iv": 4.0, "v_vi": 8.0, "fitz46": 8.0}

II_DIR = ROOT / "data" / "cnn_ii"
ALL_DIR = ROOT / "data" / "cnn_all"
FITZ_DIR = ROOT / "data" / "fitzpatrick17k"
FITZ_CSV = FITZ_DIR / "Fitzpatrick17k-C.csv"
FITZ_IMAGES = FITZ_DIR / "images"
ONNX_PATH = ROOT / "data" / "vision_cnn.onnx"
META_PATH = ROOT / "data" / "vision_cnn_meta.json"
ONNX_BAK = ROOT / "data" / "vision_cnn_ii.onnx.bak"
META_BAK = ROOT / "data" / "vision_cnn_ii_meta.json.bak"
MANIFEST = ALL_DIR / "manifest.jsonl"

FITZ_ALLOW = {
    "melanoma": "mel",
    "malignant melanoma": "mel",
    "superficial spreading melanoma ssm": "mel",
    "basal cell carcinoma": "bcc",
    "basal cell carcinoma morpheiform": "bcc",
    "solid cystic basal cell carcinoma": "bcc",
    "actinic keratosis": "akiec",
    "seborrheic keratosis": "bkl",
    "dermatofibroma": "df",
    "nevocytic nevus": "nv",
}


def _tone_group(value: str) -> str | None:
    text = (value or "").lower().replace("–", "-").replace("—", "-")
    if "v-vi" in text or "v–vi" in (value or "").lower():
        return "v_vi"
    if "iii-iv" in text or "iii–iv" in (value or "").lower():
        return "iii_iv"
    if "i-ii" in text or "i–ii" in (value or "").lower():
        return "ii"
    return None


def _image_bytes(cell) -> bytes | None:
    if cell is None:
        return None
    if isinstance(cell, dict):
        raw = cell.get("bytes") or cell.get("path")
        if isinstance(raw, (bytes, bytearray)):
            return bytes(raw)
        return None
    if isinstance(cell, (bytes, bytearray)):
        return bytes(cell)
    return None


def _save_jpeg(raw: bytes, dest: Path) -> bool:
    from PIL import Image

    try:
        im = Image.open(BytesIO(raw)).convert("RGB")
    except Exception:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.thumbnail((256, 256))
    im.save(dest, format="JPEG", quality=85)
    return True


def extract_ehr() -> list[dict]:
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download

    samples: list[dict] = []
    seen: set[str] = set()
    for shard in range(6):
        filename = f"data/train-{shard:05d}-of-00006.parquet"
        print(f"Reading {filename}…")
        path = hf_hub_download(repo_id=DATASET_ID, filename=filename, repo_type="dataset")
        pf = pq.ParquetFile(path)
        names = set(pf.schema_arrow.names)
        cols = [
            c
            for c in ("image", "dx", "diagnosis", "phototype_bucket", "skin_tone", "image_id", "lesion_id")
            if c in names
        ]
        for batch in pf.iter_batches(columns=cols, batch_size=32):
            for row in batch.to_pylist():
                group = _tone_group(str(row.get("phototype_bucket") or row.get("skin_tone") or ""))
                dx = str(row.get("dx") or row.get("diagnosis") or "").lower()
                if group is None or dx not in CLASS_TO_IDX:
                    continue
                image_id = str(row.get("image_id") or "")
                if not image_id or image_id in seen:
                    continue
                cached = II_DIR / dx / f"{image_id}.jpg"
                dest = cached if group == "ii" and cached.exists() else ALL_DIR / "ehr" / dx / f"{image_id}.jpg"
                if not dest.exists():
                    raw = _image_bytes(row.get("image"))
                    if not raw or not _save_jpeg(raw, dest):
                        continue
                seen.add(image_id)
                lesion = str(row.get("lesion_id") or image_id)
                samples.append(
                    {
                        "path": str(dest),
                        "dx": dx,
                        "group": group,
                        "key": f"ehr:{lesion}",
                        "source": "africa_ehr",
                    }
                )
        print(f"  africa rows kept {len(samples)}")
    return samples


def extract_fitz() -> list[dict]:
    if not FITZ_CSV.exists():
        raise SystemExit(f"Missing {FITZ_CSV}")
    if not FITZ_IMAGES.exists():
        raise SystemExit(f"Missing unpacked images in {FITZ_IMAGES}")
    samples: list[dict] = []
    with FITZ_CSV.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                fst = int(row.get("fitzpatrick") or -1)
            except ValueError:
                continue
            if fst < 4:
                continue
            dx = FITZ_ALLOW.get((row.get("label") or "").strip().lower())
            if dx is None:
                continue
            rel = (row.get("filepath") or "").strip()
            path = FITZ_IMAGES / rel
            if not path.exists():
                path = FITZ_IMAGES / "Categorized_AbbrvName" / rel
            if not path.exists():
                continue
            image_id = Path(rel).stem or path.stem
            samples.append(
                {
                    "path": str(path),
                    "dx": dx,
                    "group": "fitz46",
                    "key": f"fitz:{image_id}",
                    "source": "fitzpatrick17k",
                }
            )
    print(f"Fitzpatrick 4–6 lesion photos kept {len(samples)}")
    return samples


def lesion_id_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    try:
        import pyarrow.parquet as pq
        from huggingface_hub import hf_hub_download

        path = hf_hub_download(
            repo_id=DATASET_ID,
            filename="data/africanized_skin_cancer_unified.parquet",
            repo_type="dataset",
        )
        names = set(pq.ParquetFile(path).schema_arrow.names)
        cols = [c for c in ("image_id", "lesion_id") if c in names]
        if len(cols) < 2:
            return mapping
        table = pq.read_table(path, columns=cols)
        for row in table.to_pylist():
            iid = str(row.get("image_id") or "")
            lid = str(row.get("lesion_id") or "")
            if iid and lid:
                mapping[iid] = lid
    except Exception as exc:
        print("lesion_id map skipped:", exc)
    return mapping


def _binary_auroc(y_true: list[int], scores: list[float]) -> float:
    pos = [s for s, y in zip(scores, y_true) if y == 1]
    neg = [s for s, y in zip(scores, y_true) if y == 0]
    if not pos or not neg:
        return float("nan")
    gt = 0.0
    for p in pos:
        gt += sum(1 for n in neg if n < p) + 0.5 * sum(1 for n in neg if n == p)
    return gt / (len(pos) * len(neg))


def _split(samples: list[dict]) -> tuple[list[int], list[int]]:
    groups: dict[str, list[int]] = {}
    for i, sample in enumerate(samples):
        groups.setdefault(sample["key"], []).append(i)
    rng = random.Random(42)
    by_class: dict[int, list[str]] = {i: [] for i in range(len(CLASSES))}
    for key, idxs in groups.items():
        labels = [CLASS_TO_IDX[samples[i]["dx"]] for i in idxs]
        maj = max(set(labels), key=labels.count)
        by_class[maj].append(key)
    train_idx: list[int] = []
    val_idx: list[int] = []
    for keys in by_class.values():
        rng.shuffle(keys)
        n_val = max(1, int(0.15 * len(keys))) if len(keys) > 1 else 0
        for key in keys[:n_val]:
            val_idx.extend(groups[key])
        for key in keys[n_val:]:
            train_idx.extend(groups[key])
    return train_idx, val_idx


def train(samples: list[dict], epochs_head: int = 3, epochs_ft: int = 4, batch_size: int = 16, patience: int = 2) -> None:
    import ssl
    import certifi
    import torch
    from torch import nn
    from torch.utils.data import DataLoader, WeightedRandomSampler
    from torchvision import models, transforms

    ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=certifi.where())
    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    print("device", device)

    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(224, scale=(0.7, 1.0)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomRotation(20),
            transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )
    val_tf = transforms.Compose(
        [
            transforms.Resize(224),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )
    train_idx, val_idx = _split(samples)
    print(f"split train_images={len(train_idx)} val_images={len(val_idx)}")

    class Subset:
        def __init__(self, items, indices, transform):
            self.items = items
            self.indices = indices
            self.transform = transform

        def __len__(self):
            return len(self.indices)

        def __getitem__(self, i):
            from PIL import Image

            sample = self.items[self.indices[i]]
            im = Image.open(sample["path"]).convert("RGB")
            return self.transform(im), CLASS_TO_IDX[sample["dx"]]

    train_ds = Subset(samples, train_idx, train_tf)
    val_ds = Subset(samples, val_idx, val_tf)
    counts = [0] * len(CLASSES)
    for i in train_idx:
        counts[CLASS_TO_IDX[samples[i]["dx"]]] += 1
    weights = []
    for i in train_idx:
        sample = samples[i]
        base = 1.0 / max(counts[CLASS_TO_IDX[sample["dx"]]], 1)
        weights.append(base * GROUP_BOOST[sample["group"]])
    sampler = WeightedRandomSampler(weights, num_samples=len(train_idx), replacement=True)
    train_loader = DataLoader(train_ds, batch_size=batch_size, sampler=sampler, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
    in_f = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_f, len(CLASSES))
    model.to(device)
    mel_idx = CLASS_TO_IDX["mel"]
    cancer_idx = [CLASS_TO_IDX[c] for c in ("mel", "bcc", "akiec")]

    def evaluate():
        model.eval()
        rows: list[tuple[int, int, list[float], str]] = []
        loss_fn = nn.CrossEntropyLoss()
        total = 0.0
        n = 0
        with torch.no_grad():
            for batch_i, (x, y) in enumerate(val_loader):
                x, y = x.to(device), y.to(device)
                logits = model(x)
                total += float(loss_fn(logits, y).item()) * y.size(0)
                n += y.size(0)
                p = torch.softmax(logits, dim=1)
                start = batch_i * batch_size
                for j in range(y.size(0)):
                    sample = samples[val_idx[start + j]]
                    rows.append((int(y[j]), int(p[j].argmax()), p[j].cpu().tolist(), sample["group"]))

        def pack(selected: list[tuple[int, int, list[float], str]]) -> dict:
            ys = [r[0] for r in selected]
            preds = [r[1] for r in selected]
            probs = [r[2] for r in selected]
            rec: dict[str, float] = {}
            for name, idx in CLASS_TO_IDX.items():
                mask = [i for i, t in enumerate(ys) if t == idx]
                rec[name] = float("nan") if not mask else sum(1 for i in mask if preds[i] == idx) / len(mask)
            acc = sum(int(a == b) for a, b in zip(ys, preds)) / max(len(ys), 1)
            mel_scores = [row[mel_idx] for row in probs]
            mel_true = [1 if t == mel_idx else 0 for t in ys]
            cancer_scores = [sum(row[i] for i in cancer_idx) for row in probs]
            cancer_true = [1 if t in cancer_idx else 0 for t in ys]
            return {
                "acc": acc,
                "recall": rec,
                "mel_recall": rec.get("mel", float("nan")),
                "mel_auroc": _binary_auroc(mel_true, mel_scores),
                "cancer_auroc": _binary_auroc(cancer_true, cancer_scores),
                "n": len(ys),
            }

        metrics = pack(rows)
        metrics["loss"] = total / max(n, 1)
        metrics["dark"] = pack([row for row in rows if row[3] in DARK_GROUPS])
        return metrics

    def run_train_epoch(loader, optimizer, scheduler=None):
        model.train()
        loss_fn = nn.CrossEntropyLoss()
        total = 0.0
        correct = 0
        n = 0
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            logits = model(x)
            loss = loss_fn(logits, y)
            loss.backward()
            optimizer.step()
            if scheduler is not None:
                scheduler.step()
            total += float(loss.item()) * y.size(0)
            correct += int((logits.argmax(1) == y).sum().item())
            n += y.size(0)
        return total / max(n, 1), correct / max(n, 1)

    def log_metrics(tag: str, tr_acc: float, metrics: dict) -> None:
        dark = metrics["dark"]
        print(
            f"{tag} train_acc={tr_acc:.3f} val_acc={metrics['acc']:.3f} "
            f"mel_recall={metrics['mel_recall']:.3f} mel_auroc={metrics['mel_auroc']:.3f} "
            f"dark_n={dark['n']} dark_mel_recall={dark['mel_recall']:.3f} "
            f"dark_mel_auroc={dark['mel_auroc']:.3f} val_loss={metrics['loss']:.3f}"
        )

    best_mel = -1.0
    best_state = None
    stale = 0

    for p in model.features.parameters():
        p.requires_grad = False
    opt = torch.optim.Adam(model.classifier.parameters(), lr=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(epochs_head * len(train_loader), 1))
    for epoch in range(epochs_head):
        _, tr_acc = run_train_epoch(train_loader, opt, sched)
        metrics = evaluate()
        log_metrics(f"head {epoch+1}/{epochs_head}", tr_acc, metrics)
        score = metrics["dark"]["mel_recall"]
        score = metrics["acc"] if score != score else score
        if score >= best_mel:
            best_mel = score
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= patience:
                print("early stop (head)")
                break

    if best_state:
        model.load_state_dict(best_state)
        model.to(device)

    for p in model.features.parameters():
        p.requires_grad = False
    for p in model.features[-2:].parameters():
        p.requires_grad = True
    opt = torch.optim.Adam(filter(lambda p: p.requires_grad, model.parameters()), lr=3e-5)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(epochs_ft * len(train_loader), 1))
    stale = 0
    for epoch in range(epochs_ft):
        _, tr_acc = run_train_epoch(train_loader, opt, sched)
        metrics = evaluate()
        log_metrics(f"ft {epoch+1}/{epochs_ft}", tr_acc, metrics)
        score = metrics["dark"]["mel_recall"]
        score = metrics["acc"] if score != score else score
        if score >= best_mel:
            best_mel = score
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= patience:
                print("early stop (ft)")
                break

    if best_state:
        model.load_state_dict(best_state)
    final = evaluate()
    log_metrics("best", 0.0, final)

    if ONNX_PATH.exists() and not ONNX_BAK.exists():
        shutil.copy2(ONNX_PATH, ONNX_BAK)
    if META_PATH.exists() and not META_BAK.exists():
        shutil.copy2(META_PATH, META_BAK)

    model.eval()
    dummy = torch.randn(1, 3, 224, 224, device="cpu")
    model.cpu()
    ONNX_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        model,
        dummy,
        str(ONNX_PATH),
        input_names=["input"],
        output_names=["logits"],
        opset_version=17,
        dynamo=False,
    )
    source_counts = Counter(sample["source"] for sample in samples)
    group_counts = Counter(sample["group"] for sample in samples)
    dark = final["dark"]

    def _round(value: float):
        return None if value != value else round(value, 4)

    META_PATH.write_text(
        json.dumps(
            {
                "classes": CLASSES,
                "dataset": DATASET_ID,
                "sources": [
                    DATASET_ID,
                    "Fitzpatrick17k-C (CC BY-NC 4.0)",
                ],
                "licenses": [
                    "Africa EHR images are HAM10000 dermoscopy with provisional phototype tags",
                    "Fitzpatrick17k-C: CC BY-NC 4.0, " + FITZ_RECORD,
                ],
                "phototype": "africa_all_oversample_iii_vi_plus_fitzpatrick_4_6_lesions",
                "split": "lesion_id_and_image_id",
                "input": [1, 3, 224, 224],
                "mean": [0.485, 0.456, 0.406],
                "std": [0.229, 0.224, 0.225],
                "train_images": len(train_idx),
                "val_images": len(val_idx),
                "source_counts": dict(source_counts),
                "group_counts": dict(group_counts),
                "val_acc": round(final["acc"], 4),
                "mel_recall": _round(final["mel_recall"]),
                "mel_auroc": _round(final["mel_auroc"]),
                "cancer_auroc": _round(final["cancer_auroc"]),
                "dark_val_images": dark["n"],
                "dark_mel_recall": _round(dark["mel_recall"]),
                "dark_mel_auroc": _round(dark["mel_auroc"]),
                "recall": {k: _round(v) for k, v in final["recall"].items()},
            },
            indent=2,
        )
    )
    print("wrote", ONNX_PATH, META_PATH)


def _write_manifest(samples: list[dict]) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(sample) for sample in samples]
    MANIFEST.write_text("\n".join(lines) + "\n")


def _read_manifest() -> list[dict]:
    if not MANIFEST.exists():
        return []
    rows = []
    for line in MANIFEST.read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def build_samples(reuse: bool) -> list[dict]:
    cached = _read_manifest() if reuse else []
    ehr = [row for row in cached if row["source"] == "africa_ehr"]
    fitz = [row for row in cached if row["source"] == "fitzpatrick17k"]
    if not ehr:
        ehr = extract_ehr()
        lids = lesion_id_map()
        for sample in ehr:
            image_id = Path(sample["path"]).stem
            if image_id in lids:
                sample["key"] = f"ehr:{lids[image_id]}"
        _write_manifest(ehr + fitz)
    if not fitz:
        fitz = extract_fitz()
    samples = ehr + fitz
    _write_manifest(samples)
    return samples


def main() -> None:
    reuse = "--fresh" not in sys.argv
    samples = build_samples(reuse)
    dark = sum(1 for sample in samples if sample["group"] in DARK_GROUPS)
    print(
        "pool",
        len(samples),
        "dark",
        dark,
        Counter(sample["group"] for sample in samples),
        Counter(sample["source"] for sample in samples),
    )
    if dark < 200:
        raise SystemExit(f"Darker-skin slice too small ({dark}); not swapping the model")
    train(samples)


if __name__ == "__main__":
    main()
