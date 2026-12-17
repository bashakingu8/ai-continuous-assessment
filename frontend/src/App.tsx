import { useState } from "react";
import { api } from "./api/client";
import { Navbar } from "./components/Navbar";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { FacultyDashboard } from "./pages/FacultyDashboard";
import { LandingLoginPage } from "./pages/LandingLoginPage";
import { QuizPlayerPage } from "./pages/QuizPlayerPage";
import { StudentDashboard } from "./pages/StudentDashboard";
import type { AttemptResult, StartAttemptResponse } from "./types";

function AppShell() {
  const { user, loading, logout } = useAuth();
  const [activeSession, setActiveSession] = useState<StartAttemptResponse | null>(null);
  const [viewedResult, setViewedResult] = useState<AttemptResult | null>(null);
  const [refreshSignal, setRefreshSignal] = useState(0);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm font-semibold text-slate-500">
        Loading EduPulse AI...
      </div>
    );
  }

  if (!user) {
    return <LandingLoginPage />;
  }

  const handleBackHome = () => {
    setActiveSession(null);
    setViewedResult(null);
    setRefreshSignal((n) => n + 1);
  };

  const handleViewAttempt = async (attemptId: number) => {
    try {
      const res = await api.getAttemptResult(attemptId);
      setActiveSession(null);
      setViewedResult(res);
    } catch {
      // ignore
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} onLogout={logout} onHome={handleBackHome} />

      {activeSession || viewedResult ? (
        <QuizPlayerPage
          session={activeSession}
          initialResult={viewedResult}
          onBackToDashboard={handleBackHome}
          onSwitchSession={(nextSession) => {
            setViewedResult(null);
            setActiveSession(nextSession);
          }}
        />
      ) : user.role === "faculty" ? (
        <FacultyDashboard />
      ) : (
        <StudentDashboard
          onStartQuizSession={(session) => {
            setViewedResult(null);
            setActiveSession(session);
          }}
          onViewAttemptResult={handleViewAttempt}
          refreshSignal={refreshSignal}
        />
      )}
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
