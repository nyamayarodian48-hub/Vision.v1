import type { AnatomicalSite, DetailedReport, RiskTier } from "./types";

export const SITE_LABELS: Record<AnatomicalSite, string> = {
  palm: "Palm",
  sole: "Sole",
  nail: "Nail bed",
  mucosa: "Oral mucosa",
  other: "Other site",
};

export function tierClass(tier: RiskTier): string {
  if (tier === "clinical_evaluation") return "bg-ink text-mint";
  if (tier === "monitor") return "bg-ink/80 text-cream";
  return "bg-mint text-ink";
}

export function intakeSummary(params: {
  createdAt: string;
  site: AnatomicalSite;
  notes: string;
  label: string;
  rationale: string;
  disclaimer: string;
  analysisMode?: string;
  report?: DetailedReport | null;
  qualityMessages?: string[];
}): string {
  const mode = params.analysisMode ?? "stub";
  const lines = [
    "Dermatology Intake Summary — Vision.AI",
    "----------------------------------------------",
    `Date: ${params.createdAt}`,
    `Anatomical site: ${SITE_LABELS[params.site]}`,
    `Screening tier (${mode}): ${params.label}`,
    params.notes ? `User notes: ${params.notes}` : "User notes: (none)",
    "",
    params.report?.plain_verdict
      ? params.report.plain_verdict
      : `Rationale: ${params.rationale}`,
  ];
  if (params.qualityMessages && params.qualityMessages.length > 0) {
    lines.push("", "Photo quality:", ...params.qualityMessages.map((m) => `- ${m}`));
  }
  if (params.report) {
    const share = Math.round(params.report.primary_share * 100);
    lines.push(
      "",
      "Detailed screening report (not a diagnosis)",
      params.report.plain_verdict ?? params.report.headline,
      `Based on similar photos in the reference set (${share}% match share).`,
      `Primary neighbor label: ${params.report.primary_label} (${share}%)`,
      ...(params.report.has_cancer_neighbors
        ? [
            `Cancer-tagged neighbor share: ${Math.round((params.report.cancer_neighbor_share ?? 0) * 100)}%`,
          ]
        : []),
      params.report.what_this_usually_means,
      params.report.site_context,
      "",
      "Differential (weighted neighbor share):",
      ...params.report.differential.map(
        (item) => `- ${item.plain_label ?? item.label}: ${Math.round(item.share * 100)}%`,
      ),
      "",
      `Limitations: ${params.report.limitations}`,
      "Seek care for: " + params.report.when_to_seek_care.join("; "),
    );
  }
  lines.push("", params.disclaimer, "", "This summary is generated for a clinical visit. It is not a diagnosis.");
  return lines.join("\n");
}
