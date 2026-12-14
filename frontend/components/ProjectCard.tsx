import Link from "next/link";
import { mediaUrl } from "@/lib/api";
import { projectHref } from "@/lib/routes";
import type { Project } from "@/lib/types";
import { formatClock, timeAgo } from "@/lib/format";
import { Film } from "./icons";
import { ModeBadge, ProgressBar, StatusBadge } from "./ui";

const ACTIVE_STATUSES = new Set(["queued", "downloading", "analyzing", "rendering"]);

export function ProjectCard({ project }: { project: Project }) {
  const active = ACTIVE_STATUSES.has(project.status);
  return (
    <Link
      href={projectHref(project.id)}
      className="card group overflow-hidden transition hover:border-accent/30 hover:shadow-glow"
    >
      <div className="relative aspect-video w-full overflow-hidden bg-gradient-to-br from-white/[0.05] to-transparent">
        {project.thumbnail_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={mediaUrl(project.thumbnail_url) || undefined}
            alt=""
            className="h-full w-full object-cover opacity-90 transition duration-500 group-hover:scale-[1.03] group-hover:opacity-100"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-muted/60">
            <Film className="h-7 w-7" />
          </div>
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-panel via-transparent to-transparent" />
        <div className="absolute left-2.5 top-2.5 flex flex-wrap gap-1.5">
          <StatusBadge status={project.status} />
          <ModeBadge mode={project.mode} />
        </div>
        {project.duration ? (
          <span className="absolute bottom-2.5 right-2.5 rounded-md bg-ink/80 px-1.5 py-0.5 text-[10px] font-medium text-slate-200">
            {formatClock(project.duration)}
          </span>
        ) : null}
      </div>

      <div className="space-y-2.5 p-3.5">
        <div>
          <p className="truncate text-sm font-semibold text-slate-100">
            {project.title || "Video ophalen…"}
          </p>
          <p className="mt-0.5 truncate text-[11px] text-muted">
            {project.stage}
          </p>
        </div>

        {active ? (
          <div className="space-y-1.5">
            <ProgressBar value={project.progress} />
            <div className="flex items-center justify-between text-[10px] text-muted">
              <span>{project.progress}%</span>
              <span>{project.ready_count}/{project.clip_count || project.target_clips} clips</span>
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-between text-[11px] text-muted">
            <span>
              {project.ready_count} {project.ready_count === 1 ? "clip" : "clips"}
              {project.clip_count !== project.ready_count
                ? ` · ${project.clip_count - project.ready_count} mislukt`
                : ""}
            </span>
            <span>{timeAgo(project.created_at)}</span>
          </div>
        )}
      </div>
    </Link>
  );
}

export { ACTIVE_STATUSES };
