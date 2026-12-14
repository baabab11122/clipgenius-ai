import type {
  AppConfig,
  AppSettings,
  Clip,
  Project,
  Usage,
} from "./types";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const configuredOrigin = (process.env.NEXT_PUBLIC_API_URL || "").trim().replace(/\/+$/, "");
export const apiOrigin = configuredOrigin;
const apiBase = configuredOrigin ? `${configuredOrigin}/api` : "/api";

/** Volledige URL voor een API-endpoint, ook vanuit een native/statische app. */
export function apiUrl(path: string): string {
  return `${apiBase}${path}`;
}

/** Maak een media-URL absoluut wanneer de studio niet door Next wordt geserveerd. */
export function mediaUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (/^(https?:|data:|blob:)/i.test(path)) return path;
  const suffix = path.startsWith("/") ? path : `/${path}`;
  return configuredOrigin ? `${configuredOrigin}${suffix}` : suffix;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), {
      cache: "no-store",
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...(init?.headers || {}),
      },
    });
  } catch {
    throw new ApiError(
      configuredOrigin
        ? `De server is niet bereikbaar. Controleer ${configuredOrigin}.`
        : "De server is niet bereikbaar. Controleer of de backend draait op poort 8000.",
      0,
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  const text = await response.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? String((payload as { detail: unknown }).detail)
        : `Verzoek mislukt (status ${response.status}).`;
    throw new ApiError(detail, response.status);
  }
  return payload as T;
}

export const api = {
  config: () => request<AppConfig>("/config"),
  usage: () => request<Usage>("/usage"),
  projects: () => request<Project[]>("/projects"),
  project: (id: string) => request<Project>(`/projects/${id}`),
  createProject: (body: {
    url: string;
    target_clips: number;
    edit_style: string;
    caption_style: string;
    language: string;
    normalize_audio: boolean;
    denoise: boolean;
    smart_crop: boolean;
  }) =>
    request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  uploadProject: (form: FormData) =>
    request<Project>("/projects/upload", {
      method: "POST",
      body: form,
    }),
  retryProject: (id: string) =>
    request<Project>(`/projects/${id}/retry`, { method: "POST" }),
  regenerate: (
    id: string,
    body: {
      target_clips?: number;
      edit_style?: string;
      caption_style?: string;
      accent_color?: string;
      normalize_audio?: boolean;
      denoise?: boolean;
      smart_crop?: boolean;
    },
  ) =>
    request<Project>(`/projects/${id}/regenerate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteProject: (id: string) =>
    request<void>(`/projects/${id}`, { method: "DELETE" }),
  clips: (projectId: string) => request<Clip[]>(`/projects/${projectId}/clips`),
  clip: (id: string) => request<Clip>(`/clips/${id}`),
  updateClip: (
    id: string,
    body: {
      start?: number;
      end?: number;
      title?: string;
      hook?: string;
      description?: string;
      hashtags?: string[] | string;
      caption_style?: string;
      crop_mode?: string;
      cues?: { start: number; end: number; text: string }[];
    },
  ) =>
    request<Clip>(`/clips/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  rerenderClip: (id: string) =>
    request<Clip>(`/clips/${id}/rerender`, { method: "POST" }),
  deleteClip: (id: string) => request<void>(`/clips/${id}`, { method: "DELETE" }),
  settings: () => request<AppSettings>("/settings"),
  updateSettings: (body: Partial<AppSettings>) =>
    request<AppSettings>("/settings", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
};
