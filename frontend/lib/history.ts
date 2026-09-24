import type { ScanRecord } from "./types";

const KEY = "melanatedskin.history.v1";
const ONBOARDING_KEY = "melanatedskin.onboarded.v1";
const LAST_RESULT_KEY = "melanatedskin.lastResult.v1";

export function hasOnboarded(): boolean {
  if (typeof window === "undefined") return false;
  return localStorage.getItem(ONBOARDING_KEY) === "1";
}

export function markOnboarded(): void {
  localStorage.setItem(ONBOARDING_KEY, "1");
}

export function loadHistory(): ScanRecord[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as ScanRecord[]) : [];
  } catch {
    return [];
  }
}

export function saveScan(record: ScanRecord): void {
  const next = [record, ...loadHistory()].slice(0, 40);
  localStorage.setItem(KEY, JSON.stringify(next));
}

export function setLastResult(record: ScanRecord): void {
  sessionStorage.setItem(LAST_RESULT_KEY, JSON.stringify(record));
}

export function getLastResult(): ScanRecord | null {
  if (typeof window === "undefined") return null;
  const raw = sessionStorage.getItem(LAST_RESULT_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as ScanRecord;
  } catch {
    return null;
  }
}

export function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}
