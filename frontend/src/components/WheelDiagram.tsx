import type { WheelZone } from "../types";

function wheelFill(status: string): string {
  if (status === "critical") return "#a32626";
  if (status === "warn") return "#b86b00";
  if (status === "ok") return "#157a3c";
  return "#64748b";
}

export function WheelDiagram({ wheels, worstWheelId }: { wheels: WheelZone[]; worstWheelId: string | null }) {
  const axles = Array.from(new Set(wheels.map((w) => w.axle_index))).sort((a, b) => a - b);
  if (axles.length === 0) {
    return <div className="note-box">No wheel measurements available (not checked / sensor fault).</div>;
  }
  const width = Math.max(460, axles.length * 130 + 80);

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} 210`}
        role="img"
        aria-label="Per-wheel thermal status diagram showing left and right wheels on each axle"
        style={{ width: "100%", maxWidth: 680, border: "1px solid #cfd6e0", background: "#f9fbfd" }}
      >
        <text x={14} y={22} fontSize={12} fontWeight={700} fill="#0b2c66">
          TOP-DOWN WHEEL THERMAL DIAGRAM (Left side top, Right side bottom — worst wheel highlighted)
        </text>
        <rect x={44} y={88} width={width - 88} height={34} fill="#dfe6f0" stroke="#0b2c66" strokeWidth={2} />
        <text x={width - 54} y={109} fontSize={11} fontWeight={700} fill="#0b2c66" textAnchor="end">
          FRONT →
        </text>

        {axles.map((ax, i) => {
          const cx = 90 + i * 120;
          const left = wheels.find((w) => w.axle_index === ax && w.side === "L");
          const right = wheels.find((w) => w.axle_index === ax && w.side === "R");
          return (
            <g key={ax}>
              <line x1={cx} y1={52} x2={cx} y2={158} stroke="#0b2c66" strokeWidth={3} />
              {[
                { w: left, y: 42, lblY: 38, sideLbl: `A${ax}-L` },
                { w: right, y: 136, lblY: 186, sideLbl: `A${ax}-R` },
              ].map(({ w, y, lblY, sideLbl }) => {
                const isWorst = w && w.wheel_id === worstWheelId;
                const fill = w ? wheelFill(w.status) : "#94a3b8";
                const tempTxt = w && w.brake_temp_c !== null ? `${w.brake_temp_c.toFixed(0)}°C` : "N/V";
                return (
                  <g key={sideLbl}>
                    <rect
                      x={cx - 34}
                      y={y}
                      width={68}
                      height={32}
                      rx={3}
                      fill={fill}
                      stroke={isWorst ? "#e66e00" : "#0b2c66"}
                      strokeWidth={isWorst ? 4 : 1.5}
                    />
                    <text x={cx} y={y + 20} fontSize={12} fontWeight={700} fill="#ffffff" textAnchor="middle">
                      {sideLbl}: {tempTxt}
                    </text>
                    {w && w.flags.length > 0 && (
                      <text x={cx} y={lblY === 38 ? 84 : 196} fontSize={9} fontWeight={700} fill="#7a1b1b" textAnchor="middle">
                        {w.flags[0].replace(/_/g, " ")}
                      </text>
                    )}
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
