import type { Metadata, Viewport } from "next";
import "./globals.css";
import { BottomNav } from "@/components/BottomNav";
import { InstallPrompt } from "@/components/InstallPrompt";
import { PwaRegister } from "@/components/PwaRegister";
import { TopBar } from "@/components/TopBar";

export const metadata: Metadata = {
  title: "ClipGenius AI — AI clipping studio",
  description:
    "Plak een videolink en krijg automatisch bewerkte verticale clips met ondertitels, klaar voor TikTok, Shorts en Reels.",
  applicationName: "ClipGenius AI",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "ClipGenius",
  },
  other: {
    "apple-mobile-web-app-capable": "yes",
    "format-detection": "telephone=no",
  },
  icons: {
    icon: [{ url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
    shortcut: "/icons/icon-192.png",
    apple: [{ url: "/icons/apple-touch-icon.png", sizes: "180x180", type: "image/png" }],
  },
};

export const viewport: Viewport = {
  themeColor: "#07070B",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="nl">
      <body className="font-sans">
        <TopBar />
        <main className="mx-auto w-full max-w-6xl px-4 pb-28 pt-6 sm:px-6 sm:pb-20 sm:pt-8">
          {children}
        </main>
        <footer className="mx-auto w-full max-w-6xl px-4 pb-24 text-xs text-muted sm:px-6 sm:pb-10">
          ClipGenius AI — verwerk alleen video&apos;s waarvoor je toestemming hebt. Geen DRM-omzeiling,
          geen nepresultaten. Export in 9:16 · 1080×1920 · H.264/AAC.
        </footer>
        <PwaRegister />
        <InstallPrompt />
        <BottomNav />
      </body>
    </html>
  );
}
