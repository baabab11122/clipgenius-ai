export type ProjectStatus =
  | "queued"
  | "downloading"
  | "analyzing"
  | "rendering"
  | "completed"
  | "failed";

export type ClipStatus = "pending" | "rendering" | "ready" | "failed";

export interface Step {
  key: string;
  label: string;
}

export interface Project {
  id: string;
  title: string;
  source_url: string | null;
  source_type: string;
  status: ProjectStatus;
  progress: number;
  stage: string;
  error: string | null;
  warning: string | null;
  duration: number | null;
  width: number | null;
  height: number | null;
  has_audio: boolean;
  language: string;
  detected_language: string | null;
  mode: "ai" | "heuristic";
  target_clips: number;
  edit_style: string;
  caption_style: string;
  accent_color: string;
  normalize_audio: boolean;
  denoise: boolean;
  smart_crop: boolean;
  thumbnail_url: string | null;
  clip_count: number;
  ready_count: number;
  has_transcript?: boolean;
  steps?: Step[];
  created_at: string;
  updated_at: string;
}

export interface Cue {
  start: number;
  end: number;
  text: string;
}

export interface Clip {
  id: string;
  project_id: string;
  rank: number;
  start: number;
  end: number;
  duration: number;
  score: number;
  reason: string;
  title: string;
  hook: string;
  description: string;
  hashtags: string[];
  status: ClipStatus;
  video_url: string | null;
  thumbnail_url: string | null;
  srt_url: string | null;
  error: string | null;
  caption_style: string;
  crop_mode: string;
  captions_burned: boolean;
  subtitle_count: number;
  cues: Cue[];
  created_at: string | null;
}

export interface AppSettings {
  default_clip_count: number;
  edit_style: string;
  caption_style: string;
  accent_color: string;
  language: string;
  normalize_audio: boolean;
  denoise: boolean;
  smart_crop: boolean;
  retention_hours: number;
}

export interface AppConfig {
  app: string;
  ai: {
    ready: boolean;
    transcription: boolean;
    ranking: boolean;
    metadata: boolean;
    provider: string;
    model: string;
    transcription_model: string;
    setup_hint: string | null;
  };
  media: {
    ffmpeg: boolean;
    ffprobe: boolean;
    path: string | null;
    error: string | null;
  };
  captions_supported: boolean;
  features: {
    vision: boolean;
    speaker_tracking: boolean;
    background_music: boolean;
    note: string;
  };
  limits: {
    max_source_seconds: number;
    max_upload_mb: number;
    target_clips: number[];
    retention_hours: number;
  };
  caption_styles: string[];
  edit_styles: string[];
}

export interface Usage {
  projects_total: number;
  projects_completed: number;
  projects_processing: number;
  projects_failed: number;
  clips_total: number;
  clips_ready: number;
  processed_seconds: number;
  storage_bytes: number;
  modes: { ai: number; heuristic: number };
  plan: { name: string; status: string; credits: number | null; note: string };
}
