import { AlertTriangle, CheckCircle2, HelpCircle, XCircle } from "lucide-react";

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const norm = status.toLowerCase();
  const display = (label || status).replace(/_/g, " ").toUpperCase();
  let cls = "badge-incomplete";
  let Icon = HelpCircle;

  if (norm === "high" || norm === "critical" || norm === "offline") {
    cls = "badge-high";
    Icon = XCircle;
  } else if (norm === "medium" || norm === "warn" || norm === "check_required") {
    cls = "badge-medium";
    Icon = AlertTriangle;
  } else if (norm === "low" || norm === "ok" || norm === "online" || norm === "confirmed") {
    cls = "badge-low";
    Icon = CheckCircle2;
  }

  return (
    <span className={`badge ${cls}`}>
      <Icon size={12} aria-hidden="true" />
      <span>{display}</span>
    </span>
  );
}
