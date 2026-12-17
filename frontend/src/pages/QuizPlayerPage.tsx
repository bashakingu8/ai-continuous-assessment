import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  Award,
  CheckCircle2,
  Send,
  Target,
  Trophy,
  XCircle,
} from "lucide-react";
import { api } from "../api/client";
import { DifficultyBadge, TrackBadge } from "../components/DifficultyBadge";
import { TimerBar } from "../components/TimerBar";
import type { AttemptResult, LeaderboardEntry, StartAttemptResponse } from "../types";

interface QuizPlayerPageProps {
  session?: StartAttemptResponse | null;
  initialResult?: AttemptResult | null;
  onBackToDashboard: () => void;
  onSwitchSession: (nextSession: StartAttemptResponse) => void;
}

export function QuizPlayerPage({
  session,
  initialResult,
  onBackToDashboard,
  onSwitchSession,
}: QuizPlayerPageProps) {
  const [answers, setAnswers] = useState<Record<number, number | null>>({});
  const [remaining, setRemaining] = useState<number>(session?.remaining_seconds ?? 0);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<AttemptResult | null>(initialResult ?? null);
  const [quizLeaderboard, setQuizLeaderboard] = useState<LeaderboardEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const autoSubmittedRef = useRef(false);
  const answersRef = useRef<Record<number, number | null>>({});

  useEffect(() => {
    answersRef.current = answers;
  }, [answers]);

  useEffect(() => {
    setResult(initialResult ?? null);
    setAnswers({});
    answersRef.current = {};
    setRemaining(session?.remaining_seconds ?? 0);
    autoSubmittedRef.current = false;
  }, [session?.attempt_id, initialResult?.attempt_id]);

  // Countdown timer tick
  useEffect(() => {
    if (!session || result) return;
    const interval = setInterval(() => {
      setRemaining((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => clearInterval(interval);
  }, [session?.attempt_id, result]);

  // Trigger auto-submit with latest answersRef when countdown reaches 0
  useEffect(() => {
    if (!session || result || remaining > 0) return;
    if (!autoSubmittedRef.current) {
      autoSubmittedRef.current = true;
      handleSubmit(true);
    }
  }, [remaining, session?.attempt_id, result]);

  useEffect(() => {
    if (result) {
      api
        .getQuizLeaderboard(result.quiz_id)
        .then(setQuizLeaderboard)
        .catch(() => {});
    }
  }, [result?.attempt_id]);

  const handleSubmit = async (autoSubmitted = false) => {
    if (!session || submitting || result) return;
    setSubmitting(true);
    setError(null);
    try {
      const currentAnswers = answersRef.current;
      const payload = session.questions.map((q) => ({
        question_id: q.id,
        selected_option: currentAnswers[q.id] ?? null,
      }));
      const res = await api.submitAttempt(session.attempt_id, payload, autoSubmitted);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit assessment");
    } finally {
      setSubmitting(false);
    }
  };

  const launchNextLoopStep = async (mode: "practice" | "reassessment") => {
    if (!result) return;
    const targets =
      result.weak_concepts_detected.length > 0
        ? result.weak_concepts_detected
        : result.concept_breakdown.map((c) => c.concept);
    try {
      const nextSession = await api.generatePracticeOrReassessment({
        concepts: targets,
        track: result.track,
        num_questions: 4,
        mode,
      });
      onSwitchSession(nextSession);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not launch targeted session");
    }
  };

  // RESULTS VIEW
  if (result) {
    return (
      <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
        <button
          onClick={onBackToDashboard}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Student Dashboard
        </button>

        {/* Summary Banner */}
        <div className="card-surface p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="mb-2 flex flex-wrap items-center gap-2">
                <TrackBadge track={result.track} />
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold uppercase text-slate-700">
                  {result.attempt_mode}
                </span>
                {result.auto_submitted && (
                  <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                    Auto-Submitted on Timeout
                  </span>
                )}
              </div>
              <h1 className="text-2xl font-extrabold text-slate-900">{result.quiz_title}</h1>
              <p className="mt-1 text-xs text-slate-500">
                Completed in {result.time_taken_seconds}s • {result.correct_count}/
                {result.total_questions} correct
              </p>
            </div>

            <div className="flex items-center gap-4">
              <div className="rounded-2xl bg-indigo-50 px-5 py-3 text-center">
                <div className="text-xs font-semibold text-indigo-600">Accuracy</div>
                <div className="text-2xl font-extrabold text-indigo-900">
                  {result.accuracy_pct}%
                </div>
              </div>
              <div className="rounded-2xl bg-emerald-50 px-5 py-3 text-center">
                <div className="text-xs font-semibold text-emerald-600">Quiz Rank</div>
                <div className="text-2xl font-extrabold text-emerald-900">
                  {result.rank ? `#${result.rank}` : "—"}
                  <span className="text-xs font-medium text-emerald-700">
                    /{result.total_participants}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Weak Concept Detection Action Bar */}
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs">
              <span className="font-bold text-slate-800">Weak Concepts Detected: </span>
              {result.weak_concepts_detected.length > 0 ? (
                <span className="font-semibold text-rose-600">
                  {result.weak_concepts_detected.join(", ")}
                </span>
              ) : (
                <span className="font-semibold text-emerald-700">
                  None — all concepts above 65%!
                </span>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => launchNextLoopStep("practice")}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <Target className="h-3.5 w-3.5" />
                Targeted Practice
              </button>
              <button
                onClick={() => launchNextLoopStep("reassessment")}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                <Award className="h-3.5 w-3.5" />
                Reassess Now
              </button>
            </div>
          </div>
        </div>

        {/* Breakdown Grid */}
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="card-surface p-5">
            <h3 className="mb-3 text-sm font-bold text-slate-900">Concept Accuracy Breakdown</h3>
            <div className="space-y-2.5">
              {result.concept_breakdown.map((c) => (
                <div key={c.concept} className="text-xs">
                  <div className="mb-1 flex justify-between font-semibold">
                    <span>{c.concept}</span>
                    <span className={c.is_weak ? "text-rose-600" : "text-emerald-600"}>
                      {c.accuracy_pct}% ({c.correct}/{c.total})
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full ${c.is_weak ? "bg-rose-500" : "bg-emerald-500"}`}
                      style={{ width: `${c.accuracy_pct}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card-surface p-5">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
              <Trophy className="h-4 w-4 text-amber-500" />
              Quiz Leaderboard
            </h3>
            <div className="space-y-2 text-xs">
              {quizLeaderboard.slice(0, 5).map((entry) => (
                <div
                  key={entry.student_id}
                  className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-extrabold text-indigo-600">#{entry.rank}</span>
                    <span className="font-semibold text-slate-800">{entry.student_name}</span>
                  </div>
                  <span className="font-bold text-slate-700">
                    {entry.score}/{entry.max_score} ({entry.accuracy_pct}%)
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Per-Question Explanations */}
        <div className="space-y-3">
          <h3 className="text-base font-bold text-slate-900">
            Detailed Question Explanations
          </h3>
          {result.question_reviews.map((qr, idx) => (
            <div key={qr.question_id} className="card-surface p-5">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {qr.is_correct ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-600" />
                  )}
                  <span className="text-xs font-bold text-slate-500">Question {idx + 1}</span>
                  <DifficultyBadge difficulty={qr.difficulty} />
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                    {qr.concept}
                  </span>
                </div>
              </div>
              <p className="mb-3 text-sm font-semibold text-slate-900">{qr.question_text}</p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {qr.options.map((opt, optIdx) => {
                  const isCorrectOpt = optIdx === qr.correct_option;
                  const isSelected = optIdx === qr.selected_option;
                  let style = "border-slate-200 bg-slate-50 text-slate-700";
                  if (isCorrectOpt) {
                    style = "border-emerald-300 bg-emerald-50 font-semibold text-emerald-900";
                  } else if (isSelected && !isCorrectOpt) {
                    style = "border-rose-300 bg-rose-50 font-semibold text-rose-900";
                  }
                  return (
                    <div key={optIdx} className={`rounded-xl border px-3 py-2 text-xs ${style}`}>
                      <span className="mr-1.5 font-bold">
                        {String.fromCharCode(65 + optIdx)}.
                      </span>
                      {opt}
                    </div>
                  );
                })}
              </div>
              <div className="mt-3 rounded-xl bg-indigo-50/70 px-3.5 py-2.5 text-xs text-indigo-950">
                <strong>Explanation:</strong> {qr.explanation}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // ACTIVE QUIZ PLAYER VIEW
  if (!session) return null;

  const answeredCount = Object.values(answers).filter((v) => v !== null && v !== undefined).length;

  return (
    <div className="mx-auto max-w-4xl space-y-5 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => {
            if (window.confirm("Go back to Student Dashboard? Unsubmitted answers will not be saved.")) {
              onBackToDashboard();
            }
          }}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Dashboard
        </button>
        <div className="text-xs font-semibold text-slate-600">
          Answered {answeredCount} / {session.questions.length}
        </div>
      </div>

      <div>
        <div className="mb-1 flex items-center gap-2">
          <TrackBadge track={session.track} />
          <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-semibold uppercase text-slate-700">
            {session.attempt_mode}
          </span>
        </div>
        <h1 className="text-xl font-extrabold text-slate-900">{session.quiz_title}</h1>
      </div>

      <TimerBar remainingSeconds={remaining} totalSeconds={session.duration_seconds} />

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-semibold text-rose-700">
          {error}
        </div>
      )}

      <div className="space-y-4">
        {session.questions.map((q, idx) => (
          <div key={q.id} className="card-surface p-5">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="rounded-lg bg-slate-900 px-2.5 py-0.5 text-xs font-bold text-white">
                Q{idx + 1}
              </span>
              <DifficultyBadge difficulty={q.difficulty} />
              <span className="text-xs font-medium text-slate-500">Concept: {q.concept}</span>
            </div>
            <p className="mb-4 text-sm font-semibold text-slate-900">{q.question_text}</p>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {q.options.map((opt, optIdx) => {
                const picked = answers[q.id] === optIdx;
                return (
                  <button
                    key={optIdx}
                    type="button"
                    onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: optIdx }))}
                    className={`rounded-xl border px-3.5 py-2.5 text-left text-xs transition ${
                      picked
                        ? "border-indigo-600 bg-indigo-50 font-semibold text-indigo-900 ring-2 ring-indigo-200"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <span className="mr-2 font-bold">{String.fromCharCode(65 + optIdx)}.</span>
                    {opt}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>

      <div className="sticky bottom-4 flex justify-end">
        <button
          onClick={() => handleSubmit(false)}
          disabled={submitting}
          className="inline-flex items-center gap-2 rounded-2xl bg-indigo-600 px-6 py-3 text-sm font-bold text-white shadow-lg transition hover:bg-indigo-700 disabled:opacity-60"
        >
          <Send className="h-4 w-4" />
          {submitting ? "Grading & Analyzing..." : "Submit Assessment"}
        </button>
      </div>
    </div>
  );
}
