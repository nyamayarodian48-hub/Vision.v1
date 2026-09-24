"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { loadHistory } from "@/lib/history";
import { SITE_LABELS, tierClass } from "@/lib/copy";
import type { ScanRecord } from "@/lib/types";

export default function HistoryPage() {
  const [items, setItems] = useState<ScanRecord[]>([]);

  useEffect(() => {
    setItems(loadHistory());
  }, []);

  if (items.length === 0) {
    return (
      <div className="space-y-4">
        <h1 className="text-3xl font-semibold tracking-tight">Scan history</h1>
        <p className="text-muted">No scans saved in this browser yet.</p>
        <Link href="/scan" className="inline-flex rounded-pill bg-ink px-4 py-2 text-cream">
          Scan a lesion
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-semibold tracking-tight">Scan history</h1>
      <p className="text-sm text-ink/60">Stored only on this device. Not uploaded or synced.</p>
      <ul className="space-y-4">
        {items.map((item) => (
          <li key={item.id} className="flex gap-4 rounded-2xl bg-paper p-4 ring-1 ring-sand">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={item.thumbnail} alt="" className="h-20 w-20 rounded-xl object-cover" />
            <div className="min-w-0">
              <p className="text-sm text-ink/55">{new Date(item.createdAt).toLocaleString()}</p>
              <p className="font-medium">{SITE_LABELS[item.site]}</p>
              <span className={`mt-1 inline-block rounded-full px-2 py-0.5 text-xs ${tierClass(item.result.risk_tier)}`}>
                {item.result.label}
              </span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
