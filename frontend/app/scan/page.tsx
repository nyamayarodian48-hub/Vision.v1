"use client";

import { useCallback, useEffect, useRef, useState, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { analyzeImage } from "@/lib/api";
import { blobToDataUrl, setLastResult } from "@/lib/history";
import { newId } from "@/lib/id";
import { SITE_LABELS } from "@/lib/copy";
import type { AnatomicalSite } from "@/lib/types";

const SITES: AnatomicalSite[] = ["palm", "sole", "nail", "mucosa", "other"];

export default function ScanPage() {
  return (
    <Suspense fallback={<p className="text-muted">Loading capture tools…</p>}>
      <ScanForm />
    </Suspense>
  );
}

function ScanForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const siteParam = searchParams.get("site");
  const [site, setSite] = useState<AnatomicalSite>(() =>
    SITES.includes(siteParam as AnatomicalSite) ? (siteParam as AnatomicalSite) : "other",
  );
  const [notes, setNotes] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [cameraOn, setCameraOn] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [lightHint, setLightHint] = useState("Pending");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stopCamera = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOn(false);
  }, []);

  const sampleBrightness = useCallback(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || video.readyState < 2) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    canvas.width = 64;
    canvas.height = 64;
    ctx.drawImage(video, 0, 0, 64, 64);
    const data = ctx.getImageData(0, 0, 64, 64).data;
    let sum = 0;
    for (let i = 0; i < data.length; i += 4) {
      sum += 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
    }
    const mean = sum / (data.length / 4);
    if (mean < 40) setLightHint("Too dark");
    else if (mean > 230) setLightHint("Too bright");
    else setLightHint("Usable");
  }, []);

  async function startCamera() {
    setCameraError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Live camera is not supported here. Use Take photo instead.");
      fileRef.current?.click();
      return;
    }
    const attempts: MediaStreamConstraints[] = [
      { audio: false, video: { facingMode: { ideal: "environment" } } },
      { audio: false, video: { facingMode: "environment" } },
      { audio: false, video: true },
    ];
    let stream: MediaStream | null = null;
    let last: unknown;
    for (const constraints of attempts) {
      try {
        stream = await navigator.mediaDevices.getUserMedia(constraints);
        break;
      } catch (err) {
        last = err;
      }
    }
    if (!stream) {
      const name = last instanceof DOMException ? last.name : "";
      setCameraError(
        name === "NotAllowedError"
          ? "Camera permission was denied. Use Take photo, or allow camera in Settings."
          : "Live preview is not available on this phone. Use Take photo instead.",
      );
      return;
    }
    streamRef.current = stream;
    const video = videoRef.current;
    if (video) {
      video.setAttribute("playsinline", "true");
      video.setAttribute("webkit-playsinline", "true");
      video.muted = true;
      video.srcObject = stream;
      try {
        await video.play();
      } catch {
        /* iOS sometimes plays after the element is visible */
      }
    }
    setCameraOn(true);
  }

  function captureStill() {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0);
    canvas.toBlob(
      async (next) => {
        if (!next) return;
        setBlob(next);
        setPreview(await blobToDataUrl(next));
        stopCamera();
      },
      "image/jpeg",
      0.92,
    );
  }

  async function onFile(file: File | undefined) {
    if (!file) return;
    setBlob(file);
    setPreview(await blobToDataUrl(file));
    stopCamera();
  }

  async function submit() {
    if (!blob) return;
    setBusy(true);
    setError(null);
    try {
      const result = await analyzeImage(blob, site, notes);
      const thumbnail = preview ?? (await blobToDataUrl(blob));
      setLastResult({
        id: newId(),
        createdAt: new Date().toISOString(),
        thumbnail,
        site,
        notes,
        result,
      });
      router.push("/results");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze image.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (SITES.includes(siteParam as AnatomicalSite)) {
      setSite(siteParam as AnatomicalSite);
    }
  }, [siteParam]);

  useEffect(() => () => stopCamera(), [stopCamera]);
  useEffect(() => {
    if (!cameraOn) return;
    const id = window.setInterval(sampleBrightness, 700);
    return () => window.clearInterval(id);
  }, [cameraOn, sampleBrightness]);

  const lighting = cameraOn ? lightHint : preview ? "Captured" : "Pending";
  const focus = cameraOn || preview ? "Hold steady" : "Pending";
  const contrast = preview || cameraOn ? "Check even light" : "Pending";

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <div className="overflow-hidden rounded-[2rem] bg-ink text-cream">
        <div className="h-1.5 w-24 bg-mint" />
        <div className="space-y-4 px-6 py-8 sm:px-8">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-mint">Step 02 of 04</p>
          <h1 className="text-3xl font-semibold">Image Capture</h1>
          <label className="block text-sm">
            Anatomical site
            <select
              className="mt-1 w-full rounded-xl border border-cream/15 bg-ink px-3 py-2 text-cream"
              value={site}
              onChange={(e) => setSite(e.target.value as AnatomicalSite)}
            >
              {SITES.map((s) => (
                <option key={s} value={s}>
                  {SITE_LABELS[s]}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            Symptoms (optional)
            <textarea
              className="mt-1 w-full rounded-xl border border-cream/15 bg-transparent px-3 py-2 text-cream placeholder:text-cream/40"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Itching, duration, previous treatments…"
            />
          </label>
        </div>
      </div>

      <section>
        <h2 className="text-2xl font-semibold">Upload affected areas</h2>
        <p className="mt-2 text-muted">
          Fill the frame with the spot, even light, hold still. Phone snapshots from a
          distance are often unlike dermoscopy — the app will say uncertain instead of naming
          a class. Take photo is the most reliable path on iPhone. Not a diagnosis.
        </p>
        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="flex min-h-[220px] flex-col items-center justify-center rounded-3xl border border-dashed border-sand bg-paper/60 p-6 text-center">
            {preview ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={preview} alt="Captured lesion" className="max-h-48 w-full object-contain" />
            ) : (
              <video
                ref={videoRef}
                autoPlay
                muted
                playsInline
                className="max-h-48 w-full bg-ink/5 object-contain"
              />
            )}
            <p className="mt-3 text-xs font-semibold uppercase tracking-widest text-muted">Frontal view</p>
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {!preview && (
                <button
                  type="button"
                  onClick={cameraOn ? captureStill : startCamera}
                  className="rounded-pill bg-mint px-5 py-2 text-xs font-semibold uppercase tracking-wide text-ink"
                >
                  {cameraOn ? "Capture" : "Open camera"}
                </button>
              )}
              {preview && (
                <button
                  type="button"
                  onClick={() => {
                    setPreview(null);
                    setBlob(null);
                  }}
                  className="rounded-pill bg-mint px-5 py-2 text-xs font-semibold uppercase tracking-wide text-ink"
                >
                  Retake
                </button>
              )}
              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                className="text-xs font-semibold uppercase tracking-wide text-muted"
              >
                Take photo
              </button>
            </div>
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => onFile(e.target.files?.[0])}
            />
            <canvas ref={canvasRef} className="hidden" />
          </div>
          <div className="flex min-h-[220px] flex-col items-center justify-center rounded-3xl border border-dashed border-sand bg-paper/40 p-6 text-center text-muted">
            <p className="text-xs font-semibold uppercase tracking-widest">Side view</p>
            <p className="mt-2 text-sm">Optional — not required for this screening pass.</p>
          </div>
        </div>
        {cameraError && <p className="mt-3 text-sm text-ink">{cameraError}</p>}
        {preview && (
          <ol className="mt-4 list-decimal space-y-1 rounded-3xl bg-paper px-5 py-4 pl-8 text-sm ring-1 ring-sand">
            <li>The spot fills the frame (not a wide shot of the room or limb).</li>
            <li>Light is even — no flash glare, not too dark.</li>
            <li>There is one lesion in the photo, edges in focus.</li>
          </ol>
        )}
      </section>

      <section className="rounded-3xl bg-paper p-5 ring-1 ring-sand">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold uppercase tracking-[0.16em]">Real-time quality check</h3>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {[
            ["Lighting", lighting],
            ["Focus", focus],
            ["Contrast", contrast],
          ].map(([label, value]) => (
            <div key={label} className="rounded-2xl bg-cream px-4 py-3 text-center">
              <p className="text-xs font-semibold uppercase tracking-widest text-muted">{label}</p>
              <p className="mt-1 text-sm font-medium">{value}</p>
            </div>
          ))}
        </div>
      </section>

      {error && <p className="text-sm text-ink">{error}</p>}
      {(lightHint === "Too dark" || lightHint === "Too bright") && cameraOn && (
        <p className="text-sm text-ink">
          Lighting is {lightHint.toLowerCase()}. Improve the light before you capture — poor
          photos are flagged as unreliable.
        </p>
      )}

      <button
        type="button"
        disabled={!blob || busy}
        onClick={submit}
        className="w-full rounded-pill bg-ink px-6 py-4 text-sm font-semibold uppercase tracking-wider text-cream disabled:opacity-40"
      >
        {busy ? "Analyzing…" : "Proceed to analysis"}
      </button>
    </div>
  );
}
