import Link from "next/link";
import type { ReactNode } from "react";
import type { Step } from "@/lib/types";
import { statusDot, statusLabel } from "@/lib/format";

export function StatusBadge({ status }: { status: string }) {
  return (
    <span className="chip border-white/10 bg-white/[0.04] text-slate-300">
      <span className={`h-1.5 w-1.5 rounded-full ${statusDot(status)}`} />
      {statusLabel(status)}
    </span>
  );
}

export function ModeBadge({ mode }: { mode: string }) {
  if (mode === "ai") {
    return (
      <span className="chip border-accent/40 bg-accent/10 text-accent">
        AI-modus
      </span>
    );
  }
  return (
    <span className="chip border-white/10 bg-white/[0.04] text-muted">
      Heuristisch
    </span>
  );
}

export function ProgressBar({
  value,
  className = "",
}: {
  value: number;
  className?: string;
}) {
  const safe = Math.max(0, Math.min(100, value || 0));
  return (
    <div className={`h-1.5 w-full overflow-hidden rounded-full bg-white/[0.07] ${className}`}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-accent to-accent-blue transition-all duration-500"
        style={{ width: `${safe}%` }}
      />
    </div>
  );
}

const STEP_THRESHOLDS = [4, 37, 60, 71, 99];

export function StepBar({
  progress,
  steps,
  compact = false,
}: {
  progress: number;
  steps?: Step[];
  compact?: boolean;
}) {
  const list =
    steps ??
    [
      { key: "ingest", label: "Video ophalen" },
      { key: "audio", label: "Audio analyseren" },
      { key: "detect", label: "Beste momenten zoeken" },
      { key: "render", label: "Clips monteren" },
      { key: "export", label: "Clip exporteren" },
    ];
  return (
    <ol className={`flex ${compact ? "gap-1.5" : "flex-wrap gap-2"}`}>
      {list.map((step, index) => {
        const threshold = STEP_THRESHOLDS[index] ?? 100;
        const done = progress >= threshold;
        const active =
          !done &&
          (index === 0 ? progress > 0 : progress >= (STEP_THRESHOLDS[index - 1] ?? 0));
        return (
          <li
            key={step.key}
            className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px] font-medium ${
              done
                ? "border-accent/30 bg-accent/10 text-accent"
                : active
                  ? "border-accent-blue/40 bg-accent-blue/10 text-accent-blue"
                  : "border-white/[0.07] bg-white/[0.02] text-muted"
            }`}
          >
            <span
              className={`flex h-3.5 w-3.5 items-center justify-center rounded-full text-[8px] ${
                done ? "bg-accent text-ink" : active ? "bg-accent-blue text-ink" : "bg-white/10"
              }`}
            >
              {done ? "✓" : index + 1}
            </span>
            {compact ? null : step.label}
          </li>
        );
      })}
    </ol>
  );
}

export function Stat({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string;
  hint?: string;
  icon?: ReactNode;
}) {
  return (
    <div className="card p-4">
      <div className="flex items-center justify-between">
        <span className="label">{label}</span>
        {icon ? <span className="text-accent">{icon}</span> : null}
      </div>
      <p className="mt-2 text-2xl font-semibold tracking-tight text-white">{value}</p>
      {hint ? <p className="mt-1 text-xs text-muted">{hint}</p> : null}
    </div>
  );
}

export function Banner({
  tone = "info",
  title,
  children,
  action,
}: {
  tone?: "info" | "warning" | "error" | "success";
  title?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  const tones: Record<string, string> = {
    info: "border-accent-blue/25 bg-accent-blue/[0.06] text-slate-200",
    warning: "border-amber-400/25 bg-amber-400/[0.07] text-amber-100",
    error: "border-rose-400/30 bg-rose-500/[0.08] text-rose-100",
    success: "border-emerald-400/25 bg-emerald-400/[0.06] text-emerald-100",
  };
  return (
    <div className={`rounded-2xl border px-4 py-3 text-sm ${tones[tone]}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          {title ? <p className="font-semibold">{title}</p> : null}
          <div className="mt-0.5 text-[13px] opacity-90">{children}</div>
        </div>
        {action}
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="card flex flex-col items-center gap-2 border-dashed border-white/10 bg-white/[0.015] px-6 py-10 text-center">
      <p className="text-sm font-semibold text-slate-200">{title}</p>
      <p className="max-w-md text-xs text-muted">{children}</p>
      {action}
    </div>
  );
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={`animate-spin ${className}`}>
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.2" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function BackLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex items-center gap-2 text-xs font-medium text-muted transition hover:text-white"
    >
      ← {children}
    </Link>
  );
}
