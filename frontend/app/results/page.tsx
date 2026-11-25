"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { getLastResult, loadHistory, saveScan } from "@/lib/history";
import { intakeSummary, SITE_LABELS, tierClass } from "@/lib/copy";
import type { ScanRecord } from "@/lib/types";

const RETAKE_STEPS = [
  "Fill the frame with one spot — not a wide shot of the room or limb.",
  "Use even light; avoid flash glare and deep shadows.",
  "Hold still so the edges of the lesion are sharp.",
];

export default function ResultsPage() {
  const router = useRouter();
  const [record, setRecord] = useState<ScanRecord | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const last = getLastResult();
    if (!last) {
      router.replace("/scan");
      return;
    }
    setRecord(last);
    setSaved(loadHistory().some((item) => item.id === last.id));
  }, [router]);

  const summary = useMemo(() => {
    if (!record) return "";
    return intakeSummary({
      createdAt: record.createdAt,
      site: record.site,
      notes: record.notes,
      label: record.result.label,
      rationale: record.result.rationale,
      disclaimer: record.result.disclaimer,
      analysisMode: record.result.analysis_mode,
      report: record.result.detailed_report,
      qualityMessages: record.result.quality_messages,
    });
  }, [record]);

  if (!record) return null;

  const { result } = record;
  const report = result.detailed_report;
  const sharePct = report ? Math.round(report.primary_share * 100) : null;
  const needsRetake =
    result.quality_ok === false || (result.quality_flags ?? []).includes("not_dermoscopy");
  const verdict = needsRetake
    ? (report?.headline ?? "Uncertain from this photo — get this checked")
    : (report?.plain_verdict ?? report?.headline ?? result.label);
  const scanHref = `/scan?site=${encodeURIComponent(record.site)}`;

  function persist() {
    if (!record) return;
    saveScan(record);
    setSaved(true);
  }

  function download() {
    const blob = new Blob([summary], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "dermatology-intake-summary.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      <p className="rounded-2xl bg-ink px-4 py-3 text-sm text-cream">{result.disclaimer}</p>

      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={record.thumbnail}
        alt="Scanned lesion"
        className="max-h-64 w-full rounded-3xl bg-paper object-contain ring-1 ring-sand"
      />
      <p className="text-sm text-muted">
        {SITE_LABELS[record.site]}
        {record.notes ? ` · ${record.notes}` : ""}
      </p>

      <section>
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-mint">
          {needsRetake ? "Photo not usable for this classifier" : "Based on your photo"}
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">{verdict}</h1>
        {needsRetake && report?.plain_verdict && report.plain_verdict !== verdict && (
          <p className="mt-3 text-sm text-muted">{report.plain_verdict}</p>
        )}
        {report?.has_cancer_neighbors && !needsRetake && (
          <p className="mt-4 rounded-2xl bg-ink px-4 py-3 text-sm text-mint">
            Cancer-class probability in this screening pass is{" "}
            {Math.round((report.cancer_neighbor_share ?? 0) * 100)}%. Get this checked. This
            app cannot confirm or rule out cancer.
          </p>
        )}
        {needsRetake && (
          <ol className="mt-4 list-decimal space-y-2 rounded-2xl bg-paper px-5 py-4 pl-8 text-sm ring-1 ring-sand">
            {RETAKE_STEPS.map((step) => (
              <li key={step}>{step}</li>
            ))}
            {(result.quality_messages ?? []).map((msg) => (
              <li key={msg}>{msg}</li>
            ))}
          </ol>
        )}
        {!needsRetake && result.quality_messages && result.quality_messages.length > 0 && (
          <ul className="mt-3 list-disc space-y-1 rounded-2xl bg-paper px-5 py-3 text-sm ring-1 ring-sand">
            {result.quality_messages.map((msg) => (
              <li key={msg}>{msg}</li>
            ))}
          </ul>
        )}
        {sharePct !== null && !needsRetake && (
          <p className="mt-3 text-muted">
            Top label share: {sharePct}% ({report?.primary_label}). That is not medical
            confidence.
            {result.analysis_mode === "ham10000_cnn_mixed"
              ? " Classifier trained on HAM10000 dermoscopy plus Fitzpatrick17k photos of darker skin. Africa EHR phototype tags are provisional; Fitzpatrick17k labels are atlas labels. This is not a diagnosis."
              : " Color-neighbor lookup on Africa EHR / HAM10000."}
          </p>
        )}
        {!needsRetake && (
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <span className={`rounded-full px-3 py-1 text-sm font-semibold ${tierClass(result.risk_tier)}`}>
              {result.label}
            </span>
            {result.analysis_mode === "ham10000_cnn_mixed" && (
              <span className="text-xs font-semibold uppercase tracking-wider text-muted">
                Mixed CNN
              </span>
            )}
          </div>
        )}
      </section>

      {needsRetake && (
        <Link
          href={scanHref}
          className="block w-full rounded-pill bg-ink px-6 py-4 text-center text-sm font-semibold uppercase tracking-wider text-cream"
        >
          Retake photo
        </Link>
      )}

      {!needsRetake && report && report.differential.length > 0 && (
        <section className="space-y-3 rounded-[2rem] bg-paper p-6 ring-1 ring-sand">
          <h2 className="text-lg font-semibold">Also looks like</h2>
          <ul className="space-y-2 text-sm">
            {report.differential.map((item) => {
              const cancer = ["mel", "bcc", "akiec"].includes(item.code);
              return (
                <li
                  key={item.code}
                  className={`flex justify-between gap-4 ${cancer ? "font-semibold" : ""}`}
                >
                  <span>{item.plain_label ?? item.label}</span>
                  <span className={cancer ? "text-ink" : "text-muted"}>
                    {Math.round(item.share * 100)}%
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {report && !needsRetake && (
        <section className="space-y-4 rounded-[2rem] bg-paper p-6 ring-1 ring-sand">
          <div>
            <h2 className="text-lg font-semibold">What that label means</h2>
            <p className="mt-2 text-sm text-ink/80">{report.what_this_usually_means}</p>
          </div>
          <p className="text-sm">{report.site_context}</p>
          <div>
            <h2 className="text-lg font-semibold">Why this can be wrong</h2>
            <p className="mt-2 text-sm text-muted">{report.limitations}</p>
          </div>
          <div>
            <h2 className="text-lg font-semibold">See a clinician if</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
              {report.when_to_seek_care.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </section>
      )}

      {report && needsRetake && report.when_to_seek_care.length > 0 && (
        <section className="space-y-4 rounded-[2rem] bg-paper p-6 ring-1 ring-sand">
          <h2 className="text-lg font-semibold">See a clinician if</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {report.when_to_seek_care.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </section>
      )}

      <ul className="list-disc space-y-1 pl-5 text-ink/80">
        {result.recommended_actions.map((action) => (
          <li key={action}>{action}</li>
        ))}
      </ul>

      {!needsRetake && result.nearest_matches && result.nearest_matches.length > 0 && (
        <section className="rounded-[2rem] bg-paper p-6 ring-1 ring-sand">
          <h2 className="text-lg font-semibold">Similar reference cases</h2>
          <p className="mt-1 text-sm text-muted">
            From {result.dataset} ({result.index_size} cases). Color similarity is not a
            diagnosis.
          </p>
          <ul className="mt-3 space-y-2 text-sm">
            {result.nearest_matches.map((match, i) => (
              <li key={`${match.diagnosis}-${i}`}>
                <span className="font-medium">{match.diagnosis_label}</span>
                {" · "}
                {match.localization}
                {" · "}
                {match.skin_tone}
                {match.country ? ` · ${match.country}` : ""}
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="text-sm text-muted">{result.rationale}</p>

      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          onClick={persist}
          disabled={saved}
          className="rounded-pill bg-ink px-4 py-2 text-sm font-semibold text-cream disabled:opacity-50"
        >
          {saved ? "Saved to history" : "Save to history"}
        </button>
        <button
          type="button"
          onClick={download}
          className="rounded-pill border border-sand bg-paper px-4 py-2 text-sm font-semibold"
        >
          Download summary
        </button>
        <button
          type="button"
          onClick={() => window.print()}
          className="rounded-pill border border-sand bg-paper px-4 py-2 text-sm font-semibold"
        >
          Print summary
        </button>
        <Link href={scanHref} className="px-4 py-2 text-sm text-ink underline underline-offset-4">
          {needsRetake ? "Retake photo" : "New scan"}
        </Link>
      </div>
      <pre className="print-summary whitespace-pre-wrap font-sans text-sm">{summary}</pre>
    </div>
  );
}
