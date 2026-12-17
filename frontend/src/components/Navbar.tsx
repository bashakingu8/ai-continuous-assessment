import { BrainCircuit, LogOut, ShieldCheck, User as UserIcon } from "lucide-react";
import type { User } from "../types";

interface NavbarProps {
  user: User;
  onLogout: () => void;
  onHome: () => void;
}

export function Navbar({ user, onLogout, onHome }: NavbarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <button
          onClick={onHome}
          className="flex items-center gap-3 text-left transition hover:opacity-85"
        >
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <BrainCircuit className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-base font-bold tracking-tight text-slate-900">
                EduPulse AI
              </span>
              <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                Batch 18
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Instant Learning &amp; Continuous Assessment System
            </p>
          </div>
        </button>

        <div className="flex items-center gap-3">
          <div className="hidden items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 sm:flex">
            {user.role === "faculty" ? (
              <ShieldCheck className="h-4 w-4 text-indigo-600" />
            ) : (
              <UserIcon className="h-4 w-4 text-emerald-600" />
            )}
            <div className="text-xs">
              <div className="font-semibold text-slate-800">{user.name}</div>
              <div className="text-slate-500">
                {user.role.toUpperCase()} {user.roll_no ? `• ${user.roll_no}` : ""}
              </div>
            </div>
          </div>

          <button
            onClick={onLogout}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </div>
    </header>
  );
}
