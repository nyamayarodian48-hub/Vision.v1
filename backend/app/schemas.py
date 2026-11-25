from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class RiskTier(str, Enum):
    low = "low"
    monitor = "monitor"
    clinical_evaluation = "clinical_evaluation"


class AnatomicalSite(str, Enum):
    palm = "palm"
    sole = "sole"
    nail = "nail"
    mucosa = "mucosa"
    other = "other"


TIER_LABELS: dict[RiskTier, str] = {
    RiskTier.low: "Low Risk",
    RiskTier.monitor: "Monitor",
    RiskTier.clinical_evaluation: "Recommend Clinical Evaluation",
}

DISCLAIMER = (
    "This application is a screening and educational tool, not a diagnostic instrument. "
    "It does not detect, confirm, or rule out skin cancer. Seek in-person care from a "
    "qualified clinician for any concerning lesion, especially changing, bleeding, or painful spots."
)

AnalysisMode = Literal["stub", "africa_ehr_knn", "ham10000_cnn_mixed"]


class NeighborMatch(BaseModel):
    diagnosis: str
    diagnosis_label: str
    localization: str
    skin_tone: str
    country: str | None = None
    distance: float


class DifferentialItem(BaseModel):
    code: str
    label: str
    plain_label: str
    share: float
    meaning: str


class DetailedReport(BaseModel):
    headline: str
    plain_verdict: str
    plain_primary: str
    primary_code: str
    primary_label: str
    primary_share: float
    cancer_neighbor_share: float = 0.0
    has_cancer_neighbors: bool = False
    differential: list[DifferentialItem]
    what_this_usually_means: str
    site_context: str
    limitations: str
    when_to_seek_care: list[str]


class AnalyzeResponse(BaseModel):
    analysis_mode: AnalysisMode = "stub"
    risk_tier: RiskTier
    label: str
    rationale: str
    educational_context: str
    recommended_actions: list[str]
    disclaimer: str = DISCLAIMER
    site: AnatomicalSite
    latency_ms: int = Field(ge=0)
    image_stats: dict[str, float]
    dataset: str | None = None
    index_size: int | None = None
    diagnosis_votes: dict[str, float] | None = None
    nearest_matches: list[NeighborMatch] = Field(default_factory=list)
    detailed_report: DetailedReport | None = None
    quality_ok: bool = True
    quality_flags: list[str] = Field(default_factory=list)
    quality_messages: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    analysis_mode: AnalysisMode
    dataset: str | None = None
    index_size: int | None = None


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class PushSubscribeRequest(BaseModel):
    endpoint: str
    keys: PushKeys
    expirationTime: float | None = None


class ReleaseNotice(BaseModel):
    id: str
    title: str
    body: str
    url: str = "/"


class PushPublicKeyResponse(BaseModel):
    public_key: str
    latest: ReleaseNotice | None = None


class PushBroadcastRequest(BaseModel):
    title: str
    body: str
    url: str = "/"


class PushBroadcastResponse(BaseModel):
    sent: int
    failed: int
    notice: ReleaseNotice
