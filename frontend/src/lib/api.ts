import type {
  AIProviderConfig,
  AIStatus,
  AppConfigResponse,
  BrowseDirsResponse,
  DocContent,
  DocsTreeResponse,
  Project,
  ProjectCreatePayload,
  ProjectEntry,
  QueryResponse,
  StorageResponse,
  SystemProvider,
  SyncStatus,
} from "./types";
import { sessionHeaders } from "./session";

export class ApiError extends Error {
  status: number;
  hubOffline: boolean;
  constructor(status: number, message: string, hubOffline = false) {
    super(message);
    this.status = status;
    this.hubOffline = hubOffline;
  }
}

// FastAPI validation errors arrive as a list of {loc, msg}; show their messages instead of "[object Object]".
export function errorText(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const msgs = detail.map((d) => {
      const field = Array.isArray(d?.loc) ? d.loc[d.loc.length - 1] : "";
      return d?.msg ? (field ? `${field}: ${d.msg}` : String(d.msg)) : "";
    }).filter(Boolean);
    if (msgs.length) return msgs.join("; ");
  }
  return fallback;
}

const API_KEY_STORAGE_KEY = "beacon:apiKey";

export function getApiKey(): string {
  return localStorage.getItem(API_KEY_STORAGE_KEY) ?? "";
}

export function setApiKey(key: string) {
  if (key) localStorage.setItem(API_KEY_STORAGE_KEY, key);
  else localStorage.removeItem(API_KEY_STORAGE_KEY);
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const apiKey = getApiKey();
  const res = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(apiKey ? { "X-API-Key": apiKey } : {}),
      ...sessionHeaders(),
    },
    ...init,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    // Team mode: an expired or rejected session sends the person back to the login screen.
    if (res.status === 401 && sessionHeaders().Authorization) window.dispatchEvent(new Event("beacon:session-expired"));
    if (res.status === 402) window.dispatchEvent(new Event("beacon:license-expired"));
    throw new ApiError(res.status, errorText(body.detail, res.statusText), Boolean(body.hub_offline));
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  listProjects: () => request<Project[]>("/projects"),

  health: (projectId: string) =>
    request<{ status: string; total_chunks_indexados: number }>(`/projects/${projectId}/health`),

  query: (projectId: string, question: string, topK = 5, language = "es", plain = false) =>
    request<QueryResponse>(`/projects/${projectId}/query`, {
      method: "POST",
      body: JSON.stringify({ question, top_k: topK, language, plain }),
    }),

  docsTree: (projectId: string) => request<DocsTreeResponse>(`/projects/${projectId}/docs/tree`),

  doc: (projectId: string, filePath: string) =>
    request<DocContent>(`/projects/${projectId}/docs?file_path=${encodeURIComponent(filePath)}`),

  getConfig: () => request<AppConfigResponse>("/config"),

  updateAIProvider: (cfg: AIProviderConfig) =>
    request<AIProviderConfig>("/config/ai-provider", {
      method: "PUT",
      body: JSON.stringify(cfg),
    }),

  createProject: (payload: ProjectCreatePayload) =>
    request<ProjectEntry>("/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteProject: (projectId: string, purgeData = false) =>
    request<{ status: string }>(`/projects/${projectId}?purge_data=${purgeData}`, {
      method: "DELETE",
    }),

  setAutoWatch: (projectId: string, enabled: boolean) =>
    request<{ id: string; auto_watch: boolean }>(`/projects/${projectId}/auto-watch`, {
      method: "PUT",
      body: JSON.stringify({ enabled }),
    }),

  triggerSync: (projectId: string) =>
    request<{ status: string }>(`/projects/${projectId}/sync`, { method: "POST" }),

  syncStatus: (projectId: string) => request<SyncStatus>(`/projects/${projectId}/sync-status`),

  storage: () => request<StorageResponse>("/system/storage"),

  cleanProject: (projectId: string, what: { clone?: boolean; index?: boolean; docs?: boolean }) =>
    request<{ freed_bytes: number }>(`/projects/${projectId}/clean`, { method: "POST", body: JSON.stringify(what) }),

  aiStatus: () => request<AIStatus>("/system/ai-status"),

  systemProviders: () => request<{ providers: SystemProvider[] }>("/system/providers"),

  availableModels: (host?: string, provider?: string) => {
    const params = new URLSearchParams();
    if (host) params.set("host", host);
    if (provider) params.set("provider", provider);
    const qs = params.toString() ? `?${params}` : "";
    return request<{ models: string[] }>(`/system/available-models${qs}`);
  },

  browseDirs: (path?: string) => {
    const qs = path ? `?path=${encodeURIComponent(path)}` : "";
    return request<BrowseDirsResponse>(`/system/browse-dirs${qs}`);
  },
};
