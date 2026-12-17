import { AlertTriangle, Clock } from "lucide-react";

interface TimerBarProps {
  remainingSeconds: number;
  totalSeconds: number;
}

export function TimerBar({ remainingSeconds, totalSeconds }: TimerBarProps) {
  const mins = Math.floor(Math.max(0, remainingSeconds) / 60);
  const secs = Math.max(0, remainingSeconds) % 60;
  const pct = totalSeconds > 0 ? Math.max(0, Math.min(100, (remainingSeconds / totalSeconds) * 100)) : 0;
  const isCritical = remainingSeconds <= 30;

  return (
    <div
      className={`rounded-2xl border p-3.5 transition ${
        isCritical
          ? "border-rose-300 bg-rose-50 text-rose-900"
          : "border-slate-200 bg-white text-slate-800"
      }`}
    >
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide">
          {isCritical ? (
            <AlertTriangle className="h-4 w-4 animate-pulse text-rose-600" />
          ) : (
            <Clock className="h-4 w-4 text-indigo-600" />
          )}
          <span>{isCritical ? "Auto-Submitting Soon" : "Assessment Timer"}</span>
        </div>
        <span className="font-mono text-lg font-bold">
          {String(mins).padStart(2, "0")}:{String(secs).padStart(2, "0")}
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
        <div
          className={`h-full transition-all duration-500 ${
            isCritical ? "bg-rose-600" : "bg-indigo-600"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
