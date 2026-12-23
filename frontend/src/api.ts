import type { AuditResponse, RiskAssessment, SensorHealthItem, SessionUser, SiteInfo } from "./types";

const BASE = "";

async function request<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { ...(init?.headers as Record<string, string>) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (init?.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      msg = data.detail || msg;
    } catch { /* ignore */ }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getDevTotp: (username: string) =>
    request<{ username: string; dev_only_totp: string }>(`/api/v1/auth/dev-totp/${encodeURIComponent(username)}`),
  login: (username: string, password: string, totp_code: string) =>
    request<{ access_token: string; expires_at_utc: string; username: string; role: SessionUser["role"] }>(
      "/api/v1/auth/login",
      undefined,
      { method: "POST", body: JSON.stringify({ username, password, totp_code }) }
    ),
  logout: (token: string) => request<{ status: string }>("/api/v1/auth/logout", token, { method: "POST" }),
  listAlerts: (token: string, params: { site_id?: string; site_type?: string; risk_band?: string }) => {
    const qs = new URLSearchParams();
    if (params.site_id) qs.set("site_id", params.site_id);
    if (params.site_type) qs.set("site_type", params.site_type);
    if (params.risk_band) qs.set("risk_band", params.risk_band);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<RiskAssessment[]>(`/api/v1/alerts${suffix}`, token);
  },
  getAlert: (token: string, passId: string) =>
    request<RiskAssessment>(`/api/v1/alerts/${encodeURIComponent(passId)}`, token),
  decideAlert: (token: string, passId: string, body: { decision?: string; note?: string }) =>
    request<RiskAssessment>(`/api/v1/alerts/${encodeURIComponent(passId)}/decision`, token, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listSites: (token: string) => request<SiteInfo[]>("/api/v1/sites", token),
  sensorHealth: (token: string) => request<SensorHealthItem[]>("/api/v1/sensors/health", token),
  getAudit: (token: string) => request<AuditResponse>("/api/v1/audit", token),
  getAdminConfig: (token: string) => request<Record<string, unknown>>("/api/v1/admin/config", token),
  updateRiskRules: (token: string, rules: Record<string, unknown>) =>
    request<{ status: string }>("/api/v1/admin/config/risk-rules", token, {
      method: "PUT",
      body: JSON.stringify(rules),
    }),
};
