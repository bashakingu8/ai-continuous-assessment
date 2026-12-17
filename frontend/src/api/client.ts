import type {
  AttemptResult,
  AuthResponse,
  FacultyAnalyticsData,
  LeaderboardEntry,
  MaterialIngestOut,
  QuestionItem,
  QuizSummary,
  StartAttemptResponse,
  StudentDashboardData,
  TrackType,
  User,
} from "../types";

const TOKEN_KEY = "edupulse_token";
const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errData = await res.json();
      if (typeof errData?.detail === "string") {
        message = errData.detail;
      } else if (Array.isArray(errData?.detail)) {
        message = errData.detail.map((d: { msg?: string }) => d.msg).join(", ");
      }
    } catch {
      // Ignore parse error
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; llm_mode: string }>("/api/health"),

  // Auth
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (payload: {
    name: string;
    email: string;
    password: string;
    role: "faculty" | "student";
    roll_no?: string;
    department?: string;
  }) =>
    request<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  me: () => request<User>("/api/auth/me"),

  // Faculty
  ingestMaterial: (formData: FormData) =>
    request<MaterialIngestOut>("/api/faculty/ingest", {
      method: "POST",
      body: formData,
    }),

  generateQuestions: (payload: {
    material_id?: number;
    topic?: string;
    raw_text?: string;
    title?: string;
    track: TrackType;
    subject: string;
    easy_count: number;
    medium_count: number;
    hard_count: number;
  }) =>
    request<{
      material_id: number;
      engine_used: string;
      generated_count: number;
      questions: QuestionItem[];
    }>("/api/faculty/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getReviewQueue: (status = "all", track = "all", materialId?: number | null) => {
    const params = new URLSearchParams({ status, track });
    if (materialId !== undefined && materialId !== null) {
      params.set("material_id", String(materialId));
    }
    return request<QuestionItem[]>(`/api/faculty/review-queue?${params.toString()}`);
  },

  updateQuestion: (
    id: number,
    payload: Partial<{
      question_text: string;
      options: string[];
      correct_option: number;
      explanation: string;
      difficulty: "Easy" | "Medium" | "Hard";
      concept: string;
    }>
  ) =>
    request<QuestionItem>(`/api/faculty/questions/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  decideQuestion: (id: number, decision: "approve" | "reject" | "publish" | "draft") =>
    request<QuestionItem>(`/api/faculty/questions/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    }),

  createQuiz: (payload: {
    title: string;
    description: string;
    track: TrackType;
    subject: string;
    duration_seconds: number;
    question_ids: number[];
    publish_immediately: boolean;
  }) =>
    request<QuizSummary>("/api/faculty/quizzes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listFacultyQuizzes: () => request<QuizSummary[]>("/api/faculty/quizzes"),

  deleteQuiz: (quizId: number) =>
    request<{ deleted: boolean; id: number }>(`/api/faculty/quizzes/${quizId}`, {
      method: "DELETE",
    }),

  getFacultyAnalytics: () => request<FacultyAnalyticsData>("/api/faculty/analytics"),

  // Assessments & Student
  listPublishedQuizzes: (track = "all") =>
    request<QuizSummary[]>(`/api/assessments/published?track=${encodeURIComponent(track)}`),

  startQuiz: (quizId: number) =>
    request<StartAttemptResponse>(`/api/assessments/${quizId}/start`, {
      method: "POST",
    }),

  submitAttempt: (
    attemptId: number,
    answers: Array<{ question_id: number; selected_option: number | null }>,
    autoSubmitted: boolean
  ) =>
    request<AttemptResult>(`/api/assessments/attempts/${attemptId}/submit`, {
      method: "POST",
      body: JSON.stringify({ answers, auto_submitted: autoSubmitted }),
    }),

  getAttemptResult: (attemptId: number) =>
    request<AttemptResult>(`/api/assessments/attempts/${attemptId}`),

  getGlobalLeaderboard: () => request<LeaderboardEntry[]>("/api/assessments/leaderboard/global"),

  getQuizLeaderboard: (quizId: number) =>
    request<LeaderboardEntry[]>(`/api/assessments/${quizId}/leaderboard`),

  getStudentDashboard: () => request<StudentDashboardData>("/api/student/dashboard"),

  generatePracticeOrReassessment: (payload: {
    concepts?: string[];
    track?: TrackType;
    num_questions: number;
    mode: "practice" | "reassessment";
  }) =>
    request<StartAttemptResponse>("/api/student/practice/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
