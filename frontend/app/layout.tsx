import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Vision.AI",
  description: "Skin lesion screening trained on darker skin. Not a diagnosis.",
  applicationName: "Vision.AI",
  icons: {
    icon: [{ url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
    apple: [{ url: "/apple-touch-icon.png", sizes: "180x180", type: "image/png" }],
  },
  appleWebApp: { capable: true, title: "Vision.AI", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ececec" },
    { media: "(prefers-color-scheme: dark)", color: "#363636" },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="font-sans">
        <header className="sticky top-0 z-10 border-b border-line bg-bar py-2 text-center text-[15px]">
          Vision.AI
        </header>
        <main className="flex min-h-[calc(100vh-2.5rem)] flex-col pb-24">{children}</main>
      </body>
    </html>
  );
}
