export function formatClock(seconds?: number | null): string {
  if (seconds === undefined || seconds === null || Number.isNaN(seconds)) return "–";
  const total = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

export function formatMinutes(seconds?: number | null): string {
  if (!seconds) return "0 min";
  const minutes = seconds / 60;
  if (minutes < 1) return `${Math.max(0, Math.round(seconds))} sec`;
  return `${minutes.toFixed(minutes >= 100 ? 0 : 1)} min`;
}

export function formatBytes(bytes?: number | null): string {
  if (!bytes) return "0 MB";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}

export function formatDate(value?: string | null): string {
  if (!value) return "–";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "–";
  return new Intl.DateTimeFormat("nl-NL", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function timeAgo(value?: string | null): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const diff = Math.max(0, Date.now() - date.getTime()) / 1000;
  if (diff < 60) return "zojuist";
  if (diff < 3600) return `${Math.floor(diff / 60)} min geleden`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} uur geleden`;
  return `${Math.floor(diff / 86400)} dag${Math.floor(diff / 86400) === 1 ? "" : "en"} geleden`;
}

export function scoreTone(score: number): string {
  if (score >= 80) return "text-accent-blue border-accent-blue/40 bg-accent-blue/10";
  if (score >= 65) return "text-accent border-accent/40 bg-accent/10";
  return "text-slate-300 border-white/10 bg-white/5";
}

export function statusLabel(status: string): string {
  switch (status) {
    case "queued":
      return "In wachtrij";
    case "downloading":
      return "Video ophalen";
    case "analyzing":
      return "Analyseren";
    case "rendering":
      return "Renderen";
    case "completed":
      return "Klaar";
    case "failed":
      return "Mislukt";
    case "pending":
      return "Wacht op render";
    case "ready":
      return "Klaar";
    default:
      return status;
  }
}

export function statusDot(status: string): string {
  switch (status) {
    case "completed":
    case "ready":
      return "bg-emerald-400";
    case "failed":
      return "bg-rose-400";
    case "queued":
    case "pending":
      return "bg-slate-400";
    default:
      return "bg-accent animate-pulse";
  }
}

export const EDIT_STYLE_LABELS: Record<string, string> = {
  minimal: "Rustig",
  bold: "Krachtig",
  creator: "Creator",
  dynamic: "Dynamisch",
};

export const CAPTION_STYLE_LABELS: Record<string, string> = {
  minimal: "Minimalistisch",
  bold: "Bold",
  creator: "Creator-stijl",
  dynamic: "Dynamisch",
};

export const CROP_MODE_LABELS: Record<string, string> = {
  center: "Midden (slim)",
  left: "Links",
  right: "Rechts",
};

export const LANGUAGE_OPTIONS = [
  { value: "auto", label: "Automatisch" },
  { value: "nl", label: "Nederlands" },
  { value: "en", label: "Engels" },
  { value: "de", label: "Duits" },
  { value: "fr", label: "Frans" },
  { value: "es", label: "Spaans" },
];
