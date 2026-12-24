import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import type { SiteInfo } from "../types";

type Bridge = { name: string; lat: number; lng: number; speed: number | null; level: "free" | "slow" | "congested"; advised: number; source: string; next_hour: string };
const COLOR = { free: "#157a3c", slow: "#f28c28", congested: "#a32626" };

export function SiteMapView({ sites, token }: { sites: SiteInfo[]; token: string }) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const [rows, setRows] = useState<Bridge[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!box.current) return;
    const m = new maplibregl.Map({
      container: box.current,
      style: {
        version: 8,
        sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, maxzoom: 19, attribution: "© OpenStreetMap contributors" } },
        layers: [{ id: "osm", type: "raster", source: "osm" }],
      },
      center: [88.345, 22.6],
      zoom: 11.3,
    });
    m.addControl(new maplibregl.NavigationControl());
    map.current = m;
    return () => m.remove();
  }, []);

  useEffect(() => {
    const load = () => fetch("/api/v1/traffic", { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((d: Bridge[]) => { setRows(d); setError(""); })
      .catch(() => setError("Traffic data could not be loaded."));
    void load();
    const id = window.setInterval(load, 120000);
    return () => window.clearInterval(id);
  }, [token]);

  useEffect(() => {
    const m = map.current;
    if (!m) return;
    const markers = rows.map((b) => {
      const el = document.createElement("div");
      el.className = "speed-dot";
      el.style.background = COLOR[b.level];
      el.textContent = String(b.advised);
      return new maplibregl.Marker({ element: el }).setLngLat([b.lng, b.lat])
        .setPopup(new maplibregl.Popup({ offset: 18 }).setText(`${b.name}: advised ${b.advised} km/h (${b.level})`)).addTo(m);
    });
    return () => markers.forEach((x) => x.remove());
  }, [rows]);

  return (
    <div className="card">
      <h2 className="card-title">
        <span>West Bengal Bridge Traffic (Kolkata)</span>
        <span className="badge badge-sim">{rows[0]?.source ?? "loading"}</span>
      </h2>
      <p style={{ marginTop: 0, fontSize: 12 }}>Numbers on the dots are advisory speeds in km/h, not legal limits. Officers decide any change.</p>
      {error && <div className="alert-bar">{error}</div>}
      <div ref={box} style={{ height: 500 }} aria-label="Map of Kolkata bridges" />
      <table className="data-table" style={{ marginTop: 12 }}>
        <thead><tr><th>Bridge</th><th>Traffic</th><th>Current speed</th><th>Advised</th><th>Next hour (fixed pattern)</th></tr></thead>
        <tbody>
          {rows.map((b) => (
            <tr key={b.name} style={{ cursor: "pointer" }} onClick={() => map.current?.flyTo({ center: [b.lng, b.lat], zoom: 14.5 })}>
              <td><strong>{b.name}</strong></td>
              <td style={{ color: COLOR[b.level] }}><strong>{b.level}</strong></td>
              <td>{b.speed !== null ? `${b.speed} km/h` : "no live data"}</td>
              <td>{b.advised} km/h</td>
              <td>{b.next_hour}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <table className="data-table" style={{ marginTop: 12 }}>
        <thead><tr><th>Screening site (simulated)</th><th>Alerts (High / Incomplete)</th></tr></thead>
        <tbody>
          {sites.map((s) => (
            <tr key={s.site_id}><td>{s.name}</td><td>{s.alert_count} ({s.high_count} High / {s.incomplete_count} Incomplete)</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
