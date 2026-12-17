import { useState } from "react";
import {
  ArrowRight,
  Award,
  BookOpenCheck,
  BrainCircuit,
  CheckCircle2,
  Cpu,
  GraduationCap,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import type { RoleType } from "../types";

export function LandingLoginPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("faculty@nec.edu.in");
  const [password, setPassword] = useState("faculty123");
  const [name, setName] = useState("");
  const [rollNo, setRollNo] = useState("");
  const [role, setRole] = useState<RoleType>("student");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({ name, email, password, role, roll_no: rollNo || undefined });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (demoEmail: string, demoPass: string) => {
    setError(null);
    setSubmitting(true);
    try {
      await login(demoEmail, demoPass);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/40 to-slate-100">
      <div className="mx-auto grid min-h-screen max-w-7xl grid-cols-1 items-center gap-10 px-4 py-10 sm:px-6 lg:grid-cols-12">
        {/* Left Hero Column */}
        <div className="space-y-6 lg:col-span-7">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-indigo-700 shadow-sm">
            <Sparkles className="h-3.5 w-3.5" />
            Batch 18 • B.Tech CSE (AI &amp; ML) • Narayana Engineering College
          </div>

          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl lg:text-5xl">
            AI-Powered Instant Learning &amp;{" "}
            <span className="text-indigo-600">Continuous Assessment</span>
          </h1>

          <p className="max-w-2xl text-base leading-relaxed text-slate-600">
            Bridge the gap between classroom instruction and comprehension checks.
            Faculty ingest topics, lecture notes, PDFs, or board images to generate
            difficulty-calibrated MCQs with a review gate. Students compete in timed
            assessments, uncover weak concepts, practice, and verify improvement.
          </p>

          {/* Learning Cycle */}
          <div className="card-surface p-5">
            <div className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500">
              Continuous Learning Cycle
            </div>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
              {[
                { label: "1. Learn", sub: "Text, PDF & Image OCR", icon: BookOpenCheck },
                { label: "2. Assess", sub: "Timed Competitive Quiz", icon: Cpu },
                { label: "3. Analyze", sub: "Weak-Concept Detection", icon: BrainCircuit },
                { label: "4. Practice", sub: "Targeted Concept Drills", icon: ShieldCheck },
                { label: "5. Reassess", sub: "Focused Retest", icon: Award },
                { label: "6. Improve", sub: "Measurable Score Delta", icon: TrendingUp },
              ].map((step) => {
                const Icon = step.icon;
                return (
                  <div
                    key={step.label}
                    className="flex items-start gap-2.5 rounded-xl border border-slate-100 bg-slate-50/80 p-3"
                  >
                    <Icon className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
                    <div>
                      <div className="text-xs font-bold text-slate-800">{step.label}</div>
                      <div className="text-[11px] text-slate-500">{step.sub}</div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap gap-2 text-xs text-slate-600">
            {["Academic Subjects", "CRT Aptitude", "Reasoning", "Verbal Ability", "Coding & DSA"].map(
              (tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-3 py-1 font-medium"
                >
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  {tag}
                </span>
              )
            )}
          </div>
        </div>

        {/* Right Auth Card */}
        <div className="lg:col-span-5">
          <div className="card-surface p-6 sm:p-8">
            <div className="mb-5 flex rounded-xl bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => setMode("login")}
                className={`flex-1 rounded-lg py-2 text-sm font-semibold transition ${
                  mode === "login"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => setMode("register")}
                className={`flex-1 rounded-lg py-2 text-sm font-semibold transition ${
                  mode === "register"
                    ? "bg-white text-slate-900 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Create Account
              </button>
            </div>

            {error && (
              <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Full Name
                    </label>
                    <input
                      type="text"
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="e.g., Padidam Chenchu Chetan"
                      className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="mb-1 block text-xs font-semibold text-slate-700">
                        Role
                      </label>
                      <select
                        value={role}
                        onChange={(e) => setRole(e.target.value as RoleType)}
                        className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-indigo-500"
                      >
                        <option value="student">Student</option>
                        <option value="faculty">Faculty</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-semibold text-slate-700">
                        Roll No / ID
                      </label>
                      <input
                        type="text"
                        value={rollNo}
                        onChange={(e) => setRollNo(e.target.value)}
                        placeholder="23F11A33XX"
                        className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Email Address
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@nec.edu.in"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Password
                </label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
              >
                {submitting ? "Authenticating..." : mode === "login" ? "Sign In" : "Create Account"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </form>

            <div className="mt-6 border-t border-slate-200 pt-5">
              <div className="mb-2.5 text-xs font-bold uppercase tracking-wider text-slate-500">
                Instant Demo Access (Pre-Seeded)
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => quickLogin("faculty@nec.edu.in", "faculty123")}
                  className="flex items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-3 py-2 text-left text-xs font-semibold text-indigo-800 transition hover:bg-indigo-100"
                >
                  <ShieldCheck className="h-4 w-4 shrink-0 text-indigo-600" />
                  <div>
                    <div>Faculty Portal</div>
                    <div className="text-[10px] font-normal text-indigo-600">
                      Ingest • Review • Analytics
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => quickLogin("chetan@nec.edu.in", "student123")}
                  className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 px-3 py-2 text-left text-xs font-semibold text-emerald-800 transition hover:bg-emerald-100"
                >
                  <GraduationCap className="h-4 w-4 shrink-0 text-emerald-600" />
                  <div>
                    <div>Student (Chetan)</div>
                    <div className="text-[10px] font-normal text-emerald-600">
                      23F11A3338 • Weak Gaps Ready
                    </div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => quickLogin("arshad@nec.edu.in", "student123")}
                  className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-left text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
                >
                  <GraduationCap className="h-4 w-4 shrink-0 text-slate-500" />
                  <div>
                    <div>Student (Arshad)</div>
                    <div className="text-[10px] font-normal text-slate-500">23F11A3348</div>
                  </div>
                </button>

                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => quickLogin("santhosh@nec.edu.in", "student123")}
                  className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-left text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
                >
                  <GraduationCap className="h-4 w-4 shrink-0 text-slate-500" />
                  <div>
                    <div>Student (Santhosh)</div>
                    <div className="text-[10px] font-normal text-slate-500">23F11A3323</div>
                  </div>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
