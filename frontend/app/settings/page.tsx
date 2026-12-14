"use client";

import { useEffect, useState } from "react";
import { Alert, Check, Film } from "@/components/icons";
import { Banner, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import {
  CAPTION_STYLE_LABELS,
  EDIT_STYLE_LABELS,
  LANGUAGE_OPTIONS,
} from "@/lib/format";
import type { AppConfig, AppSettings } from "@/lib/types";

const COUNT_OPTIONS = [5, 10, 15, 20];

export default function SettingsPage() {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([api.settings(), api.config()])
      .then(([settingsValue, configValue]) => {
        setSettings(settingsValue);
        setConfig(configValue);
      })
      .catch((caught) => {
        setError(caught instanceof ApiError ? caught.message : "Instellingen niet bereikbaar.");
      });
  }, []);

  function update<K extends keyof AppSettings>(key: K, value: AppSettings[K]) {
    setSettings((current) => (current ? { ...current, [key]: value } : current));
    setSaved(false);
  }

  async function save() {
    if (!settings) return;
    setBusy(true);
    setError(null);
    setSaved(false);
    try {
      const updated = await api.updateSettings(settings);
      setSettings(updated);
      setSaved(true);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Opslaan mislukt.");
    } finally {
      setBusy(false);
    }
  }

  if (!settings) {
    return (
      <div className="card flex items-center justify-center gap-2 py-16 text-xs text-muted">
        {error ? (
          <span className="text-rose-300">{error}</span>
        ) : (
          <>
            <Spinner /> Instellingen laden…
          </>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Instellingen</h1>
        <p className="mt-1 text-sm text-muted">
          Standaardwaarden voor nieuwe projecten, AI-configuratie en opslagbeleid.
        </p>
      </div>

      {error ? (
        <Banner tone="error" title="Er ging iets mis">
          {error}
        </Banner>
      ) : null}
      {saved ? (
        <Banner tone="success" title="Opgeslagen">
          De standaardwaarden gelden voor nieuwe projecten.
        </Banner>
      ) : null}

      <section className="card space-y-4 p-5">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-white">Standaardwaarden</h2>
            <p className="text-[11px] text-muted">Voor nieuwe links en uploads.</p>
          </div>
          <button onClick={save} disabled={busy} className="btn-primary !py-2 text-xs">
            {busy ? <Spinner className="h-3.5 w-3.5" /> : <Check className="h-3.5 w-3.5" />}
            Opslaan
          </button>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex flex-col gap-1.5">
            <span className="label">Aantal clips</span>
            <select
              value={settings.default_clip_count}
              onChange={(event) => update("default_clip_count", Number(event.target.value))}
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
              value={settings.edit_style}
              onChange={(event) => update("edit_style", event.target.value)}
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
              value={settings.caption_style}
              onChange={(event) => update("caption_style", event.target.value)}
              className="select"
            >
              {Object.entries(CAPTION_STYLE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="label">Accentkleur</span>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={settings.accent_color}
                onChange={(event) => update("accent_color", event.target.value.toUpperCase())}
                className="h-10 w-12 cursor-pointer rounded-lg border border-white/10 bg-ink p-1"
              />
              <input
                value={settings.accent_color}
                onChange={(event) => update("accent_color", event.target.value)}
                className="input"
                maxLength={7}
              />
            </div>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="label">Taal</span>
            <select
              value={settings.language}
              onChange={(event) => update("language", event.target.value)}
              className="select"
            >
              {LANGUAGE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-1.5">
            <span className="label">Bewaartermijn (uren)</span>
            <input
              type="number"
              min={1}
              max={720}
              value={settings.retention_hours}
              onChange={(event) => update("retention_hours", Number(event.target.value))}
              className="input"
            />
            <span className="text-[10px] text-muted">
              Voltooide en mislukte projecten worden na deze periode opgeruimd.
            </span>
          </label>
        </div>

        <div className="grid gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 sm:grid-cols-3">
          <Toggle
            checked={settings.normalize_audio}
            onChange={(value) => update("normalize_audio", value)}
            label="Volume normaliseren"
          />
          <Toggle
            checked={settings.denoise}
            onChange={(value) => update("denoise", value)}
            label="Ruis verminderen"
          />
          <Toggle
            checked={settings.smart_crop}
            onChange={(value) => update("smart_crop", value)}
            label="Slimme 9:16 reframe"
          />
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="card space-y-3 p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-white">AI-provider</h2>
            {config?.ai.ready ? (
              <span className="chip border-emerald-400/30 bg-emerald-400/10 text-emerald-200">
                geconfigureerd
              </span>
            ) : (
              <span className="chip border-amber-400/30 bg-amber-400/10 text-amber-200">
                niet geconfigureerd
              </span>
            )}
          </div>
          <div className="space-y-1.5 text-[12px] text-muted">
            <p>
              Provider: <span className="text-slate-200">{config?.ai.provider ?? "OpenAI"}</span>
            </p>
            <p>
              Ranking/model: <span className="text-slate-200">{config?.ai.model ?? "–"}</span>
            </p>
            <p>
              Transcriptie:{" "}
              <span className="text-slate-200">{config?.ai.transcription_model ?? "–"}</span>
            </p>
          </div>
          <div className="rounded-xl border border-white/[0.06] bg-ink/60 p-3">
            <p className="text-[11px] font-medium text-slate-300">Zet in .env (server-side):</p>
            <pre className="mt-2 overflow-x-auto text-[11px] leading-relaxed text-slate-400">
{`OPENAI_API_KEY=...
OPENAI_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
TRANSCRIPTION_MODEL=whisper-1`}
            </pre>
          </div>
          <p className="text-[11px] leading-relaxed text-muted">
            Zonder sleutel blijft de app werken in heuristische modus: echte analyse van audio,
            stiltes en beeldwisselingen, zonder transcriptie of AI-metadata. Er wordt nooit
            een nepresultaat getoond.
          </p>
        </div>

        <div className="card space-y-3 p-5">
          <h2 className="text-sm font-semibold text-white">Media &amp; limieten</h2>
          <div className="flex items-center gap-2 text-[12px]">
            {config?.media.ffmpeg ? (
              <>
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-400/15 text-emerald-300">
                  <Check className="h-3.5 w-3.5" />
                </span>
                FFmpeg en FFprobe gevonden
              </>
            ) : (
              <>
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-rose-400/15 text-rose-300">
                  <Alert className="h-3.5 w-3.5" />
                </span>
                FFmpeg ontbreekt
              </>
            )}
          </div>
          {config?.media.path ? (
            <p className="truncate text-[10px] text-muted">{config.media.path}</p>
          ) : null}
          {config?.media.error ? (
            <p className="text-[11px] text-rose-300">{config.media.error}</p>
          ) : null}
          <div className="space-y-1.5 border-t border-white/[0.06] pt-3 text-[12px] text-muted">
            <p>
              Maximale videoduur:{" "}
              <span className="text-slate-200">
                {config ? Math.round(config.limits.max_source_seconds / 60) : "–"} min
              </span>
            </p>
            <p>
              Maximale upload:{" "}
              <span className="text-slate-200">{config?.limits.max_upload_mb ?? "–"} MB</span>
            </p>
            <p>
              Ingebrande ondertitels:{" "}
              <span className="text-slate-200">
                {config?.captions_supported ? "beschikbaar" : "lettertype ontbreekt"}
              </span>
            </p>
            <p>
              Bewaartermijn:{" "}
              <span className="text-slate-200">{settings.retention_hours} uur</span>
            </p>
          </div>
          <div className="flex items-start gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-[11px] text-muted">
            <Film className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
            <span>
              Export: MP4 · 1080×1920 · H.264/AAC · 9:16. Daarnaast is er een SRT per clip
              wanneer er een transcript is. {config?.features.note}
            </span>
          </div>
        </div>
      </section>

      <section className="card space-y-2 p-5 text-[11px] leading-relaxed text-muted">
        <h2 className="text-sm font-semibold text-white">Rechten en verwerking</h2>
        <p>
          Verwerk alleen video&apos;s waartoe je toegang hebt en die volgens de bronvoorwaarden
          mogen worden verwerkt. De app omzeilt geen DRM of toegangsbeperkingen en ondersteunt
          alleen bronnen die publiek of via een officiële API beschikbaar zijn. Bij een
          geblokkeerde bron krijg je een duidelijke foutmelding.
        </p>
        <p>
          Ontwikkelfase: de app is gratis te testen, er is geen betaalscherm en er worden geen
          credits afgetrokken. Een abonnement kan later worden toegevoegd zonder de basisworkflow
          te blokkeren.
        </p>
      </section>
    </div>
  );
}

function Toggle({
  checked,
  onChange,
  label,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: string;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        className="h-4 w-4 rounded border-white/20 bg-ink accent-accent"
      />
      {label}
    </label>
  );
}
