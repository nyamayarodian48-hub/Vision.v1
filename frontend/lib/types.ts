export type RiskTier = "low" | "monitor" | "clinical_evaluation";
export type AnatomicalSite = "palm" | "sole" | "nail" | "mucosa" | "other";
export type AnalysisMode = "stub" | "africa_ehr_knn" | "ham10000_cnn_mixed";

export type NeighborMatch = {
  diagnosis: string;
  diagnosis_label: string;
  localization: string;
  skin_tone: string;
  country?: string | null;
  distance: number;
};

export type DifferentialItem = {
  code: string;
  label: string;
  plain_label?: string;
  share: number;
  meaning: string;
};

export type DetailedReport = {
  headline: string;
  plain_verdict?: string;
  plain_primary?: string;
  primary_code: string;
  primary_label: string;
  primary_share: number;
  cancer_neighbor_share?: number;
  has_cancer_neighbors?: boolean;
  differential: DifferentialItem[];
  what_this_usually_means: string;
  site_context: string;
  limitations: string;
  when_to_seek_care: string[];
};

export type AnalyzeResponse = {
  analysis_mode: AnalysisMode;
  risk_tier: RiskTier;
  label: string;
  rationale: string;
  educational_context: string;
  recommended_actions: string[];
  disclaimer: string;
  site: AnatomicalSite;
  latency_ms: number;
  image_stats?: Record<string, number>;
  dataset?: string | null;
  index_size?: number | null;
  diagnosis_votes?: Record<string, number> | null;
  nearest_matches?: NeighborMatch[];
  detailed_report?: DetailedReport | null;
  quality_ok?: boolean;
  quality_flags?: string[];
  quality_messages?: string[];
};

export type ScanRecord = {
  id: string;
  createdAt: string;
  thumbnail: string;
  site: AnatomicalSite;
  notes: string;
  result: AnalyzeResponse;
};
