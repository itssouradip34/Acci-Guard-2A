import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import type { SiteInfo } from "../types";
import { StatusBadge } from "./StatusBadge";

export function SiteMapView({ sites }: { sites: SiteInfo[] }) {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    const tileUrl = import.meta.env.VITE_MAP_TILE_URL as string | undefined;
    const map = new maplibregl.Map({
      container: ref.current,
      style: tileUrl
        ? tileUrl
        : {
            version: 8,
            sources: {},
            layers: [{ id: "bg", type: "background", paint: { "background-color": "#e9eef5" } }],
          },
      center: [88.34, 22.55],
      zoom: 11.4,
    });

    sites.forEach((s) => {
      const color = s.site_type === "bridge" ? "#a32626" : s.site_type === "sharp_curve" ? "#e66e00" : "#157a3c";
      const el = document.createElement("div");
      el.style.cssText = `width:16px;height:16px;border-radius:50%;background:${color};border:2px solid #0b2c66;cursor:pointer;`;
      new maplibregl.Marker({ element: el })
        .setLngLat([s.location.lng, s.location.lat])
        .setPopup(
          new maplibregl.Popup({ offset: 12 }).setText(
            `${s.site_id} — ${s.name} (${s.site_type}, hazard ×${s.hazard_factor})`
          )
        )
        .addTo(map);
    });

    return () => map.remove();
  }, [sites]);

  return (
    <div className="card">
      <h2 className="card-title">
        <span>Screening Site Map (Kolkata — SIMULATED Locations)</span>
        <span className="badge badge-sim">OFFLINE MAPLIBRE READY</span>
      </h2>
      <p style={{ marginTop: 0, fontSize: 12, color: "#4b5769" }}>
        Screening gantries for bridges and sharp curves sit upstream of the hazard with a safe inspection bay.
        Set <code>VITE_MAP_TILE_URL</code> in <code>.env</code> for street basemap tiles.
      </p>
      <div ref={ref} className="map-container" aria-label="Map of Kolkata screening sites" />
      <table className="data-table" style={{ marginTop: 12 }}>
        <thead>
          <tr>
            <th>Site ID</th>
            <th>Corridor / Name</th>
            <th>Type</th>
            <th>Hazard Factor</th>
            <th>Pre-Hazard Safe Bay</th>
            <th>Alerts (High / Incomplete)</th>
          </tr>
        </thead>
        <tbody>
          {sites.map((s) => (
            <tr key={s.site_id}>
              <td><strong>{s.site_id}</strong></td>
              <td>{s.name}</td>
              <td><StatusBadge status={s.site_type === "straight" ? "ok" : "warn"} label={s.site_type} /></td>
              <td>×{s.hazard_factor.toFixed(2)}</td>
              <td>{s.placement.screening_before_hazard && s.placement.safe_inspection_bay ? "Yes" : "No"}</td>
              <td>{s.alert_count} ({s.high_count} High / {s.incomplete_count} Incomplete)</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
