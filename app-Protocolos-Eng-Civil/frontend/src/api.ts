import { storage } from "@/src/utils/storage";

const BASE = process.env.EXPO_PUBLIC_BACKEND_URL;

export type ApiOptions = {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: any;
  auth?: boolean;
  isForm?: boolean;
};

export async function api<T = any>(path: string, opts: ApiOptions = {}): Promise<T> {
  const url = `${BASE}/api${path}`;
  const headers: Record<string, string> = {};
  if (!opts.isForm) headers["Content-Type"] = "application/json";
  if (opts.auth !== false) {
    const token = await storage.secureGet<string>("auth_token", "");
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(url, {
    method: opts.method || "GET",
    headers,
    body: opts.isForm ? opts.body : opts.body ? JSON.stringify(opts.body) : undefined,
  });
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const msg = (data && (data.detail || data.message)) || `Erro ${res.status}`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data as T;
}

export async function saveAuth(token: string, user: any) {
  await storage.secureSet("auth_token", token);
  await storage.setItem("auth_user", JSON.stringify(user));
}

export async function clearAuth() {
  await storage.secureRemove("auth_token");
  await storage.removeItem("auth_user");
}

export async function getStoredUser<T = any>(): Promise<T | null> {
  const raw = await storage.getItem<string>("auth_user", "");
  if (!raw) return null;
  try { return JSON.parse(raw) as T; } catch { return null; }
}
