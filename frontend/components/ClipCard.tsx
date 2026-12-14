import Link from "next/link";
import { apiUrl, mediaUrl } from "@/lib/api";
import { clipHref } from "@/lib/routes";
import type { Clip } from "@/lib/types";
import { formatClock, scoreTone } from "@/lib/format";
import { Download, Play } from "./icons";

export function ClipCard({ clip, compact = false }: { clip: Clip; compact?: boolean }) {
  const ready = clip.status === "ready";
  return (
    <article className="card group overflow-hidden">
      <div className="relative aspect-[9/16] w-full overflow-hidden bg-gradient-to-br from-accent/15 via-panel-soft to-accent-blue/10">
        {clip.thumbnail_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={mediaUrl(clip.thumbnail_url) || undefined}
            alt=""
            className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.02]"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-muted/50">
            <Play className="h-8 w-8" />
          </div>
        )}
        <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-ink/90 to-transparent" />

        <div className="absolute left-2 top-2 flex flex-col gap-1.5">
          <span className={`chip ${scoreTone(clip.score)}`}>{Math.round(clip.score)}/100</span>
          {clip.captions_burned ? (
            <span className="chip border-emerald-400/25 bg-emerald-400/10 text-emerald-200">
              ondertitels
            </span>
          ) : null}
        </div>

        <span className="absolute right-2 top-2 rounded-md bg-ink/75 px-1.5 py-0.5 text-[10px] font-semibold text-slate-200">
          #{clip.rank}
        </span>

        {ready ? (
          <Link
            href={clipHref(clip.id)}
            className="absolute inset-0 flex items-center justify-center opacity-0 transition group-hover:opacity-100"
            aria-label="Clip openen"
          >
            <span className="flex h-11 w-11 items-center justify-center rounded-full bg-ink/70 text-white backdrop-blur">
              <Play className="h-4 w-4 translate-x-[1px]" />
            </span>
          </Link>
        ) : null}

        <div className="absolute inset-x-2 bottom-2 flex items-end justify-between gap-2">
          <span className="rounded-md bg-ink/70 px-1.5 py-0.5 text-[10px] font-medium text-slate-200">
            {formatClock(clip.start)}–{formatClock(clip.end)}
          </span>
          <span className="rounded-md bg-ink/70 px-1.5 py-0.5 text-[10px] font-medium text-slate-300">
            {clip.status === "ready"
              ? `${clip.subtitle_count} caps`
              : clip.status === "failed"
                ? "mislukt"
                : "renderen…"}
          </span>
        </div>
      </div>

      <div className="space-y-2 p-3">
        <Link href={clipHref(clip.id)} className="block">
          <p className="line-clamp-2 text-[13px] font-semibold leading-snug text-slate-100">
            {clip.title || "Clip zonder titel"}
          </p>
        </Link>
        {!compact && clip.reason ? (
          <p className="line-clamp-2 text-[11px] leading-snug text-muted">{clip.reason}</p>
        ) : null}
        {clip.error ? (
          <p className="line-clamp-2 text-[11px] text-rose-300">{clip.error}</p>
        ) : null}
        <div className="flex items-center justify-between gap-2 pt-0.5">
          <Link href={clipHref(clip.id)} className="text-[11px] font-medium text-accent hover:text-white">
            Bewerken
          </Link>
          {ready ? (
            <a
              href={apiUrl(`/clips/${clip.id}/download`)}
              className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-300 hover:text-white"
            >
              <Download className="h-3.5 w-3.5" /> MP4
            </a>
          ) : (
            <span className="text-[11px] text-muted">wacht…</span>
          )}
        </div>
      </div>
    </article>
  );
}
