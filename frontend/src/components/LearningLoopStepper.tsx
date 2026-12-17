import { ArrowRight, CheckCircle2 } from "lucide-react";

const STAGES = [
  { key: "Learn", desc: "Lecture / Material" },
  { key: "Assess", desc: "Timed Quiz" },
  { key: "Analyze", desc: "Weak Concepts" },
  { key: "Practice", desc: "Targeted Drills" },
  { key: "Reassess", desc: "Verify Mastery" },
  { key: "Improve", desc: "Track Delta" },
];

export function LearningLoopStepper({ activeStage }: { activeStage: string }) {
  const activeIdx = Math.max(
    0,
    STAGES.findIndex((s) => s.key.toLowerCase() === activeStage.toLowerCase())
  );

  return (
    <div className="card-surface p-4">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">
          Continuous Learning Cycle
        </span>
        <span className="text-xs font-medium text-slate-500">
          Current Focus: <strong className="text-slate-800">{STAGES[activeIdx]?.key}</strong>
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {STAGES.map((stage, idx) => {
          const isCurrent = idx === activeIdx;
          const isPast = idx < activeIdx;
          return (
            <div key={stage.key} className="flex items-center gap-2">
              <div
                className={`flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs transition ${
                  isCurrent
                    ? "border-indigo-500 bg-indigo-50 text-indigo-800 shadow-sm"
                    : isPast
                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                    : "border-slate-200 bg-slate-50 text-slate-500"
                }`}
              >
                {isPast ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                ) : (
                  <span
                    className={`flex h-4 w-4 items-center justify-center rounded-full text-[10px] font-bold ${
                      isCurrent ? "bg-indigo-600 text-white" : "bg-slate-200 text-slate-600"
                    }`}
                  >
                    {idx + 1}
                  </span>
                )}
                <div>
                  <div className="font-semibold leading-tight">{stage.key}</div>
                  <div className="text-[10px] opacity-80">{stage.desc}</div>
                </div>
              </div>
              {idx < STAGES.length - 1 && (
                <ArrowRight className="hidden h-3.5 w-3.5 text-slate-300 sm:block" />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
