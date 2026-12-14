"use client";

import { useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import {
  CAPTION_STYLE_LABELS,
  EDIT_STYLE_LABELS,
  LANGUAGE_OPTIONS,
} from "@/lib/format";
import type { AppConfig, AppSettings } from "@/lib/types";
import { Sparkles, Upload } from "./icons";

const COUNT_OPTIONS = [5, 10, 15, 20];

export function LinkForm({
  config,
  defaults,
  onCreated,
}: {
  config: AppConfig | null;
  defaults: AppSettings;
  onCreated: () => void;
}) {
  const [url, setUrl] = useState("");
  const [count, setCount] = useState(defaults.default_clip_count || 10);
  const [editStyle, setEditStyle] = useState(defaults.edit_style || "creator");
  const [captionStyle, setCaptionStyle] = useState(defaults.caption_style || "bold");
  const [language, setLanguage] = useState(defaults.language || "auto");
  const [normalize, setNormalize] = useState(defaults.normalize_audio);
  const [denoise, setDenoise] = useState(defaults.denoise);
  const [smartCrop, setSmartCrop] = useState(defaults.smart_crop);
  const [advanced, setAdvanced] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const cameraRef = useRef<HTMLInputElement>(null);

  const disabled = submitting || uploading;
  const editStyles = config?.edit_styles?.length ? config.edit_styles : Object.keys(EDIT_STYLE_LABELS);
  const captionStyles = config?.caption_styles?.length ? config.caption_styles : Object.keys(CAPTION_STYLE_LABELS);

  async function submitLink(event: React.FormEvent) {
    event.preventDefault();
    if (disabled) return;
    if (!url.trim()) {
      setError("Plak eerst een videolink.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await api.createProject({
        url: url.trim(),
        target_clips: count,
        edit_style: editStyle,
        caption_style: captionStyle,
        language,
        normalize_audio: normalize,
        denoise,
        smart_crop: smartCrop,
      });
      setUrl("");
      onCreated();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Project starten mislukt.");
    } finally {
      setSubmitting(false);
    }
  }

  async function uploadFile(file: File | undefined) {
    if (!file || disabled) return;
    const maxMb = config?.limits.max_upload_mb ?? 2048;
    if (file.size > maxMb * 1024 * 1024) {
      setError(`Dit bestand is groter dan ${maxMb} MB.`);
      return;
    }
    setUploading(true);
    setError(null);
    const form = new FormData();
    form.append("file", file);
    form.append("target_clips", String(count));
    form.append("edit_style", editStyle);
    form.append("caption_style", captionStyle);
    form.append("language", language);
    form.append("normalize_audio", String(normalize));
    form.append("denoise", String(denoise));
    form.append("smart_crop", String(smartCrop));
    try {
      await api.uploadProject(form);
      onCreated();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Uploaden mislukt.");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <form onSubmit={submitLink} className="card p-4 sm:p-5">
      <div className="flex flex-col gap-2.5 sm:flex-row">
        <div className="relative flex-1">
          <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-4 w-4">
              <path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1 1" strokeLinecap="round" />
              <path d="M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1-1" strokeLinecap="round" />
            </svg>
          </span>
          <input
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="Plak een videolink — YouTube, Twitch VOD, of een directe MP4"
            className="input h-12 pl-10 text-sm"
            inputMode="url"
            spellCheck={false}
            aria-label="Videolink"
          />
        </div>
        <button type="submit" disabled={disabled} className="btn-primary h-12 px-5 sm:w-auto">
          {submitting ? (
            <>
              <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-ink/40 border-t-ink" />
              Starten…
            </>
          ) : (
            <>
              <Sparkles /> Generate Clips
            </>
          )}
        </button>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] text-muted">
        <button
          type="button"
          onClick={() => fileRef.current?.click()}
          disabled={disabled}
          className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-white/15 px-2.5 py-1.5 text-[11px] text-slate-300 transition hover:border-accent/50 hover:text-white disabled:opacity-50"
        >
          <Upload className="h-3.5 w-3.5" />
          {uploading ? "Uploaden…" : "Video kiezen"}
        </button>
        <button
          type="button"
          onClick={() => cameraRef.current?.click()}
          disabled={disabled}
          className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-white/15 px-2.5 py-1.5 text-[11px] text-slate-300 transition hover:border-accent/50 hover:text-white disabled:opacity-50"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" className="h-3.5 w-3.5">
            <rect x="3" y="6" width="12" height="12" rx="2" />
            <path d="m15 10 6-3v10l-6-3" strokeLinejoin="round" />
          </svg>
          Opnemen
        </button>
        <input
          ref={fileRef}
          type="file"
          accept="video/*"
          className="hidden"
          onChange={(event) => uploadFile(event.target.files?.[0])}
        />
        <input
          ref={cameraRef}
          type="file"
          accept="video/*"
          capture="environment"
          className="hidden"
          onChange={(event) => uploadFile(event.target.files?.[0])}
        />
        <span>max {config?.limits.max_upload_mb ?? 2048} MB</span>
        <span className="text-white/20">·</span>
        <span>9:16 export · 1080×1920</span>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <Field label="Aantal clips">
          <select
            value={count}
            onChange={(event) => setCount(Number(event.target.value))}
            className="select"
            disabled={disabled}
          >
            {COUNT_OPTIONS.map((value) => (
              <option key={value} value={value}>
                {value} clips
              </option>
            ))}
          </select>
        </Field>
        <Field label="Editstijl">
          <select
            value={editStyle}
            onChange={(event) => setEditStyle(event.target.value)}
            className="select"
            disabled={disabled}
          >
            {editStyles.map((value) => (
              <option key={value} value={value}>
                {EDIT_STYLE_LABELS[value] ?? value}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Ondertitels">
          <select
            value={captionStyle}
            onChange={(event) => setCaptionStyle(event.target.value)}
            className="select"
            disabled={disabled}
          >
            {captionStyles.map((value) => (
              <option key={value} value={value}>
                {CAPTION_STYLE_LABELS[value] ?? value}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Taal">
          <select
            value={language}
            onChange={(event) => setLanguage(event.target.value)}
            className="select"
            disabled={disabled}
          >
            {LANGUAGE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <button
        type="button"
        onClick={() => setAdvanced((value) => !value)}
        className="mt-3 text-[11px] font-medium text-muted transition hover:text-white"
      >
        {advanced ? "Verberg geavanceerde opties" : "Geavanceerde opties"}
      </button>

      {advanced ? (
        <div className="mt-2.5 grid gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 sm:grid-cols-3">
          <Toggle
            checked={normalize}
            onChange={setNormalize}
            label="Volume normaliseren"
            disabled={disabled}
          />
          <Toggle
            checked={denoise}
            onChange={setDenoise}
            label="Ruis verminderen"
            disabled={disabled}
          />
          <Toggle
            checked={smartCrop}
            onChange={setSmartCrop}
            label="Slimme 9:16 reframe"
            disabled={disabled}
          />
        </div>
      ) : null}

      {error ? (
        <p className="mt-3 rounded-xl border border-rose-400/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
          {error}
        </p>
      ) : null}
    </form>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="label">{label}</span>
      {children}
    </label>
  );
}

function Toggle({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        disabled={disabled}
        className="h-4 w-4 rounded border-white/20 bg-ink accent-accent"
      />
      {label}
    </label>
  );
}
