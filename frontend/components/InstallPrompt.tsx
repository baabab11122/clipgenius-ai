"use client";

import { useEffect, useState } from "react";

interface InstallEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

const DISMISS_KEY = "clipgenius-install-dismissed";

export function InstallPrompt() {
  const [event, setEvent] = useState<InstallEvent | null>(null);
  const [visible, setVisible] = useState(false);
  const [ios, setIos] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (process.env.NEXT_PUBLIC_NATIVE_APP === "1") return;
    if ("Capacitor" in window) return;
    const standalone =
      window.matchMedia("(display-mode: standalone)").matches ||
      (window.navigator as Navigator & { standalone?: boolean }).standalone === true;
    if (standalone) return;
    if (localStorage.getItem(DISMISS_KEY) === "1") return;

    const userAgent = window.navigator.userAgent;
    const isIos =
      /iphone|ipad|ipod/i.test(userAgent) &&
      /safari/i.test(userAgent) &&
      !/crios|fxios/i.test(userAgent);
    if (isIos) {
      setIos(true);
      setVisible(true);
    }

    const handler = (incoming: Event) => {
      incoming.preventDefault();
      setEvent(incoming as InstallEvent);
      setVisible(true);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  async function install() {
    if (!event) return;
    await event.prompt();
    const choice = await event.userChoice.catch(() => ({ outcome: "dismissed" as const }));
    if (choice.outcome === "accepted") {
      setVisible(false);
    }
  }

  function dismiss() {
    localStorage.setItem(DISMISS_KEY, "1");
    setVisible(false);
  }

  if (!visible) return null;

  return (
    <div className="fixed inset-x-3 bottom-[calc(4.6rem+env(safe-area-inset-bottom))] z-30 sm:inset-x-auto sm:right-4 sm:w-80">
      <div className="card space-y-2.5 border-accent/20 p-3.5 shadow-glow">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[13px] font-semibold text-white">Zet ClipGenius op je telefoon</p>
            <p className="mt-0.5 text-[11px] leading-relaxed text-muted">
              {ios
                ? "Tik op Delen (⤴) en kies “Zet op beginscherm”."
                : "Open de app daarna direct vanaf je beginscherm."}
            </p>
          </div>
          <button
            type="button"
            onClick={dismiss}
            aria-label="Melding sluiten"
            className="rounded-md px-1.5 text-muted hover:text-white"
          >
            ×
          </button>
        </div>
        {event ? (
          <button type="button" onClick={install} className="btn-primary w-full !py-2 text-xs">
            Toevoegen aan beginscherm
          </button>
        ) : null}
      </div>
    </div>
  );
}
