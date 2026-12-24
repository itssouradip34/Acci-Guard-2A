import { useCallback, useEffect, useState } from "react";
import { Activity, ClipboardList, FileCheck2, MapPin, Settings, ShieldAlert, Video } from "lucide-react";
import { api } from "./api";
import { AlertDetail } from "./components/AlertDetail";
import { SiteMapView } from "./components/SiteMapView";
import { LiveVision } from "./components/LiveVision";
import { StatusBadge } from "./components/StatusBadge";
import { type Lang, t } from "./i18n";
import type { AuditResponse, RiskAssessment, SensorHealthItem, SessionUser, SiteInfo } from "./types";

type Tab = "live" | "queue" | "map" | "sensors" | "audit" | "admin";

export default function App() {
  const [lang, setLang] = useState<Lang>("en");
  const [user, setUser] = useState<SessionUser | null>(null);
  const [tab, setTab] = useState<Tab>("queue");

  // Login state
  const [username, setUsername] = useState("officer_kol_01");
  const [password, setPassword] = useState("AcciOfficer@2026!");
  const [totp, setTotp] = useState("");
  const [devTotpHint, setDevTotpHint] = useState("");
  const [error, setError] = useState("");

  // Data state
  const [alerts, setAlerts] = useState<RiskAssessment[]>([]);
  const [selected, setSelected] = useState<RiskAssessment | null>(null);
  const [filterSite, setFilterSite] = useState("");
  const [filterType, setFilterType] = useState("");
  const [filterRisk, setFilterRisk] = useState("");
  const [sites, setSites] = useState<SiteInfo[]>([]);
  const [sensors, setSensors] = useState<SensorHealthItem[]>([]);
  const [audit, setAudit] = useState<AuditResponse | null>(null);
  const [adminCfg, setAdminCfg] = useState<Record<string, unknown> | null>(null);
  const [rulesDraft, setRulesDraft] = useState("");
  const [saveMsg, setSaveMsg] = useState("");

  const fetchDevTotp = useCallback(async (uname: string) => {
    try {
      const res = await api.getDevTotp(uname);
      setDevTotpHint(res.dev_only_totp);
      setTotp(res.dev_only_totp);
    } catch {
      setDevTotpHint("");
    }
  }, []);

  useEffect(() => {
    if (!user) {
      void fetchDevTotp(username);
    }
  }, [user, username, fetchDevTotp]);

  const loadQueue = useCallback(async () => {
    if (!user) return;
    const data = await api.listAlerts(user.token, {
      site_id: filterSite || undefined,
      site_type: filterType || undefined,
      risk_band: filterRisk || undefined,
    });
    setAlerts(data);
  }, [user, filterSite, filterType, filterRisk]);

  useEffect(() => {
    if (!user) return;
    setError("");
    void (async () => {
      try {
        if (tab === "queue" || tab === "live") await loadQueue();
        else if (tab === "map") setSites(await api.listSites(user.token));
        else if (tab === "sensors") setSensors(await api.sensorHealth(user.token));
        else if (tab === "audit") setAudit(await api.getAudit(user.token));
        else if (tab === "admin") {
          const cfg = await api.getAdminConfig(user.token);
          setAdminCfg(cfg);
          setRulesDraft(JSON.stringify(cfg.risk_rules, null, 2));
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      }
    })();
  }, [user, tab, loadQueue]);

  useEffect(() => {
    if (!user || (tab !== "queue" && tab !== "live")) return;
    const id = window.setInterval(() => { loadQueue().catch(() => setError("Could not refresh the alert list.")); }, 5000);
    return () => window.clearInterval(id);
  }, [user, tab, loadQueue]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const res = await api.login(username, password, totp);
      setUser({ token: res.access_token, username: res.username, role: res.role, expiresAt: res.expires_at_utc });
      setTab("queue");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const handleLogout = async () => {
    if (user) {
      try { await api.logout(user.token); } catch { /* ignore */ }
    }
    setUser(null);
    setSelected(null);
  };

  const openAlert = async (passId: string) => {
    if (!user) return;
    const detail = await api.getAlert(user.token, passId);
    setSelected(detail);
  };

  const handleDecision = async (decision?: "confirmed" | "dismissed", note?: string) => {
    if (!user || !selected) return;
    const updated = await api.decideAlert(user.token, selected.pass_id, { decision, note });
    setSelected(updated);
    await loadQueue();
  };

  const handleSaveRules = async () => {
    if (!user) return;
    setSaveMsg("");
    setError("");
    try {
      const parsed = JSON.parse(rulesDraft) as Record<string, unknown>;
      await api.updateRiskRules(user.token, parsed);
      setSaveMsg("Saved risk_rules.yaml and recorded in tamper-evident audit log.");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  if (!user) {
    return (
      <div>
        <div className="tricolour-rule" aria-hidden="true"><div className="s" /><div className="w" /><div className="g" /></div>
        <main id="main-content" className="login-shell">
          <div className="login-brand">
            <img src="/acci_guard_logo.svg" alt="Acci-GUARD vehicle safety logo" />
            <h1 style={{ margin: "6px 0 2px", fontSize: 18, color: "#0b2c66" }}>KRSIP Officer Portal</h1>
            <p style={{ margin: 0, fontSize: 12, color: "#4b5769" }}>Kolkata Road Safety Intelligence Platform (Prototype)</p>
          </div>
          {error && <div className="alert-bar" role="alert">{error}</div>}
          <form onSubmit={handleLogin}>
            <div className="field" style={{ marginBottom: 10 }}>
              <label htmlFor="u">Officer / Admin Username</label>
              <select id="u" value={username} onChange={(e) => {
                const u = e.target.value;
                setUsername(u);
                if (u === "officer_kol_01") setPassword("AcciOfficer@2026!");
                else if (u === "supervisor_hq") setPassword("AcciSuper@2026!");
                else setPassword("AcciAdmin@2026!");
              }}>
                <option value="admin_sys">admin_sys (Administrator)</option>
                <option value="supervisor_hq">supervisor_hq (Supervisor)</option>
                <option value="officer_kol_01">officer_kol_01 (Officer)</option>
              </select>
            </div>
            <div className="field" style={{ marginBottom: 10 }}>
              <label htmlFor="p">Password</label>
              <input id="p" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </div>
            <div className="field" style={{ marginBottom: 12 }}>
              <label htmlFor="mfa">MFA TOTP Code (6 digits)</label>
              <input id="mfa" type="text" maxLength={6} value={totp} onChange={(e) => setTotp(e.target.value)} required />
            </div>
            <button type="submit" className="btn btn-primary" style={{ width: "100%", justifyContent: "center" }}>
              Sign In (MFA Required)
            </button>
          </form>
          {devTotpHint && (
            <div className="note-box">
              <div>Demo code: <strong>{devTotpHint}</strong></div>
              <div>Simulated data. Do not enter real credentials.</div>
            </div>
          )}
        </main>
      </div>
    );
  }

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <div className="tricolour-rule" aria-hidden="true"><div className="s" /><div className="w" /><div className="g" /></div>
      <header className="app-header">
        <div className="brand">
          <div className="brand-logo-wrap">
            <img src="/acci_guard_logo.svg" alt="Acci-GUARD" className="brand-logo" />
          </div>
          <div>
            <h1 className="brand-title">{t(lang, "appTitle")}</h1>
            <p className="brand-sub">{t(lang, "appSubtitle")}</p>
          </div>
        </div>
        <div className="header-meta">
          <label htmlFor="lang-sel" style={{ position: "absolute", left: -9999 }}>Language</label>
          <select id="lang-sel" value={lang} onChange={(e) => setLang(e.target.value as Lang)} style={{ padding: "4px 6px", fontSize: 12 }}>
            <option value="en">English</option>
            <option value="bn">বাংলা (Ready)</option>
            <option value="hi">हिन्दी (Ready)</option>
          </select>
          <span><strong>{user.username}</strong> ({user.role})</span>
          <button type="button" className="btn-header" onClick={handleLogout}>{t(lang, "logout")}</button>
        </div>
      </header>

      <div className="sim-banner" role="status">
        <span><strong>SIMULATED:</strong> {t(lang, "simBanner")}</span>
        <span className="badge badge-sim">HUMAN REVIEW ONLY</span>
      </div>

      <nav className="nav-bar" aria-label="Primary navigation">
        {[
          { id: "queue", label: t(lang, "navQueue"), Icon: ShieldAlert, show: true },
          { id: "live", label: "Live Vision", Icon: Video, show: true },
          { id: "map", label: t(lang, "navMap"), Icon: MapPin, show: true },
          { id: "sensors", label: t(lang, "navSensors"), Icon: Activity, show: true },
          { id: "audit", label: t(lang, "navAudit"), Icon: FileCheck2, show: user.role !== "officer" },
          { id: "admin", label: t(lang, "navAdmin"), Icon: Settings, show: user.role !== "officer" },
        ].filter((n) => n.show).map(({ id, label, Icon }) => (
          <button
            key={id}
            type="button"
            className={`nav-btn ${tab === id ? "active" : ""}`}
            onClick={() => { setTab(id as Tab); setSelected(null); }}
          >
            <Icon size={15} aria-hidden="true" />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <main id="main-content" className="main-wrap" style={{ flex: 1 }}>
        {error && <div className="alert-bar" role="alert">{error}</div>}
        {saveMsg && <div className="note-box" style={{ marginBottom: 12, borderLeftColor: "#157a3c" }}>{saveMsg}</div>}

        {tab === "queue" && selected && (
          <AlertDetail alert={selected} onBack={() => setSelected(null)} onDecision={handleDecision} />
        )}

        {tab === "queue" && !selected && (
          <div className="card">
            <h2 className="card-title">
              <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <ClipboardList size={16} aria-hidden="true" />
                Screening Alert Queue (Sorted by Priority)
              </span>
              <span className="badge badge-sim">{alerts.length} PASSES (SIMULATED)</span>
            </h2>

            <div className="filter-row">
              <div className="field">
                <label htmlFor="f-site">Site</label>
                <select id="f-site" value={filterSite} onChange={(e) => setFilterSite(e.target.value)}>
                  <option value="">All sites</option>
                  <option value="SITE-BRG-01">SITE-BRG-01 (Bridge)</option>
                  <option value="SITE-CRV-01">SITE-CRV-01 (Sharp curve)</option>
                  <option value="SITE-STR-01">SITE-STR-01 (Straight)</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="f-type">Site Type</label>
                <select id="f-type" value={filterType} onChange={(e) => setFilterType(e.target.value)}>
                  <option value="">All types</option>
                  <option value="bridge">bridge</option>
                  <option value="sharp_curve">sharp_curve</option>
                  <option value="straight">straight</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="f-risk">Risk Band</label>
                <select id="f-risk" value={filterRisk} onChange={(e) => setFilterRisk(e.target.value)}>
                  <option value="">All bands</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                  <option value="incomplete">incomplete</option>
                </select>
              </div>
              <button type="button" className="btn" onClick={() => void loadQueue()}>Refresh</button>
            </div>

            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Pass / Scenario</th>
                    <th>Plate / Class</th>
                    
                    
                    <th>Engine</th>
                    <th>Wheels (Worst)</th>
                    <th>Smoke</th>
                    <th>Load</th>
                    
                    <th>Priority</th>
                    <th>Risk / Decision</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {alerts.map((a) => (
                    <tr key={a.pass_id}>
                      <td>
                        <strong>{a.pass_id}</strong>
                        <div style={{ fontSize: 11 }}>{a.site_id}</div>
                        {a.scenario_label && <div style={{ fontSize: 11, color: "#4b5769" }}>{a.scenario_label}</div>}
                      </td>
                      <td><strong>{a.plate_display || "Unread"}</strong><div style={{ fontSize: 11 }}>{a.vehicle_class}</div></td>
                      <td>
                        {a.engine_rating.rating !== null ? `${a.engine_rating.rating}` : "—"}
                        <div><StatusBadge status={a.engine_rating.status} /></div>
                      </td>
                      <td>
                        {a.wheel_rating.rating !== null ? `${a.wheel_rating.rating}` : "—"}
                        {a.wheel_rating.worst_wheel_id && <span style={{ fontSize: 11 }}> ({a.wheel_rating.worst_wheel_id})</span>}
                        <div><StatusBadge status={a.wheel_rating.status} /></div>
                      </td>
                      <td>{a.smoke_rating.rating !== null ? <strong>Smoke: inspect</strong> : "Not checked"}</td>
                      <td><StatusBadge status={a.load_rating.status} label={a.load_rating.rating !== null ? `${a.load_rating.rating}` : a.load_rating.status} /></td>
                      <td><strong>{a.alert_priority !== null ? a.alert_priority : "—"}</strong></td>
                      <td>
                        <StatusBadge status={a.risk_band} />
                        <div style={{ marginTop: 3 }}><StatusBadge status={a.decision} /></div>
                      </td>
                      <td>
                        <button type="button" className="btn btn-primary" onClick={() => void openAlert(a.pass_id)}>Review</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "live" && <LiveVision token={user.token} latest={[...alerts].sort((a, b) => b.captured_at_utc.localeCompare(a.captured_at_utc))[0]} />}

        {tab === "map" && <SiteMapView sites={sites} token={user.token} />}

        {tab === "sensors" && (
          <div className="card">
            <h2 className="card-title">
              <span>Sensor Health & Device Status</span>
              <span className="badge badge-sim">SIMULATED HEARTBEATS</span>
            </h2>
            <table className="data-table">
              <thead>
                <tr><th>Device ID</th><th>Site</th><th>Role</th><th>Status</th><th>Mode</th><th>Message</th></tr>
              </thead>
              <tbody>
                {sensors.map((s) => (
                  <tr key={s.device_id}>
                    <td><strong>{s.device_id}</strong></td>
                    <td>{s.site_id}</td>
                    <td>{s.role}</td>
                    <td><StatusBadge status={s.status} /></td>
                    <td>{s.monitoring_only ? "Monitoring only" : "Screening"}</td>
                    <td>{s.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "audit" && audit && (
          <div className="card">
            <h2 className="card-title">
              <span>Append-Only Tamper-Evident Audit Log</span>
              <StatusBadge status={audit.integrity_valid ? "ok" : "critical"} label={`${audit.integrity_message} (${audit.checked_entries})`} />
            </h2>
            <table className="data-table">
              <thead>
                <tr><th>ID</th><th>UTC Timestamp</th><th>Actor</th><th>Role</th><th>Action</th><th>Target</th><th>Prev / Entry Hash</th></tr>
              </thead>
              <tbody>
                {audit.entries.map((e) => (
                  <tr key={e.id}>
                    <td>{e.id}</td>
                    <td>{e.ts_utc.slice(0, 19).replace("T", " ")}</td>
                    <td><strong>{e.actor}</strong></td>
                    <td>{e.role}</td>
                    <td>{e.action}</td>
                    <td>{e.target}</td>
                    <td style={{ fontSize: 11, fontFamily: "monospace" }}>{e.prev_hash} → {e.entry_hash}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "admin" && adminCfg && (
          <div className="grid-2">
            <div className="card">
              <h2 className="card-title">Risk Rules (Unvalidated Placeholders — TODO)</h2>
              <div className="field">
                <label htmlFor="rules-json">risk_rules.yaml (JSON editor)</label>
                <textarea
                  id="rules-json"
                  rows={18}
                  style={{ fontFamily: "monospace", fontSize: 12 }}
                  value={rulesDraft}
                  onChange={(e) => setRulesDraft(e.target.value)}
                  readOnly={user.role !== "admin"}
                />
              </div>
              {user.role === "admin" ? (
                <button type="button" className="btn btn-primary" style={{ marginTop: 10 }} onClick={() => void handleSaveRules()}>
                  Save & Audit Config Change
                </button>
              ) : (
                <p style={{ fontSize: 12, color: "#4b5769" }}>View-only for supervisor role. Administrator required to save changes.</p>
              )}
            </div>
            <div className="card">
              <h2 className="card-title">Model Licence & Supply-Chain Status</h2>
              <pre className="config-pre">{JSON.stringify(adminCfg.yolo, null, 2)}</pre>
              <h3 className="card-title" style={{ marginTop: 12 }}>Vehicle Profile Table (Engine Position Overrides)</h3>
              <pre className="config-pre">{JSON.stringify(adminCfg.vehicle_profiles, null, 2)}</pre>
              <h3 className="card-title" style={{ marginTop: 12 }}>Baseline & Retention Config</h3>
              <pre className="config-pre">{JSON.stringify({ baselines: adminCfg.baselines, retention: adminCfg.retention }, null, 2)}</pre>
            </div>
          </div>
        )}
      </main>

      <footer className="app-footer">{t(lang, "footer")}</footer>
    </div>
  );
}
