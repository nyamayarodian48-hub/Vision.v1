"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { hasOnboarded } from "@/lib/history";

export default function HomePage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!hasOnboarded()) {
      router.replace("/onboarding");
      return;
    }
    setReady(true);
  }, [router]);

  if (!ready) return null;

  return (
    <div className="space-y-10">
      <section className="mx-auto max-w-3xl text-center">
        <p className="inline-flex rounded-full bg-mint/25 px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] text-ink/70">
          Screening, not a diagnosis
        </p>
        <h1 className="mt-6 text-4xl font-semibold leading-tight tracking-tight text-ink sm:text-5xl">
          Lesion screening
          <span className="mt-1 block italic font-medium">with honest limits.</span>
        </h1>
        <p className="mx-auto mt-5 max-w-xl text-muted">
          Capture a close-up, get an educational impression from a classifier trained on
          HAM10000 dermoscopy plus Fitzpatrick17k clinical photos of darker skin. Africa EHR
          phototype tags are provisional, and Fitzpatrick17k labels are atlas labels. Phone
          photos are often out of distribution. This is triage for a clinician visit — never a verdict.
        </p>
        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link
            href="/scan"
            className="rounded-pill bg-ink px-6 py-3 text-sm font-semibold text-cream"
          >
            Start Assessment
          </Link>
          <Link
            href="/learn"
            className="rounded-pill border border-sand bg-paper px-6 py-3 text-sm font-semibold text-ink"
          >
            View Research
          </Link>
        </div>
      </section>

      <section className="overflow-hidden rounded-[2rem] bg-ink text-cream shadow-xl">
        <div className="h-1.5 w-24 bg-mint" />
        <div className="grid gap-8 px-8 py-10 sm:grid-cols-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-mint">Step 02 of 04</p>
            <h2 className="mt-3 text-3xl font-semibold">Image Capture</h2>
            <ul className="mt-8 space-y-5 text-sm">
              <li className="flex gap-3">
                <span className="mt-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-mint text-xs font-bold text-ink">
                  ✓
                </span>
                <span>
                  <strong className="block">What the model saw</strong>
                  <span className="text-cream/60">
                    EfficientNet on HAM10000 dermoscopy plus Fitzpatrick17k photos of darker skin.
                    Darker photos are oversampled. This is still not a diagnosis.
                  </span>
                </span>
              </li>
              <li className="flex gap-3">
                <span className="mt-0.5 flex h-6 w-6 items-center justify-center rounded-full border border-mint text-xs font-bold text-mint">
                  02
                </span>
                <span>
                  <strong className="block">Clear close-ups</strong>
                  <span className="text-cream/60">Even light, fill the frame. Distant phone snapshots are often flagged as uncertain.</span>
                </span>
              </li>
              <li className="flex gap-3">
                <span className="mt-0.5 flex h-6 w-6 items-center justify-center rounded-full border border-cream/20 text-xs font-bold text-cream/40">
                  03
                </span>
                <span>
                  <strong className="block">Symptom notes</strong>
                  <span className="text-cream/60">Optional duration, change, and discomfort for your clinician.</span>
                </span>
              </li>
            </ul>
          </div>
          <div className="flex flex-col justify-end gap-3 sm:items-end">
            <Link href="/guide" className="text-sm text-mint underline-offset-4 hover:underline">
              Hidden sites guide
            </Link>
            <Link href="/history" className="text-sm text-cream/70 underline-offset-4 hover:underline">
              Local history
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
