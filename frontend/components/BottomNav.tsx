"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Scissors, Settings } from "./icons";

export function BottomNav() {
  const pathname = usePathname();
  const links = [
    { href: "/", label: "Studio", icon: Scissors },
    { href: "/settings", label: "Instellingen", icon: Settings },
  ];
  return (
    <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-white/[0.07] bg-ink/95 backdrop-blur-xl sm:hidden">
      <div className="grid grid-cols-2 pb-safe">
        {links.map((link) => {
          const active = link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
          const Icon = link.icon;
          return (
            <Link
              key={link.href}
              href={link.href}
              aria-current={active ? "page" : undefined}
              className={`flex flex-col items-center gap-1 py-2.5 text-[10px] font-medium transition ${
                active ? "text-accent" : "text-muted"
              }`}
            >
              <Icon className="h-5 w-5" />
              {link.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
