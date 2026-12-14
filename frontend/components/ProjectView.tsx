"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ClipCard } from "@/components/ClipCard";
import { Download, Film, Refresh, Trash } from "@/components/icons";
import {
  BackLink,
  Banner,
  EmptyState,
  ModeBadge,
  ProgressBar,
  Spinner,
  StatusBadge,
  StepBar,
} from "@/components/ui";
import { api, ApiError, apiUrl, mediaUrl } from "@/lib/api";
import {
  CAPTION_STYLE_LABELS,
  EDIT_STYLE_LABELS,
  formatClock,
  formatDate,
  timeAgo,
} from "@/lib/format";
import { projectHref } from "@/lib/routes";
import type { Clip, Project } from "@/lib/types";

const ACTIVE = new Set(["queued", "downloading", "analyzing", "rendering"]);
const COUNT_OPTIONS = [5, 10, 15, 20];

export function ProjectView({ projectId }: { projectId: string }) {
  const router = useRouter();
  const id = projectId;

  const [project, setProject] = useState<Project | null>(null);
  const [clips, setClips] = useState<Clip[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [count, setCount] = useState(10);
  const [style, setStyle] = useState("creator");
  const [captionStyle, setCaptionStyle] = useState("bold");
  const [initialized, setInitialized] = useState(false);

  const refresh = useCallback(async () => {
    if (!id) return;
    try {
      const [projectValue, clipValues] = await Promise.all([
        api.project(id),
        api.clips(id),
      ]);
      setProject(projectValue);
      setClips(clipValues);
      setError(null);
      if (!initialized) {
        setCount(projectValue.target_clips);
        setStyle(projectValue.edit_style);
        setCaptionStyle(projectValue.caption_style);
        setInitialized(true);
      }
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Project niet gevonden.");
    } finally {
      setLoading(false);
    }
  }, [id, initialized]);

  useEffect(() => {
    refresh();
    const timer = setInterval(() => {
      api
        .project(id)
        .then((value) => {
          setProject(value);
          if (ACTIVE.has(value.status)) {
            api.clips(id).then(setClips).catch(() => undefined);
          }
        })
        .catch(() => undefined);
    }, 2500);
    return () => clearInterval(timer);
  }, [id, refresh]);

  async function retry() {
    if (!id) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.retryProject(id);
      await refresh();
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : "Opnieuw starten mislukt.");
    } finally {
      setBusy(false);
    }
  }

  async function regenerate() {
    if (!id) return;
    setBusy(true);
    setActionError(null);
    try {
      await api.regenerate(id, {
        target_clips: count,
        edit_style: style,
        caption_style: captionStyle,
      });
      await refresh();
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : "Opnieuw genereren mislukt.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!id) return;
    if (!window.confirm("Project en alle clips definitief verwijderen?")) return;
    setBusy(true);
    try {
      await api.deleteProject(id);
      router.push("/");
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : "Verwijderen mislukt.");
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="card flex items-center justify-center gap-2 py-16 text-xs text-muted">
        <Spinner /> Project laden…
      </div>
    );
  }

  if (error || !project) {
    return (
      <div className="space-y-4">
        <BackLink href="/">Terug naar studio</BackLink>
        <Banner tone="error" title="Project niet beschikbaar">
          {error || "Dit project bestaat niet of is verwijderd."}
        </Banner>
      </div>
    );
  }

  const active = ACTIVE.has(project.status);
  const readyClips = clips.filter((clip) => clip.status === "ready");

  return (
    <div className="space-y-6">
      <BackLink href="/">Terug naar studio</BackLink>

      <section className="card overflow-hidden">
        <div className="flex flex-col gap-5 p-5 sm:flex-row">
          <div className="relative aspect-[9/16] w-32 shrink-0 overflow-hidden rounded-xl border border-white/10 bg-gradient-to-br from-accent/15 to-accent-blue/10">
            {project.thumbnail_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={mediaUrl(project.thumbnail_url) || undefined} alt="" className="h-full w-full object-cover" />
            ) : (
              <div className="flex h-full w-full items-center justify-center text-muted/60">
                <Film className="h-6 w-6" />
              </div>
            )}
            {project.duration ? (
              <span className="absolute bottom-1.5 right-1.5 rounded bg-ink/80 px-1 py-0.5 text-[9px] text-slate-200">
                {formatClock(project.duration)}
              </span>
            ) : null}
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <StatusBadge status={project.status} />
              <ModeBadge mode={project.mode} />
              {project.detected_language ? (
                <span className="chip border-white/10 bg-white/[0.04] text-muted">
                  {project.detected_language}
                </span>
              ) : null}
              <span className="chip border-white/10 bg-white/[0.04] text-muted">
                {project.source_type === "upload" ? "upload" : "link"}
              </span>
            </div>
            <h1 className="mt-2.5 text-xl font-semibold leading-snug tracking-tight text-white sm:text-2xl">
              {project.title || "Video ophalen…"}
            </h1>
            <p className="mt-1 text-xs text-muted">
              {formatDate(project.created_at)} · {timeAgo(project.updated_at)} bijgewerkt ·{" "}
              {project.ready_count}/{project.clip_count || project.target_clips} clips klaar
            </p>
            {project.source_url ? (
              <p className="mt-1 truncate text-[11px] text-muted/80">{project.source_url}</p>
            ) : null}

            <div className="mt-4 space-y-2">
              <div className="flex items-center justify-between text-[11px] text-muted">
                <span>{project.stage}</span>
                <span className="font-semibold text-accent">{project.progress}%</span>
              </div>
              <ProgressBar value={project.progress} />
              <StepBar progress={project.progress} steps={project.steps} />
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-2">
              {readyClips.length ? (
                <a
                  href={apiUrl(`/projects/${project.id}/download`)}
                  className="btn-ghost !py-2 text-xs"
                >
                  <Download className="h-3.5 w-3.5" /> Download alle clips (ZIP)
                </a>
              ) : null}
              {project.status === "failed" ? (
                <button onClick={retry} disabled={busy} className="btn-primary !py-2 text-xs">
                  <Refresh className="h-3.5 w-3.5" /> Opnieuw proberen
                </button>
              ) : null}
              <Link href={`${projectHref(project.id)}#clips`} className="btn-ghost !py-2 text-xs">
                Naar clips
              </Link>
              <button
                onClick={remove}
                disabled={busy || active}
                className="btn-danger !py-2 text-xs"
              >
                <Trash className="h-3.5 w-3.5" /> Verwijderen
              </button>
            </div>
          </div>
        </div>
      </section>

      {project.error ? (
        <Banner tone="error" title="Verwerking mislukt">
          {project.error}
        </Banner>
      ) : null}
      {actionError ? (
        <Banner tone="error" title="Actie mislukt">
          {actionError}
        </Banner>
      ) : null}
      {project.warning ? (
        <Banner tone="warning" title="Aandachtspunt">
          {project.warning}
        </Banner>
      ) : null}

      <section className="grid gap-4 lg:grid-cols-[1fr_320px] lg:items-start">
        <div id="clips" className="space-y-3">
          <div className="flex items-end justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Clips</h2>
              <p className="text-[11px] text-muted">
                {active
                  ? "Clips verschijnen zodra ze gerenderd zijn."
                  : `${readyClips.length} klaar van ${clips.length} geselecteerde momenten.`}
              </p>
            </div>
            <span className="text-[11px] text-muted">doel: {project.target_clips}</span>
          </div>

          {clips.length ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {clips.map((clip) => (
                <ClipCard key={clip.id} clip={clip} compact />
              ))}
            </div>
          ) : active ? (
            <div className="card flex items-center justify-center gap-2 py-12 text-xs text-muted">
              <Spinner /> Momenten worden geselecteerd…
            </div>
          ) : (
            <EmptyState
              title="Geen clips"
              action={
                <button onClick={regenerate} disabled={busy} className="btn-primary !py-2 text-xs">
                  Opnieuw genereren
                </button>
              }
            >
              Er zijn geen clips beschikbaar voor dit project. Pas de instellingen aan en
              genereer opnieuw.
            </EmptyState>
          )}
        </div>

        <aside className="card space-y-3 p-4">
          <div>
            <h2 className="text-sm font-semibold text-white">Opnieuw genereren</h2>
            <p className="mt-0.5 text-[11px] text-muted">
              De bronvideo wordt hergebruikt; alleen selectie en montage worden opnieuw gedaan.
            </p>
          </div>

          <label className="flex flex-col gap-1.5">
            <span className="label">Aantal clips</span>
            <select
              value={count}
              onChange={(event) => setCount(Number(event.target.value))}
              className="select"
            >
              {COUNT_OPTIONS.map((value) => (
                <option key={value} value={value}>
                  {value} clips
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="label">Editstijl</span>
            <select
              value={style}
              onChange={(event) => setStyle(event.target.value)}
              className="select"
            >
              {Object.entries(EDIT_STYLE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="label">Ondertitelstijl</span>
            <select
              value={captionStyle}
              onChange={(event) => setCaptionStyle(event.target.value)}
              className="select"
            >
              {Object.entries(CAPTION_STYLE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <button
            onClick={regenerate}
            disabled={busy || active}
            className="btn-primary w-full !py-2 text-xs"
          >
            {busy ? <Spinner className="h-3.5 w-3.5" /> : <Sparkle />} Opnieuw genereren
          </button>

          <div className="space-y-1.5 border-t border-white/[0.06] pt-3 text-[11px] text-muted">
            <p>
              Audio normaliseren:{" "}
              <span className="text-slate-300">{project.normalize_audio ? "aan" : "uit"}</span>
            </p>
            <p>
              Ruisonderdrukking:{" "}
              <span className="text-slate-300">{project.denoise ? "aan" : "uit"}</span>
            </p>
            <p>
              Slimme reframe:{" "}
              <span className="text-slate-300">{project.smart_crop ? "aan" : "uit"}</span>
            </p>
            <p>
              Bron: <span className="text-slate-300">{project.width}×{project.height}</span>
              {project.has_audio ? " · met audio" : " · zonder audio"}
            </p>
            <p>
              Transcriptie:{" "}
              <span className="text-slate-300">{project.has_transcript ? "aanwezig" : "niet beschikbaar"}</span>
            </p>
          </div>
        </aside>
      </section>
    </div>
  );
}

function Sparkle() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-3.5 w-3.5">
      <path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M18.4 5.6l-2.8 2.8M8.4 15.6l-2.8 2.8" strokeLinecap="round" />
    </svg>
  );
}
