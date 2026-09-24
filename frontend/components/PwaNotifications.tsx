"use client";

import { useCallback, useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Capacitor } from "@capacitor/core";

const SEEN_KEY = "vision.release.seen";
const ENABLED_KEY = "vision.push.enabled";

type Release = { id: string; title: string; body: string; url: string };

function urlBase64ToUint8Array(base64: string): Uint8Array {
  const padding = "=".repeat((4 - (base64.length % 4)) % 4);
  const raw = atob((base64 + padding).replace(/-/g, "+").replace(/_/g, "/"));
  const output = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) output[i] = raw.charCodeAt(i);
  return output;
}

function isStandalone(): boolean {
  if (typeof window === "undefined") return false;
  const media = window.matchMedia("(display-mode: standalone)").matches;
  return media || Boolean((navigator as Navigator & { standalone?: boolean }).standalone);
}

function isIos(): boolean {
  if (typeof navigator === "undefined") return false;
  return /iphone|ipad|ipod/i.test(navigator.userAgent);
}

async function registerWorker(): Promise<ServiceWorkerRegistration | null> {
  if (!("serviceWorker" in navigator)) return null;
  return navigator.serviceWorker.register("/sw.js");
}

export function PwaNotifications() {
  const pathname = usePathname();
  const isNative = Capacitor.isNativePlatform();
  const [release, setRelease] = useState<Release | null>(null);
  const [pushState, setPushState] = useState<"hidden" | "offer" | "on" | "need-https" | "need-home" | "denied">(
    "hidden",
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isNative) return;
    void registerWorker();
  }, [isNative]);

  const loadKey = useCallback(async () => {
    if (isNative) return null;
    const res = await fetch("/api/v1/push/public-key");
    if (!res.ok) return null;
    return res.json() as Promise<{ public_key: string; latest: Release | null }>;
  }, [isNative]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const data = await loadKey().catch(() => null);
      if (cancelled || !data) return;
      const seen = localStorage.getItem(SEEN_KEY);
      if (data.latest && data.latest.id !== seen) setRelease(data.latest);

      const pushSupported = "Notification" in window && "PushManager" in window && "serviceWorker" in navigator;
      if (!pushSupported) {
        setPushState("hidden");
        return;
      }
      if (localStorage.getItem(ENABLED_KEY) === "1" && Notification.permission === "granted") {
        setPushState("on");
        return;
      }
      if (Notification.permission === "denied") {
        setPushState("denied");
        return;
      }
      if (!window.isSecureContext) {
        setPushState("need-https");
        return;
      }
      if (isIos() && !isStandalone()) {
        setPushState("need-home");
        return;
      }
      setPushState("offer");
    })();
    return () => {
      cancelled = true;
    };
  }, [loadKey]);

  async function enable() {
    setBusy(true);
    setError(null);
    try {
      const data = await loadKey();
      if (!data) throw new Error("Could not reach the API.");
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setPushState("denied");
        return;
      }
      const registration = (await navigator.serviceWorker.ready) || (await registerWorker());
      if (!registration) throw new Error("Service worker missing.");
      const subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(data.public_key) as BufferSource,
      });
      const res = await fetch("/api/v1/push/subscribe", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(subscription.toJSON()),
      });
      if (!res.ok) throw new Error("Could not save this device.");
      localStorage.setItem(ENABLED_KEY, "1");
      setPushState("on");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not enable alerts.");
    } finally {
      setBusy(false);
    }
  }

  if (isNative || pathname === "/onboarding") return null;

  return (
    <div className="mt-10 space-y-3">
      {release ? (
        <div className="rounded-2xl bg-ink px-4 py-3 text-cream">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-mint">What’s new</p>
          <p className="mt-1 font-semibold">{release.title}</p>
          <p className="mt-1 text-sm text-cream/75">{release.body}</p>
          <button
            type="button"
            className="mt-3 text-xs font-semibold uppercase tracking-wider text-mint"
            onClick={() => {
              localStorage.setItem(SEEN_KEY, release.id);
              setRelease(null);
            }}
          >
            Dismiss
          </button>
        </div>
      ) : null}

      {pushState === "offer" || pushState === "need-https" || pushState === "need-home" || pushState === "denied" ? (
        <div className="rounded-2xl bg-paper px-4 py-3 ring-1 ring-sand">
          <p className="text-sm font-semibold text-ink">Update alerts</p>
          {pushState === "offer" ? (
            <>
              <p className="mt-1 text-sm text-muted">
                Get a ping on this phone when the scanner or report changes.
              </p>
              <button
                type="button"
                onClick={() => void enable()}
                disabled={busy}
                className="mt-3 rounded-pill bg-ink px-4 py-2 text-xs font-semibold uppercase tracking-wider text-cream disabled:opacity-60"
              >
                {busy ? "Enabling…" : "Enable alerts"}
              </button>
            </>
          ) : null}
          {pushState === "need-home" ? (
            <p className="mt-1 text-sm text-muted">
              On iPhone, open Vision.AI from the Home Screen icon, then enable alerts here.
            </p>
          ) : null}
          {pushState === "need-https" ? (
            <p className="mt-1 text-sm text-muted">
              iPhone only allows push over HTTPS. You can still see “What’s new” when you open the
              app. Use a secure tunnel if you want live alerts.
            </p>
          ) : null}
          {pushState === "denied" ? (
            <p className="mt-1 text-sm text-muted">
              Notifications are blocked for this site. Enable them in iOS Settings if you want alerts.
            </p>
          ) : null}
          {error ? <p className="mt-2 text-sm text-red-700">{error}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
