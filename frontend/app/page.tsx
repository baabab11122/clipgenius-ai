"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ClipCard } from "@/components/ClipCard";
import { LinkForm } from "@/components/LinkForm";
import { ProjectCard } from "@/components/ProjectCard";
import { Clock, Film, Sparkles, Upload, Zap } from "@/components/icons";
import {
  Banner,
  EmptyState,
  Spinner,
  Stat,
  StepBar,
} from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { projectHref } from "@/lib/routes";
import { formatBytes, formatMinutes } from "@/lib/format";
import type {
  AppConfig,
  AppSettings,
  Clip,
  Project,
  Usage,
} from "@/lib/types";

const ACTIVE = new Set(["queued", "downloading", "analyzing", "rendering"]);

const FLOW = [
  "Video ophalen",
  "Audio analyseren",
  "Momenten detecteren",
  "Monteren",
  "Exporteren",
];

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [usage, setUsage] = useState<Usage | null>(null);
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [defaults, setDefaults] = useState<AppSettings | null>(null);
  const [latest, setLatest] = useState<Clip[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [list, usageValue] = await Promise.all([api.projects(), api.usage()]);
      setProjects(list);
      setUsage(usageValue);
      setError(null);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Kon projecten niet laden.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    api.config().then(setConfig).catch((caught) => {
      setConfigError(caught instanceof ApiError ? caught.message : "Configuratie niet bereikbaar.");
    });
    api.settings().then(setDefaults).catch(() => undefined);
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [refresh]);

  const completedIds = useMemo(
    () =>
      projects
        .filter((project) => project.status === "completed")
        .slice(0, 4)
        .map((project) => project.id),
    [projects],
  );
  const completedSignature = completedIds.join(",");

  useEffect(() => {
    if (!completedIds.length) {
      setLatest([]);
      return;
    }
    let cancelled = false;
    Promise.all(completedIds.map((id) => api.clips(id).catch(() => [] as Clip[])))
      .then((groups) => {
        if (cancelled) return;
        const flat = groups
          .flat()
          .filter((clip) => clip.status === "ready")
          .sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""));
        setLatest(flat.slice(0, 6));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [completedSignature]);

  const active = projects.filter((project) => ACTIVE.has(project.status));
  const recent = projects.filter((project) => !ACTIVE.has(project.status)).slice(0, 6);

  return (
    <div className="space-y-8">
      <section className="relative">
        <div className="max-w-2xl">
          <span className="chip border-accent/30 bg-accent/10 text-accent">
            <Sparkles className="h-3 w-3" /> AI clipping studio
          </span>
          <h1 className="mt-4 text-3xl font-semibold leading-[1.1] tracking-tight text-white sm:text-[2.6rem]">
            Van één link naar{" "}
            <span className="bg-gradient-to-r from-accent to-accent-blue bg-clip-text text-transparent">
              publicatieklare shorts
            </span>
            .
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted">
            Plak een stream, livestream of lange video. ClipGenius analyseert audio en beeld,
            kiest de sterkste momenten, monteert ze verticaal en brandt de ondertitels erin.
          </p>
        </div>

        <div className="mt-6">
          {defaults ? (
            <LinkForm config={config} defaults={defaults} onCreated={refresh} />
          ) : (
            <div className="card flex h-[8.5rem] items-center justify-center gap-2 text-xs text-muted">
              <Spinner /> Studio laden…
            </div>
          )}
        </div>

        <ol className="mt-4 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-[11px] text-muted">
          {FLOW.map((label, index) => (
            <li key={label} className="flex items-center gap-2">
              <span className="flex h-4 w-4 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] text-[9px] text-slate-300">
                {index + 1}
              </span>
              {label}
              {index < FLOW.length - 1 ? <span className="text-white/15">→</span> : null}
            </li>
          ))}
        </ol>
      </section>

      {error ? (
        <Banner tone="error" title="Backend niet bereikbaar">
          {error}
        </Banner>
      ) : null}
      {configError && !error ? (
        <Banner tone="warning" title="Configuratie onbekend">
          {configError}
        </Banner>
      ) : null}

      {config && !config.media.ffmpeg ? (
        <Banner tone="error" title="FFmpeg ontbreekt">
          {config.media.error ||
            "Installeer FFmpeg en zet FFMPEG_BIN/FFPROBE_BIN in je .env. Zonder FFmpeg kan er niets worden gerenderd."}
        </Banner>
      ) : null}

      {config && !config.ai.ready ? (
        <Banner
          tone="info"
          title="Heuristische modus"
          action={
            <Link href="/settings" className="btn-ghost !px-3 !py-1.5 text-xs">
              Instellingen
            </Link>
          }
        >
          {config.ai.setup_hint} Zonder sleutel gebruikt de app echte audio- en
          beeldanalyse voor de selectie, maar geen transcriptie of AI-metadata.
        </Banner>
      ) : null}

      <section>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat
            label="Clips klaar"
            value={usage ? String(usage.clips_ready) : "–"}
            hint={usage ? `${usage.clips_total} totaal gegenereerd` : "laden…"}
            icon={<Film />}
          />
          <Stat
            label="Video's verwerkt"
            value={usage ? String(usage.projects_completed) : "–"}
            hint={usage ? `${usage.projects_processing} in verwerking` : "laden…"}
            icon={<Sparkles />}
          />
          <Stat
            label="Verwerkte videotijd"
            value={usage ? formatMinutes(usage.processed_seconds) : "–"}
            hint="alleen voltooide projecten"
            icon={<Clock />}
          />
          <Stat
            label="Opslag"
            value={usage ? formatBytes(usage.storage_bytes) : "–"}
            hint="bronnen, clips en ondertitels"
            icon={<Upload />}
          />
        </div>
      </section>

      <section>
        <div className="mb-3 flex items-end justify-between">
          <div>
            <h2 className="text-sm font-semibold text-white">Bezig</h2>
            <p className="text-[11px] text-muted">
              Live voortgang per stap — de pagina ververst automatisch.
            </p>
          </div>
          {active.length ? (
            <span className="chip border-accent/30 bg-accent/10 text-accent">
              {active.length} actief
            </span>
          ) : null}
        </div>

        {loading ? (
          <div className="card flex items-center justify-center gap-2 py-10 text-xs text-muted">
            <Spinner /> Projecten laden…
          </div>
        ) : active.length ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {active.map((project) => (
              <div key={project.id} className="card p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-white">
                      {project.title || "Video ophalen…"}
                    </p>
                    <p className="mt-0.5 text-[11px] text-muted">{project.stage}</p>
                  </div>
                  <span className="shrink-0 text-xs font-semibold text-accent">
                    {project.progress}%
                  </span>
                </div>
                <div className="mt-3">
                  <StepBar progress={project.progress} steps={project.steps} />
                </div>
                <div className="mt-3 flex items-center justify-between text-[10px] text-muted">
                  <span>
                    {project.ready_count}/{project.clip_count || project.target_clips} clips klaar
                  </span>
                  <Link href={projectHref(project.id)} className="text-accent hover:text-white">
                    Details →
                  </Link>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Geen actieve verwerking">
            Plak hierboven een link of upload een video om je eerste clips te genereren.
          </EmptyState>
        )}
      </section>

      <section>
        <div className="mb-3 flex items-end justify-between">
          <div>
            <h2 className="text-sm font-semibold text-white">Recente projecten</h2>
            <p className="text-[11px] text-muted">Klik een project open voor alle clips en opties.</p>
          </div>
          <Link href="/settings" className="text-[11px] text-muted hover:text-white">
            <Zap className="mr-1 inline h-3 w-3" /> standaardinstellingen
          </Link>
        </div>

        {recent.length ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {recent.map((project) => (
              <ProjectCard key={project.id} project={project} />
            ))}
          </div>
        ) : (
          <EmptyState title="Nog geen projecten">
            Zodra een video is verwerkt verschijnt hier een overzicht met duur, status en clips.
          </EmptyState>
        )}
      </section>

      <section>
        <div className="mb-3 flex items-end justify-between">
          <div>
            <h2 className="text-sm font-semibold text-white">Laatste clips</h2>
            <p className="text-[11px] text-muted">9:16 previews met score, ondertitels en download.</p>
          </div>
          {usage ? (
            <span className="text-[11px] text-muted">
              {usage.plan.name} · {usage.plan.status}
            </span>
          ) : null}
        </div>

        {latest.length ? (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
            {latest.map((clip) => (
              <ClipCard key={clip.id} clip={clip} compact />
            ))}
          </div>
        ) : (
          <EmptyState title="Nog geen clips">
            De app toont hier alleen echt gerenderde clips. Er wordt niets nagespeeld of verzonnen.
          </EmptyState>
        )}
      </section>
    </div>
  );
}
