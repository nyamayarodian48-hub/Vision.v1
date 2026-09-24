"use client";

import { useState } from "react";
import Link from "next/link";
import { BodyMap } from "@/components/BodyMap";
import type { AnatomicalSite } from "@/lib/types";

export default function GuidePage() {
  const [site, setSite] = useState<AnatomicalSite>("palm");

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-semibold tracking-tight">Anatomical mapping for hidden sites</h1>
      <p className="max-w-2xl text-ink/75">
        On melanated skin, melanoma and other cancers more often appear on non-sun-exposed
        areas. Select a region for photo instructions, then start a scan tagged to that site.
      </p>
      <BodyMap selected={site} onSelect={setSite} />
      <Link
        href={`/scan?site=${site}`}
        className="inline-flex rounded-pill bg-ink px-5 py-2.5 text-cream"
      >
        Photograph this area
      </Link>
    </div>
  );
}
