"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { analyzeImage } from "@/lib/api";
import type { AnalyzeResponse, RiskTier } from "@/lib/types";

type ModelMeta = {
  train_images?: number;
  val_images?: number;
  source_counts?: Record<string, number>;
  group_counts?: Record<string, number>;
  val_acc?: number;
  mel_recall?: number | null;
  dark_mel_recall?: number | null;
  dark_val_images?: number;
};

const TIER_TEXT: Record<RiskTier, { title: string; tone: string }> = {
  low: { title: "Low concern", tone: "text-good" },
  monitor: { title: "Keep an eye on it", tone: "text-hard" },
  clinical_evaluation: { title: "Get it checked", tone: "text-again" },
};

const TIER_SENTENCE: Record<RiskTier, string> = {
  low: "That type is usually harmless, but watch for changes.",
  monitor: "Photograph it again in a few weeks and compare.",
  clinical_evaluation:
    "The cancer-type guesses add up high enough that a clinician should look at it.",
};

const RETAKE_STEPS = [
  "Fill the frame with one spot.",
  "Use even light, no flash glare.",
  "Hold still so the edges are sharp.",
];

function pct(value: number | null | undefined): string {
  return value == null ? "—" : `${Math.round(value * 100)}%`;
}

export default function Home() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const shootRef = useRef<HTMLInputElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [canStream, setCanStream] = useState(true);
  const [phoneUrl, setPhoneUrl] = useState<string | null>(null);
  const [cameraOn, setCameraOn] = useState(false);
  const [preview, setPreview] = useState<string | null>(null);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [meta, setMeta] = useState<ModelMeta | null>(null);

  const stopCamera = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOn(false);
  }, []);

  useEffect(() => () => stopCamera(), [stopCamera]);

  useEffect(() => {
    const video = videoRef.current;
    if (!cameraOn || !video || !streamRef.current) return;
    video.srcObject = streamRef.current;
    video.play().catch(() => undefined);
  }, [cameraOn]);

  useEffect(() => {
    fetch("/api/v1/model")
      .then((res) => (res.ok ? res.json() : null))
      .then(setMeta)
      .catch(() => setMeta(null));
  }, []);

  useEffect(() => {
    // Safari only allows a live camera on https or localhost; phones on http use the photo picker.
    const touch = window.matchMedia("(pointer: coarse)").matches;
    setCanStream(!!navigator.mediaDevices?.getUserMedia && !touch);
    if (!["localhost", "127.0.0.1"].includes(window.location.hostname)) return;
    fetch("/api/lan")
      .then((res) => (res.ok ? res.json() : null))
      .then((data: { url?: string | null } | null) => setPhoneUrl(data?.url ?? null))
      .catch(() => setPhoneUrl(null));
  }, []);

  function reset() {
    setPreview(null);
    setBlob(null);
    setResult(null);
    setError(null);
  }

  async function startCamera() {
    reset();
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("This browser has no webcam access. Use Choose photo.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: true });
      streamRef.current = stream;
      setCameraOn(true);
    } catch {
      setError("Webcam permission was denied. Allow the camera, or use Choose photo.");
    }
  }

  function capture() {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    canvas.getContext("2d")?.drawImage(video, 0, 0);
    canvas.toBlob(
      (next) => {
        if (!next) return;
        setBlob(next);
        setPreview(URL.createObjectURL(next));
        stopCamera();
      },
      "image/jpeg",
      0.92,
    );
  }

  function onFile(file: File | undefined) {
    if (!file) return;
    stopCamera();
    reset();
    setBlob(file);
    setPreview(URL.createObjectURL(file));
  }

  async function analyze() {
    if (!blob) return;
    setBusy(true);
    setError(null);
    try {
      setResult(await analyzeImage(blob, "other", ""));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze this photo.");
    } finally {
      setBusy(false);
    }
  }

  const needsRetake =
    !!result &&
    (result.quality_ok === false || (result.quality_flags ?? []).includes("not_dermoscopy"));
  const top3 = Object.entries(result?.diagnosis_votes ?? {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3);
  const tier = result ? TIER_TEXT[result.risk_tier] : null;

  return (
    <>
      <div className="mx-auto w-full max-w-2xl flex-1 px-5 py-8 text-center text-[20px] leading-relaxed">
        <p className="text-[15px] text-subtle">
          Skin lesion screening trained on darker skin. Not a diagnosis.
        </p>

        <div className="mt-6 flex min-h-[300px] items-center justify-center">
          {cameraOn ? (
            <video ref={videoRef} autoPlay muted playsInline className="max-h-[380px] w-full object-contain" />
          ) : preview ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={preview} alt="Skin spot" className="max-h-[380px] max-w-full object-contain" />
          ) : (
            <p className="text-subtle">Add a photo of a skin spot</p>
          )}
        </div>

        {error && <p className="mt-4 text-[16px] text-again">{error}</p>}

        {result && tier && (
          <>
            <hr className="my-6 border-line" />
            {needsRetake ? (
              <>
                <p className="text-[28px] font-semibold text-unsure">Uncertain from this photo</p>
                <p className="mt-2">This photo is too unlike the training images to trust a guess.</p>
                <ul className="mx-auto mt-3 max-w-md list-disc space-y-1 pl-6 text-left text-[16px]">
                  {RETAKE_STEPS.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                  {(result.quality_messages ?? []).map((msg) => (
                    <li key={msg}>{msg}</li>
                  ))}
                </ul>
              </>
            ) : (
              <>
                <p className={`text-[28px] font-semibold ${tier.tone}`}>{tier.title}</p>
                {top3[0] && (
                  <p className="mt-2">
                    The model&apos;s top guess is <strong>{top3[0][0].toLowerCase()}</strong> (
                    {pct(top3[0][1])}). {TIER_SENTENCE[result.risk_tier]}
                  </p>
                )}
                <div className="mx-auto mt-5 max-w-md space-y-2 text-left text-[15px]">
                  {top3.map(([label, share]) => (
                    <div key={label}>
                      <div className="flex justify-between">
                        <span>{label}</span>
                        <span className="text-subtle">{pct(share)}</span>
                      </div>
                      <div className="mt-1 h-1.5 bg-line">
                        <div className="h-1.5 bg-subtle" style={{ width: `${Math.max(2, share * 100)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
            <p className="mt-5 text-[14px] text-subtle">
              Screening only. It cannot confirm or rule out cancer. See a clinician about any
              changing spot.
            </p>
          </>
        )}

        <details className="mx-auto mt-10 max-w-xl border-t border-line pt-4 text-left text-[14px] text-subtle">
          <summary className="cursor-pointer text-center text-[15px] text-fg">How it works</summary>
          <div className="mt-3 space-y-3">
            <p>
              An EfficientNet-B0 neural network sorts a photo into seven lesion types (mole,
              melanoma, benign keratosis, basal cell carcinoma, actinic keratosis, vascular lesion,
              dermatofibroma). It can run fully offline on a laptop. Photos are analyzed in memory and
              never saved.
            </p>
            <p>
              Training data: {meta?.source_counts?.africa_ehr?.toLocaleString() ?? "—"} Africa EHR
              (HAM10000) dermoscopy photos plus {meta?.source_counts?.fitzpatrick17k ?? "—"}{" "}
              Fitzpatrick17k clinical photos of skin types 4–6. Darker-skin photos were shown to the
              model 4–8 times more often so it learns them better.
            </p>
            <table className="w-full border-collapse border border-line text-center">
              <tbody>
                <tr className="text-[18px] text-fg">
                  <td className="border border-line py-2">{pct(meta?.val_acc)}</td>
                  <td className="border border-line py-2">{pct(meta?.mel_recall)}</td>
                  <td className="border border-line py-2">{pct(meta?.dark_mel_recall)}</td>
                </tr>
                <tr className="text-[12px]">
                  <td className="border border-line py-1">overall accuracy</td>
                  <td className="border border-line py-1">melanomas caught (all skin)</td>
                  <td className="border border-line py-1">melanomas caught (darker skin)</td>
                </tr>
              </tbody>
            </table>
            <p>
              Measured on {meta?.val_images?.toLocaleString() ?? "—"} held-out photos
              {` (${meta?.dark_val_images ?? "—"} of darker skin)`} the model never trained on.
              Limits: Africa EHR skin-type tags are provisional, Fitzpatrick17k labels are atlas
              labels. Before guessing, a second check compares the photo with the training photos and
              looks for faces, so a selfie, a room, or a blurry shot is flagged as uncertain instead of
              guessed.
              This is not a diagnosis.
            </p>
          </div>
        </details>

        {phoneUrl && (
          <p className="mt-6 text-[14px] text-subtle">
            On an iPhone or iPad on the same Wi-Fi, open <span className="text-fg">{phoneUrl}</span>
          </p>
        )}
      </div>

      <footer className="fixed inset-x-0 bottom-0 z-10 border-t border-line bg-bar pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3">
        <div className="flex flex-wrap items-center justify-center gap-2 sm:gap-3">
          {result ? (
            <button type="button" onClick={reset} className="anki-btn">
              Scan another
            </button>
          ) : (
            <>
              {cameraOn ? (
                <button type="button" onClick={capture} className="anki-btn">
                  Capture
                </button>
              ) : canStream ? (
                <button type="button" onClick={startCamera} className="anki-btn">
                  Use webcam
                </button>
              ) : (
                <button type="button" onClick={() => shootRef.current?.click()} className="anki-btn">
                  Take photo
                </button>
              )}
              <button type="button" onClick={() => fileRef.current?.click()} className="anki-btn">
                Choose photo
              </button>
              <button
                type="button"
                disabled={!blob || busy}
                onClick={analyze}
                className="anki-btn min-w-[96px] font-medium sm:min-w-[120px]"
              >
                {busy ? "Analyzing…" : "Analyze"}
              </button>
            </>
          )}
        </div>
        <input
          ref={fileRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => {
            onFile(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <input
          ref={shootRef}
          type="file"
          accept="image/*"
          capture="environment"
          className="hidden"
          onChange={(e) => {
            onFile(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      </footer>
    </>
  );
}
