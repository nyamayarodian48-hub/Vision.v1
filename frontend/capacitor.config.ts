import type { CapacitorConfig } from "@capacitor/cli";

const serverUrl = process.env.CAPACITOR_SERVER_URL?.trim();

if (serverUrl && !/^https:\/\/[a-z0-9.-]+(?::\d+)?(?:\/.*)?$/i.test(serverUrl)) {
  throw new Error("CAPACITOR_SERVER_URL must be a valid HTTPS URL.");
}

const config: CapacitorConfig = {
  appId: "com.diannyamayaro.visionai",
  appName: "Vision.AI",
  webDir: "capacitor-shell",
  ...(serverUrl
    ? {
        server: {
          url: serverUrl,
          cleartext: false,
        },
      }
    : {}),
};

export default config;
