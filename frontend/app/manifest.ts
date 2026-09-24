import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Vision.AI",
    short_name: "Vision.AI",
    description: "Lesion screening and education. Not a diagnostic tool.",
    start_url: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#FAF6F2",
    theme_color: "#1A333A",
    icons: [
      {
        src: "/icons/icon-192.png",
        sizes: "192x192",
        type: "image/png",
        purpose: "any",
      },
      {
        src: "/icons/icon-512.png",
        sizes: "512x512",
        type: "image/png",
        purpose: "any",
      },
      {
        src: "/apple-touch-icon.png",
        sizes: "180x180",
        type: "image/png",
      },
    ],
  };
}
