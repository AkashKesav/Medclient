export type ApiError = { status: number; detail: string };

const TOKEN_KEY = "medchat_token";
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

const FIELD_LABELS: Record<string, string> = {
  password: "Password",
  email: "Email",
  name: "Name",
  role: "Role",
  diagnosis: "Diagnosis",
  content: "Message",
};

/** Turn a FastAPI/Pydantic validation error into a sentence a student can act on. */
function humanizeValidationError(d: any): string {
  const field: string = Array.isArray(d?.loc) ? String(d.loc[d.loc.length - 1]) : "";
  const label = FIELD_LABELS[field] || (field ? field.charAt(0).toUpperCase() + field.slice(1) : "");
  const raw: string = String(d?.msg || "");

  // Pydantic emits "String should have at most 128 characters" with no field context.
  const atMost = raw.match(/at most (\d+) char/i);
  if (atMost) return `${label || "This field"} must be ${atMost[1]} characters or fewer.`;
  const atLeast = raw.match(/at least (\d+) char/i);
  if (atLeast) return `${label || "This field"} must be at least ${atLeast[1]} characters.`;
  if (/valid email/i.test(raw)) return "Enter a valid email address.";
  if (/field required/i.test(raw)) return `${label || "A required field"} is missing.`;

  return label ? `${label}: ${raw}` : raw || "That request was rejected.";
}

async function parseError(res: Response): Promise<ApiError> {
  let detail = `Request failed (${res.status})`;
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") detail = data.detail;
    else if (Array.isArray(data?.detail)) detail = data.detail.map(humanizeValidationError).join(" ");
  } catch {
    // ignore
  }
  return { status: res.status, detail };
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers || {});
  const isForm = typeof FormData !== "undefined" && init.body instanceof FormData;
  const isUrlEncoded = typeof URLSearchParams !== "undefined" && init.body instanceof URLSearchParams;
  if (!headers.has("Content-Type") && init.body && !isForm && !isUrlEncoded) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
  const res = await fetch(url, { ...init, headers });
  if (!res.ok) {
    const err = await parseError(res);
    if (res.status === 401) clearToken();
    throw err;
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export type User = { id: number; email: string; name: string; role: string; created_at: string };
export type LoginResponse = { access_token: string; token_type: string; identity_sync?: string; identity_sync_message?: string | null };
export type RegisterResponse = { user: User; access_token: string; token_type: string; identity_sync?: string; identity_sync_message?: string | null };

export function login(email: string, password: string) {
  const body = new URLSearchParams();
  body.set("username", email);
  body.set("password", password);
  return api<LoginResponse>("/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
}

export function register(payload: { name: string; email: string; password: string; role?: string }) {
  return api<RegisterResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify({ role: "student", ...payload }),
  });
}

export function me() {
  return api<User>("/api/v1/auth/me");
}

export type DashboardSummary = {
  previous_score: null | {
    attempt_id: number; session_id: number; case_id: string; case_title?: string | null;
    total_score: number; diagnosis_score: number; process_score: number; feedback: string; created_at: string;
  };
  stats: { attempts_count: number; average_score: number; best_score: number; scored_attempts_count?: number };
  recent_attempts: Array<any>;
};

export function getDashboardSummary() {
  return api<DashboardSummary>("/api/v1/dashboard/summary");
}

export function listSessions() {
  return api<any[]>("/api/v1/chat/sessions");
}
export function getSession(id: number) {
  return api<any>(`/api/v1/chat/sessions/${id}`);
}
export function createRandomSession() {
  return api<any>("/api/v1/chat/sessions/random", { method: "POST" });
}
export function sendSessionMessage(sessionId: number, content: string) {
  return api<{ user_message: any; assistant_message: any; degraded?: boolean; degraded_reason?: string | null }>(
    `/api/v1/chat/sessions/${sessionId}/messages`,
    { method: "POST", body: JSON.stringify({ content }) }
  );
}
export function submitDiagnosis(sessionId: number, diagnosis: string) {
  return api<any>(`/api/v1/chat/sessions/${sessionId}/diagnosis`, { method: "POST", body: JSON.stringify({ diagnosis }) });
}
export function getLeaderboard() {
  return api<any[]>("/api/v1/leaderboard");
}
export function getPatterns() {
  return api<any>("/api/v1/analytics/patterns");
}

export function getCase(caseId: string) {
  return api<any>(`/api/v1/cases/${encodeURIComponent(caseId)}`);
}
