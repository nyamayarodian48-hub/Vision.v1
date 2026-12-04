from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers.analyze import router as analyze_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        from app.services.africa_dataset import warmup_index
        from app.services.cnn_analyzer import cnn_available, _session_load

        warmup_index()
        if cnn_available():
            _session_load()
            from app.services.photo_check import warmup

            warmup()
        if not settings.offline:
            from app.services.push import vapid_keys

            vapid_keys()
    except Exception:
        pass
    yield


app = FastAPI(
    title=settings.app_name,
    description="Screening and education API. Africa EHR k-NN or stub — not a diagnostic service.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze_router)

if not settings.offline:
    from app.routers.push import router as push_router

    app.include_router(push_router)
