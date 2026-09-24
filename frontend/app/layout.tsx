import { Outfit } from "next/font/google";
import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AppHeader } from "@/components/AppHeader";
import { PwaNotifications } from "@/components/PwaNotifications";

const sans = Outfit({
  subsets: ["latin"],
  variable: "--font-outfit",
  weight: ["300", "400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Vision.AI",
  description:
    "Lesion screening and education for melanated skin. Not a diagnostic tool.",
  applicationName: "Vision.AI",
  appleWebApp: {
    capable: true,
    title: "Vision.AI",
    statusBarStyle: "default",
  },
  icons: {
    icon: [{ url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
    apple: [{ url: "/apple-touch-icon.png", sizes: "180x180", type: "image/png" }],
  },
};

export const viewport: Viewport = {
  themeColor: "#FAF6F2",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${sans.variable} font-sans`}>
        <AppHeader />
        <main className="mx-auto min-h-[calc(100vh-6rem)] max-w-5xl px-4 py-10">
          {children}
          <PwaNotifications />
        </main>
      </body>
    </html>
  );
}
