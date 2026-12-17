import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  Award,
  BookOpen,
  CheckCircle2,
  Flame,
  Play,
  RefreshCw,
  Target,
  Trophy,
} from "lucide-react";
import { api } from "../api/client";
import { TrackBadge } from "../components/DifficultyBadge";
import { LearningLoopStepper } from "../components/LearningLoopStepper";
import type {
  LeaderboardEntry,
  QuizSummary,
  StartAttemptResponse,
  StudentDashboardData,
  TrackType,
} from "../types";

type StudentTab = "assessments" | "mastery" | "practice" | "leaderboard";

interface StudentDashboardProps {
  onStartQuizSession: (session: StartAttemptResponse) => void;
  onViewAttemptResult: (attemptId: number) => void;
  refreshSignal: number;
}

export function StudentDashboard({
  onStartQuizSession,
  onViewAttemptResult,
  refreshSignal,
}: StudentDashboardProps) {
  const [tab, setTab] = useState<StudentTab>("assessments");
  const [trackFilter, setTrackFilter] = useState<string>("all");
  const [quizzes, setQuizzes] = useState<QuizSummary[]>([]);
  const [dashboard, setDashboard] = useState<StudentDashboardData | null>(null);
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([]);
  const [selectedConcepts, setSelectedConcepts] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [qz, dash, lb] = await Promise.all([
        api.listPublishedQuizzes(trackFilter),
        api.getStudentDashboard(),
        api.getGlobalLeaderboard(),
      ]);
      setQuizzes(qz);
      setDashboard(dash);
      setLeaderboard(lb);
      if (dash.weak_concepts.length > 0) {
        setSelectedConcepts(dash.weak_concepts.map((w) => w.concept));
      } else {
        setSelectedConcepts((prev) =>
          prev.filter((c) => dash.all_concepts.some((ac) => ac.concept === c))
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    }
  };

  useEffect(() => {
    loadAll();
  }, [trackFilter, refreshSignal]);

  const handleStartQuiz = async (quizId: number) => {
    setError(null);
    setBusy(true);
    try {
      const session = await api.startQuiz(quizId);
      onStartQuizSession(session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start quiz");
    } finally {
      setBusy(false);
    }
  };

  const handleLaunchFocused = async (
    mode: "practice" | "reassessment",
    overrideConcepts?: string[]
  ) => {
    setError(null);
    setBusy(true);
    try {
      const targetList = overrideConcepts ?? selectedConcepts;
      const session = await api.generatePracticeOrReassessment({
        concepts: targetList.length > 0 ? targetList : undefined,
        num_questions: 4,
        mode,
      });
      onStartQuizSession(session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate targeted session");
    } finally {
      setBusy(false);
    }
  };

  const toggleConcept = (concept: string) => {
    setSelectedConcepts((prev) =>
      prev.includes(concept) ? prev.filter((c) => c !== concept) : [...prev, concept]
    );
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      <LearningLoopStepper activeStage={dashboard?.recommended_stage || "Assess"} />

      {dashboard && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-indigo-200 bg-indigo-50/70 px-5 py-3.5 text-sm text-indigo-950">
          <div>
            <span className="font-bold">Recommended Next Step: </span>
            <span>{dashboard.next_action}</span>
          </div>
          {dashboard.weak_concepts.length > 0 && (
            <button
              onClick={() =>
                handleLaunchFocused(
                  "practice",
                  dashboard.weak_concepts.map((w) => w.concept)
                )
              }
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <Target className="h-3.5 w-3.5" />
              Practice Weak Concepts Now
            </button>
          )}
        </div>
      )}

      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      {dashboard && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="card-surface p-5">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Overall Accuracy
            </div>
            <div className="mt-2 text-2xl font-extrabold text-slate-900">
              {dashboard.overall_accuracy_pct}%
            </div>
            <div className="mt-1 text-xs text-slate-500">
              Across {dashboard.total_attempts} completed attempts
            </div>
          </div>

          <div className="card-surface p-5">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Competitive Rank
            </div>
            <div className="mt-2 flex items-baseline gap-1.5 text-2xl font-extrabold text-indigo-600">
              <span>{dashboard.global_rank ? `#${dashboard.global_rank}` : "—"}</span>
              <span className="text-xs font-semibold text-slate-400">
                / {dashboard.total_ranked_students || 0}
              </span>
            </div>
            <div className="mt-1 text-xs text-slate-500">Global Student Leaderboard</div>
          </div>

          <div className="card-surface p-5">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Weak Concepts Detected
            </div>
            <div className="mt-2 text-2xl font-extrabold text-rose-600">
              {dashboard.weak_concepts.length}
            </div>
            <div className="mt-1 text-xs text-slate-500">Below 65% mastery threshold</div>
          </div>

          <div className="card-surface p-5">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Improvement Delta
            </div>
            <div
              className={`mt-2 flex items-center gap-1 text-2xl font-extrabold ${
                dashboard.average_improvement_delta >= 0 ? "text-emerald-600" : "text-amber-600"
              }`}
            >
              {dashboard.average_improvement_delta >= 0 ? "+" : ""}
              {dashboard.average_improvement_delta}%
              <ArrowUpRight className="h-5 w-5" />
            </div>
            <div className="mt-1 text-xs text-slate-500">Baseline vs Reassessment</div>
          </div>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {[
          { id: "assessments", label: "Timed Assessments", icon: BookOpen },
          { id: "mastery", label: "Concept Mastery & Gaps", icon: Flame },
          { id: "practice", label: "Targeted Practice & Reassess", icon: RefreshCw },
          { id: "leaderboard", label: "Leaderboard", icon: Trophy },
        ].map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id as StudentTab)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                active
                  ? "bg-slate-900 text-white shadow-sm"
                  : "bg-white text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: TIMED ASSESSMENTS */}
      {tab === "assessments" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {[
              { id: "all", label: "All Tracks" },
              { id: "academic", label: "Academic" },
              { id: "aptitude", label: "CRT: Aptitude" },
              { id: "reasoning", label: "CRT: Reasoning" },
              { id: "verbal", label: "CRT: Verbal" },
              { id: "coding", label: "CRT: Coding" },
            ].map((f) => (
              <button
                key={f.id}
                onClick={() => setTrackFilter(f.id)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  trackFilter === f.id
                    ? "bg-indigo-600 text-white"
                    : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-100"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {quizzes.map((qz) => (
              <div key={qz.id} className="card-surface flex flex-col justify-between p-5">
                <div>
                  <div className="mb-3 flex items-center justify-between">
                    <TrackBadge track={qz.track} />
                    <span className="text-xs font-semibold text-slate-500">
                      {Math.round(qz.duration_seconds / 60)} min timer
                    </span>
                  </div>
                  <h3 className="text-base font-bold text-slate-900">{qz.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-500">
                    {qz.description}
                  </p>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4">
                  <div className="text-xs font-semibold text-slate-600">
                    {qz.question_count} Questions • {qz.attempt_count} attempts
                  </div>
                  <button
                    onClick={() => handleStartQuiz(qz.id)}
                    disabled={busy}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-60"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Start Quiz
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 2: MASTERY & WEAK CONCEPTS */}
      {tab === "mastery" && dashboard && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="card-surface p-6 lg:col-span-7">
            <h3 className="mb-4 text-base font-bold text-slate-900">
              Concept-Level Accuracy &amp; Improvement Delta
            </h3>
            {dashboard.all_concepts.length === 0 ? (
              <p className="text-xs text-slate-500">
                Complete your first assessment to unlock concept mastery tracking.
              </p>
            ) : (
              <div className="space-y-3">
                {dashboard.all_concepts.map((c) => (
                  <div
                    key={`${c.track}-${c.concept}`}
                    className={`rounded-xl border p-4 ${
                      c.is_weak ? "border-rose-200 bg-rose-50/40" : "border-slate-200 bg-white"
                    }`}
                  >
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {c.is_weak ? (
                          <AlertTriangle className="h-4 w-4 text-rose-600" />
                        ) : (
                          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                        )}
                        <span className="text-sm font-bold text-slate-900">{c.concept}</span>
                        <TrackBadge track={c.track as TrackType} />
                      </div>
                      <div className="flex items-center gap-3 text-xs font-semibold">
                        <span className={c.is_weak ? "text-rose-700" : "text-emerald-700"}>
                          {c.accuracy_pct}% ({c.correct_count}/{c.total_attempted})
                        </span>
                        {c.improvement_delta !== 0 && (
                          <span
                            className={`rounded-full px-2 py-0.5 ${
                              c.improvement_delta > 0
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-amber-100 text-amber-800"
                            }`}
                          >
                            {c.improvement_delta > 0 ? "+" : ""}
                            {c.improvement_delta}% delta
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full ${c.is_weak ? "bg-rose-500" : "bg-emerald-500"}`}
                        style={{ width: `${Math.min(100, c.accuracy_pct)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card-surface p-6 lg:col-span-5">
            <h3 className="mb-4 text-base font-bold text-slate-900">Recent Attempts</h3>
            <div className="space-y-2.5">
              {dashboard.recent_attempts.map((att) => (
                <div
                  key={att.attempt_id}
                  className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs"
                >
                  <div>
                    <div className="font-bold text-slate-800">{att.quiz_title}</div>
                    <div className="text-slate-500">
                      {att.attempt_mode.toUpperCase()} • {att.accuracy_pct}%{" "}
                      {att.rank ? `• Rank #${att.rank}` : ""}
                      {att.auto_submitted ? " • Auto-submitted" : ""}
                    </div>
                  </div>
                  <button
                    onClick={() => onViewAttemptResult(att.attempt_id)}
                    className="rounded-lg border border-slate-200 px-2.5 py-1 font-semibold text-indigo-600 hover:bg-indigo-50"
                  >
                    Review
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: TARGETED PRACTICE & REASSESSMENT */}
      {tab === "practice" && dashboard && (
        <div className="card-surface space-y-5 p-6">
          <div>
            <h3 className="text-lg font-bold text-slate-900">
              Targeted Practice &amp; Reassessment Builder
            </h3>
            <p className="text-xs text-slate-500">
              Select weak concepts below to launch a focused Practice Drill or a Reassessment Quiz to measure your improvement delta.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {dashboard.all_concepts.map((c) => {
              const selected = selectedConcepts.includes(c.concept);
              return (
                <button
                  key={`${c.track}-${c.concept}`}
                  type="button"
                  onClick={() => toggleConcept(c.concept)}
                  className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                    selected
                      ? "border-indigo-500 bg-indigo-50 text-indigo-800"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {c.concept} ({c.accuracy_pct}%){c.is_weak ? " • Weak" : ""}
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => handleLaunchFocused("practice")}
              disabled={busy || dashboard.all_concepts.length === 0}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Target className="h-4 w-4" />
              Start Targeted Practice Set
            </button>

            <button
              onClick={() => handleLaunchFocused("reassessment")}
              disabled={busy || dashboard.all_concepts.length === 0}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <Award className="h-4 w-4" />
              Take Reassessment Quiz (Measure Delta)
            </button>
          </div>
        </div>
      )}

      {/* TAB 4: LEADERBOARD */}
      {tab === "leaderboard" && (
        <div className="card-surface overflow-hidden">
          <div className="border-b border-slate-200 px-6 py-4">
            <h3 className="text-base font-bold text-slate-900">
              Competitive Global Leaderboard
            </h3>
            <p className="text-xs text-slate-500">
              Ranked by difficulty-weighted score, accuracy percentage, and fastest completion time.
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs font-bold uppercase text-slate-500">
                <tr>
                  <th className="px-6 py-3">Rank</th>
                  <th className="px-6 py-3">Student</th>
                  <th className="px-6 py-3">Roll No</th>
                  <th className="px-6 py-3">Score</th>
                  <th className="px-6 py-3">Avg Accuracy</th>
                  <th className="px-6 py-3">Attempts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {leaderboard.map((row) => (
                  <tr key={row.student_id} className="hover:bg-slate-50/80">
                    <td className="px-6 py-3.5 font-extrabold text-indigo-600">#{row.rank}</td>
                    <td className="px-6 py-3.5 font-semibold text-slate-900">{row.student_name}</td>
                    <td className="px-6 py-3.5 text-xs text-slate-500">{row.roll_no || "—"}</td>
                    <td className="px-6 py-3.5 font-semibold">
                      {row.score} / {row.max_score}
                    </td>
                    <td className="px-6 py-3.5">
                      <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                        {row.accuracy_pct}%
                      </span>
                    </td>
                    <td className="px-6 py-3.5 text-xs text-slate-500">{row.attempts_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
