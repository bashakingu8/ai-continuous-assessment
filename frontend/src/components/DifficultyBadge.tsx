import type { DifficultyType, TrackType } from "../types";

export function DifficultyBadge({ difficulty }: { difficulty: DifficultyType | string }) {
  const styles =
    difficulty === "Easy"
      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
      : difficulty === "Medium"
      ? "bg-amber-50 text-amber-700 border-amber-200"
      : "bg-rose-50 text-rose-700 border-rose-200";

  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles}`}>
      {difficulty}
    </span>
  );
}

export function TrackBadge({ track }: { track: TrackType | string }) {
  const labels: Record<string, string> = {
    academic: "Academic",
    aptitude: "CRT • Aptitude",
    reasoning: "CRT • Reasoning",
    verbal: "CRT • Verbal",
    coding: "CRT • Coding",
  };
  return (
    <span className="inline-flex items-center rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
      {labels[track] || track}
    </span>
  );
}
