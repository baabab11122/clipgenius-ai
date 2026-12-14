"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Download, Play, Refresh, Trash } from "@/components/icons";
import {
  BackLink,
  Banner,
  Spinner,
  StatusBadge,
} from "@/components/ui";
import { api, ApiError, apiUrl, mediaUrl } from "@/lib/api";
import {
  CAPTION_STYLE_LABELS,
  CROP_MODE_LABELS,
  formatClock,
  scoreTone,
} from "@/lib/format";
import { projectHref } from "@/lib/routes";
import type { Clip, Cue, Project } from "@/lib/types";

export function ClipView({ clipId }: { clipId: string }) {
  const router = useRouter();
  const id = clipId;

  const [clip, setClip] = useState<Clip | null>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [initialized, setInitialized] = useState(false);

  const [trimStart, setTrimStart] = useState(0);
  const [trimEnd, setTrimEnd] = useState(0);
  const [cues, setCues] = useState<Cue[]>([]);
  const [title, setTitle] = useState("");
  const [hook, setHook] = useState("");
  const [description, setDescription] = useState("");
  const [hashtags, setHashtags] = useState("");
  const [captionStyle, setCaptionStyle] = useState("bold");
  const [cropMode, setCropMode] = useState("center");

  const applyClip = useCallback((value: Clip, force = false) => {
    setClip(value);
    if (force) {
      setTrimStart(value.start);
      setTrimEnd(value.end);
      setCues(value.cues || []);
      setTitle(value.title || "");
      setHook(value.hook || "");
      setDescription(value.description || "");
      setHashtags((value.hashtags || []).join(" "));
      setCaptionStyle(value.caption_style || "bold");
      setCropMode(value.crop_mode || "center");
    }
  }, []);

  const refresh = useCallback(async () => {
    if (!id) return;
    try {
      const value = await api.clip(id);
      applyClip(value, !initialized);
      setInitialized(true);
      if (!project) {
        const projectValue = await api.project(value.project_id).catch(() => null);
        if (projectValue) setProject(projectValue);
      }
      setError(null);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Clip niet gevonden.");
    } finally {
      setLoading(false);
    }
  }, [id, initialized, project, applyClip]);

  useEffect(() => {
    refresh();
    const timer = setInterval(() => {
      api
        .clip(id)
        .then((value) => {
          if (value.status !== clip?.status || value.captions_burned !== clip?.captions_burned) {
            applyClip(value);
          }
        })
        .catch(() => undefined);
    }, 2500);
    return () => clearInterval(timer);
  }, [id, clip?.status, clip?.captions_burned, refresh, applyClip]);

  const maxTrim = project?.duration || Math.max(trimEnd, clip?.end || 60);

  function changeStart(value: number) {
    const next = Math.max(0, Math.min(value, trimEnd - 0.5));
    setTrimStart(Number(next.toFixed(1)));
    setSaved(false);
  }

  function changeEnd(value: number) {
    const next = Math.min(maxTrim, Math.max(value, trimStart + 0.5));
    setTrimEnd(Number(next.toFixed(1)));
    setSaved(false);
  }

  function updateCue(index: number, patch: Partial<Cue>) {
    setCues((current) =>
      current.map((cue, cueIndex) => (cueIndex === index ? { ...cue, ...patch } : cue)),
    );
    setSaved(false);
  }

  function addCue() {
    const duration = Math.max(1, trimEnd - trimStart);
    const lastEnd = cues.length ? cues[cues.length - 1].end : 0;
    const start = Math.min(Math.max(0, lastEnd + 0.1), Math.max(0, duration - 1));
    setCues((current) => [
      ...current,
      { start: Number(start.toFixed(1)), end: Number((start + 1.6).toFixed(1)), text: "Nieuwe ondertitel" },
    ]);
    setSaved(false);
  }

  function removeCue(index: number) {
    setCues((current) => current.filter((_, cueIndex) => cueIndex !== index));
    setSaved(false);
  }

  async function save(rerender: boolean) {
    if (!clip) return;
    if (trimEnd <= trimStart + 0.4) {
      setError("De eindtijd moet minstens 0,5 seconde na de begintijd liggen.");
      return;
    }
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      const updated = await api.updateClip(clip.id, {
        start: trimStart,
        end: trimEnd,
        title,
        hook,
        description,
        hashtags,
        caption_style: captionStyle,
        crop_mode: cropMode,
        cues: cues.map((cue) => ({
          start: cue.start,
          end: cue.end,
          text: cue.text,
        })),
      });
      setClip(updated);
      setCues(updated.cues || []);
      if (rerender) {
        const queued = await api.rerenderClip(updated.id);
        setClip(queued);
      }
      setSaved(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Opslaan mislukt.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!clip) return;
    if (!window.confirm("Deze clip definitief verwijderen?")) return;
    setBusy(true);
    try {
      const projectId = clip.project_id;
      await api.deleteClip(clip.id);
      router.push(projectHref(projectId));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Verwijderen mislukt.");
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="card flex items-center justify-center gap-2 py-16 text-xs text-muted">
        <Spinner /> Clip laden…
      </div>
    );
  }

  if (error && !clip) {
    return (
      <div className="space-y-4">
        <BackLink href="/">Terug naar studio</BackLink>
        <Banner tone="error" title="Clip niet beschikbaar">
          {error}
        </Banner>
      </div>
    );
  }

  if (!clip) return null;

  const ready = clip.status === "ready";
  const rendering = clip.status === "rendering" || clip.status === "pending";
  const duration = Math.max(0.5, trimEnd - trimStart);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <BackLink href={projectHref(clip.project_id)}>Terug naar project</BackLink>
        <div className="flex flex-wrap items-center gap-1.5">
          <span className={`chip ${scoreTone(clip.score)}`}>{Math.round(clip.score)}/100</span>
          <StatusBadge status={clip.status} />
          {clip.captions_burned ? (
            <span className="chip border-emerald-400/25 bg-emerald-400/10 text-emerald-200">
              ondertitels ingebrand
            </span>
          ) : null}
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-[380px_1fr] lg:items-start">
        <div className="space-y-3">
          <div className="relative mx-auto aspect-[9/16] w-full max-w-[380px] overflow-hidden rounded-2xl border border-white/10 bg-ink shadow-glow">
            {ready && clip.video_url ? (
              <video
                key={clip.video_url}
                src={mediaUrl(clip.video_url) || undefined}
                poster={mediaUrl(clip.thumbnail_url) || undefined}
                controls
                playsInline
                className="h-full w-full object-contain"
              />
            ) : (
              <div className="relative flex h-full w-full flex-col items-center justify-center gap-3 bg-gradient-to-br from-accent/10 via-panel to-accent-blue/10 px-6 text-center">
                {clip.thumbnail_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={mediaUrl(clip.thumbnail_url) || undefined}
                    alt=""
                    className="absolute inset-0 h-full w-full object-cover opacity-30"
                  />
                ) : null}
                <span className="relative flex h-12 w-12 items-center justify-center rounded-full bg-ink/70 text-white">
                  {rendering ? <Spinner className="h-5 w-5" /> : <Play />}
                </span>
                <p className="relative text-xs text-slate-200">
                  {rendering
                    ? "Deze clip wordt gerenderd…"
                    : clip.status === "failed"
                      ? "Renderen mislukt — probeer opnieuw."
                      : "Nog geen preview beschikbaar."}
                </p>
              </div>
            )}
            <span className="pointer-events-none absolute left-2 top-2 rounded-md bg-ink/70 px-1.5 py-0.5 text-[10px] font-medium text-slate-200">
              1080×1920 · 9:16
            </span>
          </div>

          <div className="card space-y-3 p-4">
            <div className="flex items-center justify-between text-[11px] text-muted">
              <span>Clip {formatClock(trimStart)}–{formatClock(trimEnd)}</span>
              <span>{duration.toFixed(1)} sec</span>
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between">
                <span className="label">Begintijd</span>
                <span className="text-[11px] font-medium text-accent">{formatClock(trimStart)}</span>
              </div>
              <input
                type="range"
                min={0}
                max={maxTrim}
                step={0.1}
                value={trimStart}
                onChange={(event) => changeStart(Number(event.target.value))}
                className="range"
              />
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between">
                <span className="label">Eindtijd</span>
                <span className="text-[11px] font-medium text-accent">{formatClock(trimEnd)}</span>
              </div>
              <input
                type="range"
                min={0}
                max={maxTrim}
                step={0.1}
                value={trimEnd}
                onChange={(event) => changeEnd(Number(event.target.value))}
                className="range"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <label className="flex flex-col gap-1">
                <span className="label">Start (sec)</span>
                <input
                  type="number"
                  min={0}
                  step={0.1}
                  value={trimStart}
                  onChange={(event) => changeStart(Number(event.target.value))}
                  className="input py-2"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="label">Einde (sec)</span>
                <input
                  type="number"
                  min={0}
                  step={0.1}
                  value={trimEnd}
                  onChange={(event) => changeEnd(Number(event.target.value))}
                  className="input py-2"
                />
              </label>
            </div>
          </div>

          <div className="card space-y-3 p-4">
            <span className="label">Uitsnede</span>
            <div className="grid grid-cols-3 gap-1.5">
              {Object.entries(CROP_MODE_LABELS).map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => {
                    setCropMode(value);
                    setSaved(false);
                  }}
                  className={`rounded-lg border px-2 py-2 text-[11px] font-medium transition ${
                    cropMode === value
                      ? "border-accent/50 bg-accent/15 text-white"
                      : "border-white/10 bg-white/[0.02] text-muted hover:text-white"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <p className="text-[11px] leading-relaxed text-muted">
              Zonder visionmodel is reframing middelgericht. Kies links of rechts als het
              onderwerp uit het midden staat.
            </p>
          </div>
        </div>

        <div className="space-y-4">
          {clip.error ? (
            <Banner tone="error" title="Clipfout">
              {clip.error}
            </Banner>
          ) : null}
          {error ? (
            <Banner tone="error" title="Er ging iets mis">
              {error}
            </Banner>
          ) : null}
          {saved ? (
            <Banner tone="success" title="Opgeslagen">
              Je wijzigingen zijn opgeslagen.
            </Banner>
          ) : null}
          {!project?.has_transcript ? (
            <Banner tone="info" title="Geen transcript">
              Deze clip heeft geen ondertitels omdat er geen transcript is. Zet
              OPENAI_API_KEY in .env en genereer het project opnieuw voor automatische
              ondertitels. Je kunt hieronder wel handmatige cues toevoegen.
            </Banner>
          ) : null}

          <section className="card space-y-3 p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Titel &amp; publicatie</h2>
              <button
                type="button"
                onClick={() => {
                  const text = [title, description, hashtags].filter(Boolean).join("\n\n");
                  if (text) {
                    navigator.clipboard?.writeText(text).catch(() => undefined);
                  }
                }}
                className="text-[11px] font-medium text-accent hover:text-white"
              >
                Kopieer alles
              </button>
            </div>

            <label className="flex flex-col gap-1.5">
              <span className="label">Titel</span>
              <input
                value={title}
                onChange={(event) => {
                  setTitle(event.target.value);
                  setSaved(false);
                }}
                className="input"
                placeholder="Pakkende titel"
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <span className="label">Hook</span>
              <input
                value={hook}
                onChange={(event) => {
                  setHook(event.target.value);
                  setSaved(false);
                }}
                className="input"
                placeholder="Eerste zin die kijkers vasthoudt"
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <span className="label">Beschrijving</span>
              <textarea
                value={description}
                onChange={(event) => {
                  setDescription(event.target.value);
                  setSaved(false);
                }}
                rows={3}
                className="input resize-y"
                placeholder="Korte beschrijving"
              />
            </label>

            <label className="flex flex-col gap-1.5">
              <span className="label">Hashtags</span>
              <input
                value={hashtags}
                onChange={(event) => {
                  setHashtags(event.target.value);
                  setSaved(false);
                }}
                className="input"
                placeholder="#shorts #viral #fyp"
              />
            </label>
          </section>

          <section className="card space-y-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-white">Ondertitels</h2>
                <p className="text-[11px] text-muted">
                  {cues.length} cues · tijden zijn relatief aan de clip
                </p>
              </div>
              <div className="flex items-center gap-2">
                <select
                  value={captionStyle}
                  onChange={(event) => {
                    setCaptionStyle(event.target.value);
                    setSaved(false);
                  }}
                  className="select w-auto py-2 text-xs"
                >
                  {Object.entries(CAPTION_STYLE_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
                <button type="button" onClick={addCue} className="btn-ghost !py-2 text-xs">
                  + cue
                </button>
              </div>
            </div>

            <div className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
              {cues.length ? (
                cues.map((cue, index) => (
                  <div
                    key={`${index}-${cue.start}`}
                    className="grid grid-cols-[64px_64px_1fr_24px] items-center gap-1.5"
                  >
                    <input
                      type="number"
                      min={0}
                      step={0.1}
                      value={cue.start}
                      onChange={(event) =>
                        updateCue(index, { start: Number(event.target.value) })
                      }
                      className="input px-2 py-1.5 text-[11px]"
                      aria-label="Cue start"
                    />
                    <input
                      type="number"
                      min={0}
                      step={0.1}
                      value={cue.end}
                      onChange={(event) => updateCue(index, { end: Number(event.target.value) })}
                      className="input px-2 py-1.5 text-[11px]"
                      aria-label="Cue einde"
                    />
                    <input
                      value={cue.text}
                      onChange={(event) => updateCue(index, { text: event.target.value })}
                      className="input px-2 py-1.5 text-[11px]"
                      aria-label="Cue tekst"
                    />
                    <button
                      type="button"
                      onClick={() => removeCue(index)}
                      className="flex h-7 w-6 items-center justify-center rounded-md text-muted transition hover:bg-rose-500/10 hover:text-rose-300"
                      aria-label="Cue verwijderen"
                    >
                      ×
                    </button>
                  </div>
                ))
              ) : (
                <p className="rounded-xl border border-dashed border-white/10 px-3 py-4 text-center text-[11px] text-muted">
                  Nog geen ondertitels. Voeg cues toe of genereer opnieuw met transcriptie.
                </p>
              )}
            </div>
          </section>

          <section className="card flex flex-wrap items-center gap-2 p-4">
            <button
              onClick={() => save(false)}
              disabled={busy}
              className="btn-ghost !py-2.5 text-xs"
            >
              {busy ? <Spinner className="h-3.5 w-3.5" /> : null} Wijzigingen opslaan
            </button>
            <button
              onClick={() => save(true)}
              disabled={busy}
              className="btn-primary !py-2.5 text-xs"
            >
              <Refresh className="h-3.5 w-3.5" /> Opslaan &amp; opnieuw renderen
            </button>
            {ready ? (
              <a href={apiUrl(`/clips/${clip.id}/download`)} className="btn-ghost !py-2.5 text-xs">
                <Download className="h-3.5 w-3.5" /> Download MP4
              </a>
            ) : null}
            {clip.srt_url ? (
              <a href={apiUrl(`/clips/${clip.id}/subtitles`)} className="btn-ghost !py-2.5 text-xs">
                Download SRT
              </a>
            ) : null}
            <button onClick={remove} disabled={busy} className="btn-danger !py-2.5 text-xs">
              <Trash className="h-3.5 w-3.5" /> Verwijder clip
            </button>
            <p className="w-full text-[11px] text-muted">
              Het aanpassen van begin/eind herberekent de ondertitels uit het transcript.
              Daarna moet de clip opnieuw worden gerenderd.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
