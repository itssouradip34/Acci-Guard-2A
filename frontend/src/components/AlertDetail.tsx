import { useState } from "react";
import { ArrowLeft, CheckCircle2, MessageSquarePlus, XCircle } from "lucide-react";
import type { RiskAssessment } from "../types";
import { StatusBadge } from "./StatusBadge";
import { WheelDiagram } from "./WheelDiagram";

interface Props {
  alert: RiskAssessment;
  onBack: () => void;
  onDecision: (decision?: "confirmed" | "dismissed", note?: string) => Promise<void>;
}

export function AlertDetail({ alert, onBack, onDecision }: Props) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const act = async (decision?: "confirmed" | "dismissed") => {
    setBusy(true);
    try {
      await onDecision(decision, note.trim() || undefined);
      setNote("");
    } finally {
      setBusy(false);
    }
  };

  const otherModules = [
    alert.load_rating,
    alert.visual_rating,
    alert.smoke_rating,
    alert.records_rating,
    alert.acoustic_rating,
  ];

  return (
    <div>
      <button type="button" className="btn" onClick={onBack} style={{ marginBottom: 12 }}>
        <ArrowLeft size={14} aria-hidden="true" />
        Back to Alert Queue
      </button>

      {alert.sensor_faults.length > 0 && (
        <div className="alert-bar" role="alert">
          SENSOR FAULT: {alert.sensor_faults.join(" | ")} — Result marked Incomplete; do not treat as clear.
        </div>
      )}

      {alert.severe_override_reasons.length > 0 && (
        <div className="alert-bar" role="alert">
          SEVERE FINDING OVERRIDE (forces HIGH): {alert.severe_override_reasons.join(" | ")}
        </div>
      )}

      {alert.smoke_rating.rating !== null && (
        <div className="alert-bar" role="alert">Smoke detected: inspect. An officer or emissions test confirms the condition.</div>
      )}

      <div className="grid-2">
        {([["Body Condition", alert.visual_rating], ["Engine Noise", alert.acoustic_rating]] as const).map(([name, m]) => (
          <div className="card" key={name}>
            <h3 className="card-title">{name}</h3>
            <strong>{m.rating !== null ? `${m.rating}/100` : "Not checked"}</strong>
            <p style={{ fontSize: 13 }}>{m.explanation}</p>
          </div>
        ))}
      </div>

      <div className="card">
        <div className="card-title">
          <span>Pass {alert.pass_id} — Plate {alert.plate_display || "Unread"} (conf {Math.round(alert.plate_confidence * 100)}%)</span>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <StatusBadge status={alert.risk_band} />
            <StatusBadge status={alert.decision} label={`Decision: ${alert.decision}`} />
            <span className="badge badge-sim">{alert.data_origin}</span>
          </div>
        </div>

        <div className="grid-4" style={{ marginBottom: 12 }}>
          <div className="kpi-box">
            <div className="kpi-label">Vehicle Score</div>
            <div className="kpi-value">{alert.vehicle_score !== null ? `${alert.vehicle_score}/100` : "N/A"}</div>
          </div>
          <div className="kpi-box saffron">
            <div className="kpi-label">Alert Priority (×{alert.site_hazard_factor})</div>
            <div className="kpi-value">{alert.alert_priority !== null ? `${alert.alert_priority}/100` : "N/A"}</div>
          </div>
          <div className="kpi-box green">
            <div className="kpi-label">Coverage (checked)</div>
            <div className="kpi-value">{Math.round(alert.coverage_ratio * 100)}%</div>
          </div>
          <div className="kpi-box">
            <div className="kpi-label">Confidence (avg)</div>
            <div className="kpi-value">{Math.round(alert.overall_confidence * 100)}%</div>
          </div>
        </div>

        <div className="note-box">
          <strong>Recommended human action:</strong> {alert.recommended_action}
          {alert.scenario_label && <div><strong>Scenario:</strong> {alert.scenario_label}</div>}
          {alert.cross_site_trend && (
            <div style={{ marginTop: 4 }}>
              <strong>Cross-site trend:</strong> {alert.cross_site_trend.note}
            </div>
          )}
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">Visible Evidence (SIMULATED)</h3>
          {alert.visible_evidence_url ? (
            <img src={alert.visible_evidence_url} alt={`Visible evidence for ${alert.plate_display}`} className="evidence-img" />
          ) : <p>No image received</p>}
        </div>
        <div className="card">
          <h3 className="card-title">Radiometric Thermal Preview (SIMULATED float32 °C)</h3>
          {alert.thermal_evidence_url ? (
            <img src={alert.thermal_evidence_url} alt={`Thermal evidence for ${alert.plate_display}`} className="evidence-img" />
          ) : <p>No image received</p>}
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">
            <span>Engine Thermal Rating (Separate)</span>
            <StatusBadge status={alert.engine_rating.status} />
          </h3>
          <div className="grid-3" style={{ marginBottom: 8 }}>
            <div className="kpi-box">
              <div className="kpi-label">Rating</div>
              <div className="kpi-value">{alert.engine_rating.rating !== null ? `${alert.engine_rating.rating}/100` : "—"}</div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">Outer Surface</div>
              <div className="kpi-value" style={{ fontSize: 16 }}>
                {alert.engine_rating.measured_temp_c !== null ? `${alert.engine_rating.measured_temp_c}°C` : "Not visible"}
              </div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">Engine Position</div>
              <div className="kpi-value" style={{ fontSize: 16 }}>{alert.engine_rating.engine_position || "—"}</div>
            </div>
          </div>
          <p style={{ margin: "6px 0 0", fontSize: 13 }}>{alert.engine_rating.explanation}</p>
          <p style={{ margin: "4px 0 0", fontSize: 12, color: "#4b5769" }}>
            Confidence: {Math.round(alert.engine_rating.confidence * 100)}% | Baseline: {alert.engine_rating.baseline_status}
          </p>
        </div>

        <div className="card">
          <h3 className="card-title">
            <span>Wheel Thermal Rating (Separate — Worst Wheel)</span>
            <StatusBadge status={alert.wheel_rating.status} />
          </h3>
          <div className="grid-3" style={{ marginBottom: 8 }}>
            <div className="kpi-box saffron">
              <div className="kpi-label">Rating</div>
              <div className="kpi-value">{alert.wheel_rating.rating !== null ? `${alert.wheel_rating.rating}/100` : "—"}</div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">Worst Wheel</div>
              <div className="kpi-value" style={{ fontSize: 16 }}>{alert.wheel_rating.worst_wheel_id || "—"}</div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">Peak Temp</div>
              <div className="kpi-value" style={{ fontSize: 16 }}>
                {alert.wheel_rating.worst_wheel_temp_c !== null ? `${alert.wheel_rating.worst_wheel_temp_c}°C` : "—"}
              </div>
            </div>
          </div>
          <p style={{ margin: "6px 0 0", fontSize: 13 }}>{alert.wheel_rating.explanation}</p>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">Per-Wheel Diagram & Readings (Worst Wheel Never Averaged)</h3>
        <WheelDiagram wheels={alert.wheel_rating.wheels} worstWheelId={alert.wheel_rating.worst_wheel_id} />
        {alert.wheel_rating.wheels.length > 0 && (
          <table className="data-table" style={{ marginTop: 12 }}>
            <thead>
              <tr>
                <th>Wheel</th>
                <th>Hub (°C)</th>
                <th>Brake (°C)</th>
                <th>Tyre (°C)</th>
                <th>Δ Ambient</th>
                <th>L-R Diff</th>
                <th>Robust z</th>
                <th>Status / Flags</th>
              </tr>
            </thead>
            <tbody>
              {alert.wheel_rating.wheels.map((w) => (
                <tr key={w.wheel_id}>
                  <td><strong>{w.wheel_id}</strong></td>
                  <td>{w.hub_temp_c ?? "—"}</td>
                  <td>{w.brake_temp_c ?? "—"}</td>
                  <td>{w.tyre_temp_c ?? "—"}</td>
                  <td>{w.delta_ambient_c !== null ? `${w.delta_ambient_c > 0 ? "+" : ""}${w.delta_ambient_c}` : "—"}</td>
                  <td>{w.lr_diff_c ?? "—"}</td>
                  <td>{w.robust_z_score ?? "—"}</td>
                  <td>
                    <StatusBadge status={w.status} />{" "}
                    <span style={{ fontSize: 11, color: "#4b5769" }}>{w.flags.join(", ")}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 className="card-title">Other Module Ratings</h3>
          <table className="data-table">
            <thead>
              <tr><th>Module</th><th>Rating</th><th>Conf</th><th>Status</th><th>Detail</th></tr>
            </thead>
            <tbody>
              {otherModules.map((m) => (
                <tr key={m.module}>
                  <td><strong>{m.module.replace(/_/g, " ")}</strong></td>
                  <td>{m.rating !== null ? `${m.rating}/100` : "Not checked"}</td>
                  <td>{Math.round(m.confidence * 100)}%</td>
                  <td><StatusBadge status={m.status} /></td>
                  <td style={{ fontSize: 12 }}>{m.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card">
          <h3 className="card-title">Vehicle Record (MOCK — Masked Owner Details)</h3>
          <table className="data-table">
            <tbody>
              <tr><th>Plate / Category</th><td>{alert.vehicle_record.plate} / {alert.vehicle_record.category}</td></tr>
              <tr><th>Make / Model</th><td>{alert.vehicle_record.make_model}</td></tr>
              <tr><th>Permitted GVW</th><td>{alert.vehicle_record.permitted_gvw_kg.toLocaleString()} kg</td></tr>
              <tr><th>Fitness / PUC / Insurance</th><td>
                {alert.vehicle_record.fitness_valid ? "Valid" : "EXPIRED"} /{" "}
                {alert.vehicle_record.puc_valid ? "Valid" : "EXPIRED"} /{" "}
                {alert.vehicle_record.insurance_valid ? "Valid" : "EXPIRED"}
              </td></tr>
              <tr><th>Prior Alerts</th><td>{alert.vehicle_record.prior_alerts_count}</td></tr>
              <tr><th>Owner (Masked)</th><td>{alert.vehicle_record.owner_name_masked} — {alert.vehicle_record.owner_contact_masked}</td></tr>
              <tr><th>Source</th><td>{alert.vehicle_record.source} (SIMULATED)</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">Transparent Score Contributions (Unvalidated Placeholder Weights)</h3>
        <table className="data-table">
          <thead>
            <tr><th>Module</th><th>Rating</th><th>Weight</th><th>Weighted Pts</th><th>Status</th><th>Explanation</th></tr>
          </thead>
          <tbody>
            {alert.contributions.map((c) => (
              <tr key={c.module}>
                <td><strong>{c.module.replace(/_/g, " ")}</strong></td>
                <td>{c.rating !== null ? c.rating : "Not checked"}</td>
                <td>{c.weight.toFixed(2)}</td>
                <td>{c.weighted_points.toFixed(2)}</td>
                <td><StatusBadge status={c.status} /></td>
                <td style={{ fontSize: 12 }}>{c.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3 className="card-title">Officer Review Action (Human-in-the-Loop)</h3>
        <div className="field" style={{ marginBottom: 10 }}>
          <label htmlFor="officer-note">Inspection / review note</label>
          <textarea
            id="officer-note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Record physical inspection observations or reason for referral/dismissal..."
          />
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="btn btn-confirm" disabled={busy} onClick={() => act("confirmed")}>
            <CheckCircle2 size={14} aria-hidden="true" /> Confirm Alert
          </button>
          <button type="button" className="btn btn-dismiss" disabled={busy} onClick={() => act("dismissed")}>
            <XCircle size={14} aria-hidden="true" /> Dismiss Alert
          </button>
          <button type="button" className="btn" disabled={busy || !note.trim()} onClick={() => act(undefined)}>
            <MessageSquarePlus size={14} aria-hidden="true" /> Add Note Only
          </button>
        </div>
        {alert.notes.length > 0 && (
          <div style={{ marginTop: 12 }}>
            <strong style={{ fontSize: 12 }}>Recorded notes:</strong>
            {alert.notes.map((n, i) => (
              <div key={i} className="note-box">
                <strong>{n.actor}</strong> ({n.ts_utc.slice(0, 19).replace("T", " ")} UTC): {n.text}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
