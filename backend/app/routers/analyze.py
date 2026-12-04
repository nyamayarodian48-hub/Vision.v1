from collections import defaultdict, deque
from threading import Lock
from time import perf_counter, time

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from app.config import settings
from app.schemas import AnatomicalSite, AnalyzeResponse, HealthResponse
from app.services.analyzer import get_analyzer

router = APIRouter()
_analyzer = None
_hits: dict[str, deque[float]] = defaultdict(deque)
_hits_lock = Lock()


def _rate_limit(request: Request) -> None:
    limit = settings.analyze_rate_limit
    window = settings.analyze_rate_window_s
    if limit <= 0:
        return
    ip = (
        request.headers.get("fly-client-ip")
        or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )
    now = time()
    with _hits_lock:
        bucket = _hits[ip]
        while bucket and now - bucket[0] > window:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many scans from this address. Wait a minute and try again.",
            )
        bucket.append(now)


def _get():
    global _analyzer
    if _analyzer is None:
        _analyzer = get_analyzer()
    return _analyzer


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    inst = _get()
    name = inst.__class__.__name__
    if name == "HamIiCnnAnalyzer":
        mode = "ham10000_cnn_mixed"
    elif name == "AfricaEhrKnnAnalyzer":
        mode = "africa_ehr_knn"
    else:
        mode = "stub"
    dataset = None
    size = None
    if mode in {"africa_ehr_knn", "ham10000_cnn_mixed"}:
        from app.services.africa_dataset import DATASET_ID, load_index

        dataset = DATASET_ID
        if mode == "africa_ehr_knn":
            size = len(load_index()["rows"])
        else:
            from app.services.cnn_analyzer import META_PATH
            import json

            if META_PATH.exists():
                size = json.loads(META_PATH.read_text()).get("train_images")
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        analysis_mode=mode,
        dataset=dataset,
        index_size=size,
    )


@router.get("/v1/model")
def model_info() -> dict:
    from app.services.cnn_analyzer import META_PATH
    import json

    if not META_PATH.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No CNN model on this machine.")
    return json.loads(META_PATH.read_text())


@router.post("/v1/analyze", response_model=AnalyzeResponse)
async def analyze(
    request: Request,
    image: UploadFile = File(...),
    site: AnatomicalSite = Form(AnatomicalSite.other),
    notes: str = Form(""),
) -> AnalyzeResponse:
    del notes  # accepted for API compatibility; not persisted
    _rate_limit(request)
    content_type = (image.content_type or "application/octet-stream").split(";")[0].strip().lower()
    if content_type not in settings.allowed_content_types:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Upload a JPEG, PNG, or WebP image.",
        )

    payload = await image.read()
    if not payload:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Empty file.")
    if len(payload) > settings.max_image_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image exceeds 8 MB limit.",
        )

    started = perf_counter()
    try:
        result = _get().analyze(payload, site)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    result.latency_ms = int((perf_counter() - started) * 1000)
    return result
