"""Extract Fitzpatrick I–II images from Africa EHR shards and train a small CNN.

Writes:
  backend/data/cnn_ii/{dx}/*.jpg
  backend/data/vision_cnn.onnx
  backend/data/vision_cnn_meta.json
"""

from __future__ import annotations

import json
import random
import sys
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DATASET_ID = "electricsheepafrica/Africa-skin-cancer-images-EHR"
CLASSES = ["nv", "mel", "bkl", "bcc", "akiec", "vasc", "df"]
CLASS_TO_IDX = {name: i for i, name in enumerate(CLASSES)}
II_MARKERS = ("i–ii", "i-ii")
IMAGE_DIR = ROOT / "data" / "cnn_ii"
ONNX_PATH = ROOT / "data" / "vision_cnn.onnx"
META_PATH = ROOT / "data" / "vision_cnn_meta.json"


def _is_type_ii(value: str) -> bool:
    t = (value or "").lower().replace("–", "-")
    return "i-ii" in t or "i–ii" in (value or "").lower()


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


def extract_images() -> int:
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download
    from PIL import Image

    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for name in CLASSES:
        (IMAGE_DIR / name).mkdir(exist_ok=True)
    existing = sum(1 for p in IMAGE_DIR.rglob("*.jpg"))
    if existing >= 8000:
        print(f"Using {existing} cached JPEGs in {IMAGE_DIR}")
        return existing

    saved = existing
    for shard in range(6):
        filename = f"data/train-{shard:05d}-of-00006.parquet"
        print(f"Downloading {filename}…")
        path = hf_hub_download(repo_id=DATASET_ID, filename=filename, repo_type="dataset")
        pf = pq.ParquetFile(path)
        names = set(pf.schema_arrow.names)
        cols = [c for c in ("image", "dx", "diagnosis", "phototype_bucket", "skin_tone", "image_id") if c in names]
        print(f"  columns={cols}")
        for batch in pf.iter_batches(columns=cols, batch_size=48):
            rows = batch.to_pylist()
            for row in rows:
                tone = str(row.get("phototype_bucket") or row.get("skin_tone") or "")
                if not _is_type_ii(tone):
                    continue
                dx = str(row.get("dx") or row.get("diagnosis") or "").lower()
                if dx not in CLASS_TO_IDX:
                    continue
                img_id = str(row.get("image_id") or saved)
                dest = IMAGE_DIR / dx / f"{img_id}.jpg"
                if dest.exists():
                    continue
                raw = _image_bytes(row.get("image"))
                if not raw:
                    continue
                try:
                    im = Image.open(BytesIO(raw)).convert("RGB")
                except Exception:
                    continue
                im.thumbnail((256, 256))
                im.save(dest, format="JPEG", quality=85)
                saved += 1
        print(f"  saved so far {saved}")
    print(f"Extracted {saved} Fitzpatrick I–II JPEGs")
    return saved


def lesion_id_map() -> dict[str, str]:
    """image_id -> lesion_id from tabular parquet when available."""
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


def train(epochs_head: int = 3, epochs_ft: int = 4, batch_size: int = 16, patience: int = 2) -> None:
    import ssl
    import certifi
    import torch
    from torch import nn
    from torch.utils.data import DataLoader, WeightedRandomSampler
    from torchvision import datasets, models, transforms

    ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=certifi.where())

    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    print("device", device)

    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(224, scale=(0.7, 1.0)),
            transforms.RandomHorizontalFlip(),
            transforms.RandomRotation(20),
            transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15),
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
    full = datasets.ImageFolder(str(IMAGE_DIR), transform=train_tf)
    folder_to_dx = full.classes
    samples: list[tuple[str, int]] = []
    for path, folder_idx in full.samples:
        dx = folder_to_dx[folder_idx]
        samples.append((path, CLASS_TO_IDX[dx]))

    lids = lesion_id_map()
    groups: dict[str, list[int]] = {}
    for i, (path, y) in enumerate(samples):
        stem = Path(path).stem
        key = lids.get(stem, stem)
        groups.setdefault(key, []).append(i)

    rng = random.Random(42)
    by_class_groups: dict[int, list[str]] = {i: [] for i in range(len(CLASSES))}
    for key, idxs in groups.items():
        labels = [samples[i][1] for i in idxs]
        maj = max(set(labels), key=labels.count)
        by_class_groups[maj].append(key)

    train_idx: list[int] = []
    val_idx: list[int] = []
    for y, keys in by_class_groups.items():
        rng.shuffle(keys)
        n_val = max(1, int(0.15 * len(keys))) if keys else 0
        for key in keys[:n_val]:
            val_idx.extend(groups[key])
        for key in keys[n_val:]:
            train_idx.extend(groups[key])
    print(
        f"split lesions={len(groups)} train_images={len(train_idx)} val_images={len(val_idx)} "
        f"lesion_ids_mapped={len(lids)}"
    )

    class Subset:
        def __init__(self, items, indices, transform):
            self.items = items
            self.indices = indices
            self.transform = transform

        def __len__(self):
            return len(self.indices)

        def __getitem__(self, i):
            from PIL import Image

            path, y = self.items[self.indices[i]]
            im = Image.open(path).convert("RGB")
            return self.transform(im), y

    train_ds = Subset(samples, train_idx, train_tf)
    val_ds = Subset(samples, val_idx, val_tf)
    counts = [0] * len(CLASSES)
    for i in train_idx:
        counts[samples[i][1]] += 1
    weights = [1.0 / max(counts[samples[i][1]], 1) for i in train_idx]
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
        ys: list[int] = []
        preds: list[int] = []
        probs: list[list[float]] = []
        loss_fn = nn.CrossEntropyLoss()
        total = 0.0
        n = 0
        with torch.no_grad():
            for x, y in val_loader:
                x, y = x.to(device), y.to(device)
                logits = model(x)
                total += float(loss_fn(logits, y).item()) * y.size(0)
                n += y.size(0)
                p = torch.softmax(logits, dim=1)
                preds.extend(p.argmax(1).tolist())
                ys.extend(y.tolist())
                probs.extend(p.cpu().tolist())
        rec: dict[str, float] = {}
        for name, idx in CLASS_TO_IDX.items():
            mask = [i for i, t in enumerate(ys) if t == idx]
            if not mask:
                rec[name] = float("nan")
            else:
                rec[name] = sum(1 for i in mask if preds[i] == idx) / len(mask)
        acc = sum(int(a == b) for a, b in zip(ys, preds)) / max(len(ys), 1)
        mel_scores = [row[mel_idx] for row in probs]
        mel_true = [1 if t == mel_idx else 0 for t in ys]
        cancer_scores = [sum(row[i] for i in cancer_idx) for row in probs]
        cancer_true = [1 if t in cancer_idx else 0 for t in ys]
        metrics = {
            "loss": total / max(n, 1),
            "acc": acc,
            "recall": rec,
            "mel_recall": rec.get("mel", float("nan")),
            "mel_auroc": _binary_auroc(mel_true, mel_scores),
            "cancer_auroc": _binary_auroc(cancer_true, cancer_scores),
        }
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
        rec = " ".join(f"{k}={v:.2f}" if v == v else f"{k}=na" for k, v in metrics["recall"].items())
        print(
            f"{tag} train_acc={tr_acc:.3f} val_acc={metrics['acc']:.3f} "
            f"mel_recall={metrics['mel_recall']:.3f} mel_auroc={metrics['mel_auroc']:.3f} "
            f"cancer_auroc={metrics['cancer_auroc']:.3f} val_loss={metrics['loss']:.3f} | {rec}"
        )

    best_mel = -1.0
    best_state = None
    stale = 0

    for p in model.features.parameters():
        p.requires_grad = False
    opt = torch.optim.Adam(model.classifier.parameters(), lr=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(epochs_head * len(train_loader), 1))
    for epoch in range(epochs_head):
        tr_loss, tr_acc = run_train_epoch(train_loader, opt, sched)
        metrics = evaluate()
        log_metrics(f"head {epoch+1}/{epochs_head}", tr_acc, metrics)
        score = metrics["mel_recall"] if metrics["mel_recall"] == metrics["mel_recall"] else metrics["acc"]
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
        tr_loss, tr_acc = run_train_epoch(train_loader, opt, sched)
        metrics = evaluate()
        log_metrics(f"ft {epoch+1}/{epochs_ft}", tr_acc, metrics)
        score = metrics["mel_recall"] if metrics["mel_recall"] == metrics["mel_recall"] else metrics["acc"]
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

    model.eval()
    dummy = torch.randn(1, 3, 224, 224, device="cpu")
    model.cpu()
    ONNX_PATH.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), ROOT / "data" / "vision_cnn.pt")
    torch.onnx.export(
        model,
        dummy,
        str(ONNX_PATH),
        input_names=["input"],
        output_names=["logits"],
        opset_version=17,
        dynamo=False,
    )
    META_PATH.write_text(
        json.dumps(
            {
                "classes": CLASSES,
                "dataset": DATASET_ID,
                "split": "lesion_id",
                "input": [1, 3, 224, 224],
                "mean": [0.485, 0.456, 0.406],
                "std": [0.229, 0.224, 0.225],
                "train_images": len(train_idx),
                "val_images": len(val_idx),
                "val_acc": round(final["acc"], 4),
                "mel_recall": None if final["mel_recall"] != final["mel_recall"] else round(final["mel_recall"], 4),
                "mel_auroc": None if final["mel_auroc"] != final["mel_auroc"] else round(final["mel_auroc"], 4),
                "cancer_auroc": None if final["cancer_auroc"] != final["cancer_auroc"] else round(final["cancer_auroc"], 4),
                "recall": {
                    k: (None if v != v else round(v, 4)) for k, v in final["recall"].items()
                },
            },
            indent=2,
        )
    )
    print("wrote", ONNX_PATH, META_PATH)


if __name__ == "__main__":
    n = extract_images()
    if n < 100:
        raise SystemExit(f"Not enough I–II images ({n})")
    train()
