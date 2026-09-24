"""Reference index from electricsheepafrica/Africa-skin-cancer-images-EHR.

Full image shards are ~2.7GB. Analysis uses tabular LAB means + diagnosis labels
(HAM10000 dx codes with synthetic African EHR). Not a clinical model.
"""

from __future__ import annotations

import json
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image

from app.config import settings
from app.schemas import (
    AnatomicalSite,
    DetailedReport,
    DifferentialItem,
    NeighborMatch,
    RiskTier,
)
from app.services.analyzer import EDUCATION, ACTIONS, _image_stats, _open_rgb

DATASET_ID = "electricsheepafrica/Africa-skin-cancer-images-EHR"
KEEP = (
    "image_id",
    "diagnosis",
    "dx",
    "localization",
    "skin_tone",
    "phototype_bucket",
    "L_mean",
    "A_mean",
    "B_mean",
    "country",
)
DIAGNOSIS_LABELS = {
    "nv": "Melanocytic nevus",
    "mel": "Melanoma",
    "bkl": "Benign keratosis",
    "bcc": "Basal cell carcinoma",
    "akiec": "Actinic keratosis / intraepithelial carcinoma",
    "vasc": "Vascular lesion",
    "df": "Dermatofibroma",
}
# Everyday names for the results hero. Still a color-neighbor guess.
PLAIN_PRIMARY = {
    "nv": "a common mole",
    "mel": "melanoma",
    "bkl": "a seborrheic keratosis (benign growth)",
    "bcc": "basal cell carcinoma",
    "akiec": "actinic keratosis (a precancerous sun-damage spot)",
    "vasc": "a vascular lesion (like an angioma)",
    "df": "a dermatofibroma (a firm benign bump)",
}
CANCERISH = {"mel", "bcc", "akiec"}
DIAGNOSIS_TIER = {
    "nv": RiskTier.low,
    "df": RiskTier.low,
    "bkl": RiskTier.monitor,
    "vasc": RiskTier.monitor,
    "akiec": RiskTier.clinical_evaluation,
    "bcc": RiskTier.clinical_evaluation,
    "mel": RiskTier.clinical_evaluation,
}
SITE_LOCALIZATIONS: dict[AnatomicalSite, set[str]] = {
    AnatomicalSite.palm: {"hand", "acral"},
    AnatomicalSite.sole: {"foot", "acral"},
    AnatomicalSite.nail: {"hand", "foot", "acral"},
    AnatomicalSite.mucosa: {"genital"},
    AnatomicalSite.other: set(),
}
DIAGNOSIS_MEANING: dict[str, str] = {
    "nv": (
        "In HAM10000 this label is melanocytic nevus — a common mole. "
        "Color-similar neighbors with this tag are not proof your spot is a mole."
    ),
    "mel": (
        "This dataset tag is melanoma. Among color-similar reference photos it is a "
        "reason to seek in-person review, not a diagnosis of your photo."
    ),
    "bkl": (
        "Benign keratosis in this set includes seborrheic keratoses and related lesions. "
        "They can look similar to other pigmented spots, especially on a phone camera."
    ),
    "bcc": (
        "Basal cell carcinoma in the reference set. On darker skin it may look like a "
        "scar, pink or dark patch, or poorly healing sore — a clinician should decide."
    ),
    "akiec": (
        "Actinic keratosis / intraepithelial carcinoma in HAM10000. Related to chronic "
        "sun damage; still not a verdict on your image."
    ),
    "vasc": "Vascular lesions (angiomas and similar). Color match alone cannot confirm this.",
    "df": "Dermatofibroma is a firm benign bump. Dataset neighbors are not a clinical exam.",
}
SITE_CONTEXT: dict[AnatomicalSite, str] = {
    AnatomicalSite.palm: (
        "Palms are a high-yield self-exam site on melanated skin. Acral melanoma can "
        "present as a dark patch or changing spot on the palm or between fingers."
    ),
    AnatomicalSite.sole: (
        "Soles are among the most important hidden sites. Photograph the heel, arch, "
        "and between toes; delay here is a common reason for late-stage presentation."
    ),
    AnatomicalSite.nail: (
        "A new or widening dark streak under a nail, or pigment involving the cuticle, "
        "warrants clinical review. Color matching cannot separate trauma from melanoma."
    ),
    AnatomicalSite.mucosa: (
        "Persistent pigmented patches in the mouth are hard to self-photograph. "
        "A dentist or dermatologist exam is more reliable than this tool."
    ),
    AnatomicalSite.other: (
        "On melanated skin, also check palms, soles, nails, and mucosa — not only "
        "sun-exposed skin highlighted in typical campaigns."
    ),
}
LIMITATIONS = (
    "Lookup uses mean CIE Lab color against Africa EHR / HAM10000 neighbors "
    "(mostly Fitzpatrick I–II dermoscopic images). It does not read borders, texture, "
    "or growth. Skin-tone tags are provisional; EHR fields are synthetic. "
    "This is not a diagnosis and is not calibrated as a melanoma detector."
)
SEEK_CARE = [
    "Rapid growth, bleeding, ulceration, or pain",
    "A new or widening pigmented streak under a nail",
    "A changing spot on a palm, sole, or in the mouth",
    "Any lesion you or a clinician are already worried about",
]

INDEX_PATH = Path(__file__).resolve().parents[2] / "data" / "africa_ehr_index.json"

_index: dict[str, Any] | None = None
_lab = None
_site_codes: list[str] | None = None
_dx_codes: list[str] | None = None


def _ssl_context():
    try:
        import certifi
        import ssl

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None


def index_path() -> Path:
    return INDEX_PATH


def load_index() -> dict[str, Any]:
    global _index
    if _index is not None:
        return _index
    if INDEX_PATH.exists():
        _index = json.loads(INDEX_PATH.read_text())
        return _index
    rows = fetch_rows_via_hub_api()
    if not rows:
        rows = load_rows_via_parquet()
    if not rows:
        rows = load_rows_via_datasets()
    _index = {"dataset": DATASET_ID, "rows": rows}
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(_index))
    return _index


def warmup_index() -> dict[str, Any]:
    """Parse JSON once and build Lab arrays for vectorized k-NN."""
    global _lab, _site_codes, _dx_codes
    data = load_index()
    if _lab is not None:
        return data
    import numpy as np

    rows = data["rows"]
    _lab = np.asarray([[row["L"], row["A"], row["B"]] for row in rows], dtype=np.float32)
    _site_codes = [str(row["loc"]).lower() for row in rows]
    _dx_codes = [str(row["d"]) for row in rows]
    return data


def fetch_rows_via_hub_api(page_size: int = 100) -> list[dict[str, Any]]:
    """Tabular rows from the Hugging Face dataset server (no image bytes)."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        url = (
            "https://datasets-server.huggingface.co/rows"
            f"?dataset={DATASET_ID}&config=default&split=train"
            f"&offset={offset}&length={page_size}"
        )
        payload = _get_json(url)
        batch = payload.get("rows") or []
        if not batch:
            break
        for item in batch:
            row = item.get("row") or {}
            rec = _compact_row(row)
            if rec:
                rows.append(rec)
        total = int(payload.get("num_rows_total") or 0)
        offset += len(batch)
        if offset >= total or len(batch) < page_size:
            break
    return rows


def _get_json(url: str, attempts: int = 6) -> dict[str, Any]:
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Vision.AI/0.1"})
            with urllib.request.urlopen(req, timeout=90, context=_ssl_context()) as resp:
                return json.loads(resp.read().decode())
        except Exception as exc:
            last_error = exc
            if attempt < attempts - 1:
                import time

                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}") from last_error


def load_rows_via_parquet() -> list[dict[str, Any]]:
    """Read tabular columns from the unified parquet (skips decoding images)."""
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download

    path = hf_hub_download(
        repo_id=DATASET_ID,
        filename="data/africanized_skin_cancer_unified.parquet",
        repo_type="dataset",
    )
    names = set(pq.ParquetFile(path).schema_arrow.names)
    cols = [name for name in KEEP if name in names]
    table = pq.read_table(path, columns=cols)
    rows: list[dict[str, Any]] = []
    for example in table.to_pylist():
        rec = _compact_row(example)
        if rec:
            rows.append(rec)
    return rows


def load_rows_via_datasets() -> list[dict[str, Any]]:
    """User-requested path: datasets.load_dataset(...). Drops the image column."""
    from datasets import load_dataset

    ds = load_dataset(DATASET_ID, split="train")
    drop = [name for name in ds.column_names if name not in KEEP]
    if drop:
        ds = ds.remove_columns(drop)
    rows: list[dict[str, Any]] = []
    for example in ds:
        rec = _compact_row(example)
        if rec:
            rows.append(rec)
    return rows


def _compact_row(row: dict[str, Any]) -> dict[str, Any] | None:
    try:
        L = float(row["L_mean"])
        A = float(row["A_mean"])
        B = float(row["B_mean"])
    except (KeyError, TypeError, ValueError):
        return None
    dx = str(row.get("diagnosis") or row.get("dx") or "").lower()
    if dx not in DIAGNOSIS_TIER:
        return None
    return {
        "id": str(row.get("image_id") or ""),
        "d": dx,
        "loc": str(row.get("localization") or "unknown"),
        "tone": str(row.get("skin_tone") or row.get("phototype_bucket") or ""),
        "L": round(L, 3),
        "A": round(A, 3),
        "B": round(B, 3),
        "c": str(row.get("country") or "") or None,
    }


def lab_means(image: Image.Image) -> tuple[float, float, float]:
    lab = image.convert("LAB")
    lab.thumbnail((128, 128))
    pixels = list(lab.getdata())
    n = max(len(pixels), 1)
    L = sum(p[0] for p in pixels) / n
    A = sum(p[1] for p in pixels) / n
    B = sum(p[2] for p in pixels) / n
    return L, A, B


def nearest_neighbors(
    L: float,
    A: float,
    B: float,
    site: AnatomicalSite,
    k: int,
) -> tuple[list[tuple[float, dict[str, Any]]], dict[str, float]]:
    import numpy as np

    data = warmup_index()
    rows = data["rows"]
    if _lab is None or _site_codes is None or _dx_codes is None or len(rows) == 0:
        return [], {}
    query = np.asarray([L, A, B], dtype=np.float32)
    dist = np.sqrt(np.sum((_lab - query) ** 2, axis=1))
    site_w = np.ones(len(rows), dtype=np.float32)
    targets = SITE_LOCALIZATIONS.get(site, set())
    if targets:
        site_w = np.array(
            [1.35 if loc in targets else 1.0 for loc in _site_codes],
            dtype=np.float32,
        )
    weight = site_w / (dist + 1.0)
    take = min(k, len(rows))
    top_idx = np.argpartition(-weight, take - 1)[:take]
    kth_dist = float(np.max(dist[top_idx]))
    cancer_idx = np.array([i for i, dx in enumerate(_dx_codes) if dx in CANCERISH], dtype=np.int32)
    extra: list[int] = []
    if len(cancer_idx) > 0:
        # Pull in nearby cancer-tagged cases even if nevus neighbors outrank them.
        near = cancer_idx[dist[cancer_idx] <= (kth_dist * 1.4)]
        if len(near) > 0:
            extra = near[np.argsort(dist[near])][:5].tolist()
    merge = list(dict.fromkeys([int(i) for i in top_idx] + extra))
    merge.sort(key=lambda i: -float(weight[i]))
    scored: list[tuple[float, dict[str, Any]]] = []
    votes: dict[str, float] = {}
    for i in merge:
        row = {**rows[int(i)], "dist": float(dist[int(i)])}
        w = float(weight[int(i)])
        scored.append((w, row))
        dx = row["d"]
        votes[dx] = votes.get(dx, 0.0) + w
    return scored, votes


def _malignant_share(votes: dict[str, float]) -> float:
    total = sum(votes.values()) or 1.0
    malignant = votes.get("mel", 0.0) + votes.get("bcc", 0.0) + votes.get("akiec", 0.0)
    return malignant / total


def votes_to_tier(votes: dict[str, float]) -> RiskTier:
    if not votes:
        return RiskTier.monitor
    if _malignant_share(votes) > 0:
        return RiskTier.clinical_evaluation
    tier_scores: dict[RiskTier, float] = {
        RiskTier.low: 0.0,
        RiskTier.monitor: 0.0,
        RiskTier.clinical_evaluation: 0.0,
    }
    for dx, weight in votes.items():
        tier_scores[DIAGNOSIS_TIER[dx]] += weight
    return max(tier_scores, key=tier_scores.get)


def _plain_verdict(code: str, votes: dict[str, float], cancer_floor: float = 0.0) -> tuple[str, str]:
    phrase = PLAIN_PRIMARY.get(code, DIAGNOSIS_LABELS.get(code, code))
    clinical = DIAGNOSIS_LABELS.get(code, code)
    total = sum(votes.values()) or 1.0
    cancer_codes = [
        dx for dx in ("mel", "bcc", "akiec") if (votes.get(dx, 0.0) / total) > cancer_floor
    ]
    if code in CANCERISH:
        verdict = (
            f"You most likely have {phrase}. See a clinician — this app cannot confirm cancer."
        )
    elif cancer_codes:
        names = ", ".join(PLAIN_PRIMARY[dx] for dx in cancer_codes)
        share = _malignant_share(votes)
        verdict = (
            f"Similar photos include {names} ({share:.0%} of the match). "
            "Get this checked in person — we cannot rule out cancer from color matching."
        )
    else:
        verdict = f"You most likely have {phrase} ({clinical.lower()})."
    return phrase, verdict


def build_detailed_report(
    votes: dict[str, float],
    site: AnatomicalSite,
    cancer_floor: float = 0.0,
    limitations: str | None = None,
) -> DetailedReport:
    total = sum(votes.values()) or 1.0
    ranked = sorted(votes.items(), key=lambda item: -item[1])
    primary_code = ranked[0][0] if ranked else "nv"
    primary_share = (ranked[0][1] / total) if ranked else 0.0
    primary_label = DIAGNOSIS_LABELS.get(primary_code, primary_code)
    plain_primary, plain_verdict = _plain_verdict(primary_code, votes, cancer_floor)
    cancer_share = _malignant_share(votes)
    differential = [
        DifferentialItem(
            code=code,
            label=DIAGNOSIS_LABELS.get(code, code),
            plain_label=PLAIN_PRIMARY.get(code, DIAGNOSIS_LABELS.get(code, code)),
            share=round(weight / total, 4),
            meaning=DIAGNOSIS_MEANING.get(code, ""),
        )
        for code, weight in ranked
    ]
    return DetailedReport(
        headline=(
            f"Screening impression: {primary_label.lower()}–like neighbors "
            f"({primary_share:.0%} of weighted votes) — not a diagnosis"
        ),
        plain_verdict=plain_verdict,
        plain_primary=plain_primary,
        primary_code=primary_code,
        primary_label=primary_label,
        primary_share=round(primary_share, 4),
        cancer_neighbor_share=round(cancer_share, 4),
        has_cancer_neighbors=cancer_share > cancer_floor,
        differential=differential,
        what_this_usually_means=DIAGNOSIS_MEANING.get(primary_code, ""),
        site_context=SITE_CONTEXT[site],
        limitations=limitations if limitations is not None else LIMITATIONS,
        when_to_seek_care=SEEK_CARE,
    )


class AfricaEhrKnnAnalyzer:
    """k-NN on LAB color vs Africa EHR reference table. Screening only."""

    def analyze(self, image_bytes: bytes, site: AnatomicalSite):
        from app.schemas import AnalyzeResponse, DISCLAIMER, TIER_LABELS

        image = _open_rgb(image_bytes)
        stats = _image_stats(image)
        L, A, B = lab_means(image)
        stats["lab_L"] = round(L, 4)
        stats["lab_A"] = round(A, 4)
        stats["lab_B"] = round(B, 4)

        top, votes = nearest_neighbors(L, A, B, site, settings.africa_knn_k)
        tier = votes_to_tier(votes)
        matches = [
            NeighborMatch(
                diagnosis=row["d"],
                diagnosis_label=DIAGNOSIS_LABELS.get(row["d"], row["d"]),
                localization=row["loc"],
                skin_tone=row["tone"],
                country=row.get("c"),
                distance=round(row["dist"], 3),
            )
            for _, row in top[:5]
        ]
        vote_labels = {
            DIAGNOSIS_LABELS.get(dx, dx): round(weight, 3)
            for dx, weight in sorted(votes.items(), key=lambda x: -x[1])
        }
        top_dx = Counter(row["d"] for _, row in top).most_common(1)
        top_name = DIAGNOSIS_LABELS.get(top_dx[0][0], top_dx[0][0]) if top_dx else "unknown"
        report = build_detailed_report(votes, site)
        from app.services.image_quality import assess_quality

        quality = assess_quality(image)
        if not quality["ok"]:
            tier = RiskTier.clinical_evaluation
            report.plain_verdict = (
                "This photo is not reliable for screening ("
                + "; ".join(quality["messages"])
                + "). Get it checked in person — do not trust a class name from a poor photo."
            )
            report.headline = "Unreliable photo — get this checked"
        return AnalyzeResponse(
            analysis_mode="africa_ehr_knn",
            risk_tier=tier,
            label=TIER_LABELS[tier],
            rationale=(
                f"Similar Lab-color reference cases from {DATASET_ID} "
                f"(HAM10000 + synthetic African EHR). "
                f"k={settings.africa_knn_k}. Closest labels lean toward {top_name}. "
                "Matching anatomy is up-weighted when you select palm, sole, nail, or mucosa. "
                "This is not a diagnosis."
            ),
            educational_context=EDUCATION[tier],
            recommended_actions=ACTIONS[tier],
            disclaimer=DISCLAIMER,
            site=site,
            latency_ms=0,
            image_stats=stats,
            dataset=DATASET_ID,
            index_size=len(load_index()["rows"]),
            diagnosis_votes=vote_labels,
            nearest_matches=matches,
            detailed_report=report,
            quality_ok=quality["ok"],
            quality_flags=quality["flags"],
            quality_messages=quality["messages"],
        )
