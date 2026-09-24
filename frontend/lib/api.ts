import type { AnalyzeResponse, AnatomicalSite } from "./types";

export async function analyzeImage(
  file: Blob,
  site: AnatomicalSite,
  notes: string,
): Promise<AnalyzeResponse> {
  const body = new FormData();
  body.append("image", file, "capture.jpg");
  body.append("site", site);
  if (notes.trim()) body.append("notes", notes.trim());

  const res = await fetch("/api/v1/analyze", {
    method: "POST",
    body,
  });

  if (!res.ok) {
    let detail = "Analysis failed.";
    try {
      const data = (await res.json()) as { detail?: string | Array<{ msg?: string }> };
      if (typeof data.detail === "string") detail = data.detail;
      else if (Array.isArray(data.detail) && data.detail[0]?.msg) detail = data.detail[0].msg;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }

  return res.json() as Promise<AnalyzeResponse>;
}
