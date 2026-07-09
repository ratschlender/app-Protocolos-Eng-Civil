import { storage } from "@/src/utils/storage";

const BASE = process.env.EXPO_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export type ApiOptions = {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: any;
  auth?: boolean;
  isForm?: boolean;
};

type DemoState = {
  checklists: any[];
  photos: any[];
  inspections: any[];
  quality: any[];
  epis: any[];
  rdos: any[];
  nonconformities: any[];
  messages: any[];
};

const demoState: DemoState = {
  checklists: [
    {
      id: "check-1",
      obra_id: "obra-demo",
      service_type: "alvenaria",
      status: "em_andamento",
      items: [
        { id: "item-1", title: "Prumo", status: "ok", note: "Conforme" },
        { id: "item-2", title: "Nível", status: "pendente", note: "" },
      ],
      created_at: new Date().toISOString(),
    },
  ],
  photos: [
    {
      id: "photo-1",
      obra_id: "obra-demo",
      note: "Foto demo",
      analysis: { tags: ["estrutura"], summary: "Visão geral do canteiro" },
      created_at: new Date().toISOString(),
    },
  ],
  inspections: [
    {
      id: "insp-1",
      obra_id: "obra-demo",
      location: "Pavimento 2",
      analysis: { issues: [], summary: "Sem pendências" },
      created_at: new Date().toISOString(),
    },
  ],
  quality: [
    {
      id: "quality-1",
      obra_id: "obra-demo",
      type: "FVS",
      service: "Alvenaria",
      location: "Pav 2",
      result: "aprovado",
      notes: "Demo local",
      created_at: new Date().toISOString(),
    },
  ],
  epis: [
    {
      id: "epi-1",
      obra_id: "obra-demo",
      worker_name: "Ana",
      epi_type: "Capacete",
      expiry_date: "2030-01-01",
      created_at: new Date().toISOString(),
    },
  ],
  rdos: [
    {
      id: "rdo-1",
      obra_id: "obra-demo",
      text: "Relatório demo local",
      voice_transcript: "Transcrição demo local",
      weather: "ensolarado",
      workers_count: 8,
      created_at: new Date().toISOString(),
    },
  ],
  nonconformities: [
    {
      id: "nc-1",
      obra_id: "obra-demo",
      title: "Exemplo de não conformidade",
      severity: "media",
      status: "aberta",
      created_at: new Date().toISOString(),
    },
  ],
  messages: [],
};

export function buildOfflineUser(email: string, password: string, role = "engenheiro", name = "Usuário Demo") {
  return {
    id: "offline-user",
    name: name || "Usuário Demo",
    email: email || "demo@local",
    role,
    obra_id: "obra-demo",
    created_at: new Date().toISOString(),
    password_hint: password || "demo",
  };
}

export async function getRequireCredentials(): Promise<boolean> {
  const value = await storage.getItem<boolean>("require-credentials", false);
  return Boolean(value);
}

export async function setRequireCredentials(value: boolean) {
  await storage.setItem("require-credentials", value);
}

function buildDashboard() {
  return {
    obra: {
      id: "obra-demo",
      name: "Residencial Vila Nova",
      address: "Modo demo local",
      progress: 62,
    },
    kpis: {
      progress: 62,
      nc_open: 1,
      nc_total: 1,
      nc_critical: 0,
      checklists_done: 1,
      checklists_total: 1,
      inspections: 1,
      photos: 1,
      rdos: 1,
      epis: 1,
      epi_alerts: 0,
      quality_ok: 1,
      quality_total: 1,
      quality_rate: 100,
    },
  };
}

async function handleOfflineApi(path: string, opts: ApiOptions = {}) {
  if (path === "/seed") {
    return { ok: true, already_seeded: true, obra_id: "obra-demo", demo_login: "qualquer e-mail / senha" };
  }

  if (path === "/auth/login") {
    const body = opts.body || {};
    return { token: "offline-token", user: buildOfflineUser(body.email, body.password, body.role || "engenheiro", body.name || "Usuário Demo") };
  }

  if (path === "/auth/register") {
    const body = opts.body || {};
    return { token: "offline-token", user: buildOfflineUser(body.email, body.password, body.role || "engenheiro", body.name || "Usuário Demo") };
  }

  if (path === "/auth/me") {
    const user = await storage.getItem<string>("auth_user", "");
    if (!user) return {};
    try { return JSON.parse(user); } catch { return {}; }
  }

  if (path === "/dashboard") return buildDashboard();
  if (path === "/alerts") return { items: [] };
  if (path === "/obras") return { items: [{ id: "obra-demo", name: "Residencial Vila Nova", address: "Demo local", progress: 62 }] };
  if (path === "/copilot/chat") {
    const body = opts.body || {};
    return { message: `Resposta demo local para: ${body.message || "mensagem"}`, id: "msg-demo" };
  }
  if (path === "/copilot/history") return { messages: demoState.messages };

  if (path === "/rdo/transcribe") {
    return {
      transcript: "Transcrição demo local. Hoje houve concretagem, clima ensolarado e 8 trabalhadores.",
      structured: {
        text: "Transcrição demo local. Hoje houve concretagem, clima ensolarado e 8 trabalhadores.",
        weather: "ensolarado",
        workers_count: 8,
        activities: ["Concretagem", "Organização do canteiro"],
        summary: "Resumo demo local",
      },
    };
  }

  if (path === "/rdo") {
    const body = opts.body || {};
    const item = { id: `rdo-${Date.now()}`, ...body, created_at: new Date().toISOString() };
    demoState.rdos.unshift(item);
    return item;
  }

  if (path === "/photos") {
    if (opts.method === "POST") {
      const body = opts.body || {};
      const item = { id: `photo-${Date.now()}`, ...body, created_at: new Date().toISOString(), analysis: { tags: ["demo"], summary: "Foto salva offline" } };
      demoState.photos.unshift(item);
      return item;
    }
    return { items: demoState.photos };
  }

  if (path === "/inspections/analyze") {
    const body = opts.body || {};
    const item = { id: `insp-${Date.now()}`, ...body, created_at: new Date().toISOString(), analysis: { issues: [], summary: "Análise demo local" } };
    demoState.inspections.unshift(item);
    return item;
  }

  if (path === "/inspections") return { items: demoState.inspections };

  if (path === "/quality") {
    if (opts.method === "POST") {
      const body = opts.body || {};
      const item = { id: `quality-${Date.now()}`, ...body, created_at: new Date().toISOString() };
      demoState.quality.unshift(item);
      return item;
    }
    return { items: demoState.quality };
  }

  if (path === "/epis") {
    if (opts.method === "POST") {
      const body = opts.body || {};
      const item = { id: `epi-${Date.now()}`, ...body, created_at: new Date().toISOString() };
      demoState.epis.unshift(item);
      return item;
    }
    return { items: demoState.epis };
  }

  if (path === "/nc") {
    if (opts.method === "POST") {
      const body = opts.body || {};
      const item = { id: `nc-${Date.now()}`, ...body, created_at: new Date().toISOString(), status: "aberta" };
      demoState.nonconformities.unshift(item);
      return item;
    }
    return { items: demoState.nonconformities };
  }

  if (path.startsWith("/checklists")) {
    const match = path.match(/^\/checklists\/([^/]+)(?:\/update-item)?$/);
    if (opts.method === "POST" && path === "/checklists/generate") {
      const body = opts.body || {};
      const item = {
        id: `check-${Date.now()}`,
        obra_id: body.obra_id || "obra-demo",
        service_type: body.service_type || "demo",
        status: "em_andamento",
        items: [{ id: `item-${Date.now()}`, title: "Verificação local", status: "pendente", note: "" }],
        created_at: new Date().toISOString(),
      };
      demoState.checklists.unshift(item);
      return item;
    }
    if (opts.method === "POST" && match && path.includes("/update-item")) {
      const body = opts.body || {};
      const checklist = demoState.checklists[0];
      if (checklist) {
        checklist.items = checklist.items.map((it: any) => it.id === body.item_id ? { ...it, status: body.status, note: body.note || "" } : it);
        checklist.status = "em_andamento";
      }
      return checklist || {};
    }
    if (match) {
      const checklist = demoState.checklists.find((item) => item.id === match[1]);
      return checklist || {};
    }
    return { items: demoState.checklists };
  }

  return {};
}

export async function api<T = any>(path: string, opts: ApiOptions = {}): Promise<T> {
  const url = `${BASE}/api${path}`;
  const headers: Record<string, string> = {};
  if (!opts.isForm) headers["Content-Type"] = "application/json";
  if (opts.auth !== false) {
    const token = await storage.secureGet<string>("auth_token", "");
    if (token) headers["Authorization"] = `Bearer ${token}`;
  }

  try {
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
  } catch (error) {
    return handleOfflineApi(path, opts) as T;
  }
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
