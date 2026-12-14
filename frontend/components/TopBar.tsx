"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { AppConfig } from "@/lib/types";
import { Scissors, Sparkles } from "./icons";

export function TopBar() {
  const pathname = usePathname();
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .config()
      .then((value) => {
        if (!cancelled) setConfig(value);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const links = [
    { href: "/", label: "Studio" },
    { href: "/settings", label: "Instellingen" },
  ];

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.06] bg-ink/80 backdrop-blur-xl">
      <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="relative flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-blue text-ink shadow-glow-blue">
            <Scissors className="h-4 w-4" />
          </span>
          <span className="flex flex-col leading-tight">
            <span className="text-sm font-semibold tracking-tight text-white">ClipGenius AI</span>
            <span className="text-[10px] uppercase tracking-[0.16em] text-muted">clipping studio</span>
          </span>
        </Link>

        <nav className="hidden items-center gap-1 sm:flex">
          {links.map((link) => {
            const active =
              link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  active ? "bg-white/[0.06] text-white" : "text-muted hover:text-white"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          {failed ? (
            <span className="chip border-rose-400/30 bg-rose-500/10 text-rose-200">
              backend offline
            </span>
          ) : config?.ai.ready ? (
            <span className="chip border-accent/40 bg-accent/10 text-accent">
              <Sparkles className="h-3 w-3" /> AI actief
            </span>
          ) : (
            <span className="chip border-white/10 bg-white/[0.04] text-muted">
              Heuristische modus
            </span>
          )}
          <Link href="/settings" className="btn-ghost !px-2.5 !py-2" aria-label="Instellingen">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-4 w-4">
              <circle cx="12" cy="12" r="3" />
              <path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4" strokeLinecap="round" />
            </svg>
          </Link>
        </div>
      </div>
    </header>
  );
}
