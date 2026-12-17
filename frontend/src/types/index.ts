export type TrackType = "academic" | "aptitude" | "reasoning" | "verbal" | "coding";
export type DifficultyType = "Easy" | "Medium" | "Hard";
export type RoleType = "faculty" | "student";

export interface User {
  id: number;
  name: string;
  email: string;
  roll_no?: string | null;
  role: RoleType;
  department: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface MaterialIngestOut {
  id: number;
  title: string;
  track: TrackType;
  subject: string;
  source_type: string;
  raw_filename?: string | null;
  extracted_text: string;
  chunks: string[];
  extraction_method: string;
  created_at: string;
}

export interface QuestionItem {
  id: number;
  material_id?: number | null;
  quiz_id?: number | null;
  question_text: string;
  options: string[];
  correct_option: number;
  explanation: string;
  difficulty: DifficultyType;
  concept: string;
  track: TrackType;
  subject: string;
  status: "draft" | "approved" | "rejected" | "published";
  created_at: string;
}

export interface QuizSummary {
  id: number;
  title: string;
  description: string;
  track: TrackType;
  subject: string;
  quiz_type: "standard" | "practice" | "reassessment";
  duration_seconds: number;
  status: string;
  question_count: number;
  attempt_count: number;
  created_at: string;
}

export interface StudentQuestion {
  id: number;
  question_text: string;
  options: string[];
  difficulty: DifficultyType;
  concept: string;
  track: TrackType;
  subject: string;
}

export interface StartAttemptResponse {
  attempt_id: number;
  quiz_id: number;
  quiz_title: string;
  track: TrackType;
  subject: string;
  attempt_mode: "assessment" | "practice" | "reassessment";
  duration_seconds: number;
  started_at: string;
  expires_at: string;
  remaining_seconds: number;
  questions: StudentQuestion[];
}

export interface ConceptBreakdownItem {
  concept: string;
  total: number;
  correct: number;
  accuracy_pct: number;
  is_weak: boolean;
}

export interface DifficultyBreakdownItem {
  difficulty: DifficultyType;
  total: number;
  correct: number;
  accuracy_pct: number;
}

export interface QuestionReview {
  question_id: number;
  question_text: string;
  options: string[];
  selected_option?: number | null;
  correct_option: number;
  is_correct: boolean;
  explanation: string;
  difficulty: DifficultyType;
  concept: string;
}

export interface AttemptResult {
  attempt_id: number;
  quiz_id: number;
  quiz_title: string;
  track: TrackType;
  subject: string;
  attempt_mode: "assessment" | "practice" | "reassessment";
  status: string;
  auto_submitted: boolean;
  score: number;
  max_score: number;
  accuracy_pct: number;
  correct_count: number;
  total_questions: number;
  time_taken_seconds: number;
  rank?: number | null;
  total_participants: number;
  submitted_at?: string | null;
  concept_breakdown: ConceptBreakdownItem[];
  difficulty_breakdown: DifficultyBreakdownItem[];
  weak_concepts_detected: string[];
  question_reviews: QuestionReview[];
}

export interface LeaderboardEntry {
  rank: number;
  student_id: number;
  student_name: string;
  roll_no?: string | null;
  accuracy_pct: number;
  score: number;
  max_score: number;
  time_taken_seconds: number;
  attempts_count: number;
}

export interface ConceptMasteryRecord {
  id: number;
  concept: string;
  track: TrackType;
  subject: string;
  total_attempted: number;
  correct_count: number;
  accuracy_pct: number;
  baseline_accuracy_pct?: number | null;
  latest_reassessment_pct?: number | null;
  improvement_delta: number;
  is_weak: boolean;
}

export interface StudentDashboardData {
  student: {
    id: number;
    name: string;
    roll_no?: string | null;
    email: string;
  };
  total_attempts: number;
  overall_accuracy_pct: number;
  global_rank?: number | null;
  total_ranked_students: number;
  average_improvement_delta: number;
  recommended_stage: string;
  next_action: string;
  weak_concepts: ConceptMasteryRecord[];
  mastered_concepts: ConceptMasteryRecord[];
  all_concepts: ConceptMasteryRecord[];
  recent_attempts: Array<{
    attempt_id: number;
    quiz_id: number;
    quiz_title: string;
    track: string;
    subject: string;
    attempt_mode: string;
    accuracy_pct: number;
    score: number;
    max_score: number;
    rank?: number | null;
    auto_submitted: boolean;
    submitted_at: string;
  }>;
}

export interface FacultyAnalyticsData {
  total_students: number;
  published_quizzes_count: number;
  total_submissions: number;
  class_avg_accuracy_pct: number;
  question_bank_counts: {
    draft: number;
    approved: number;
    published: number;
    rejected: number;
  };
  concept_gaps: Array<{
    concept: string;
    track: string;
    subject: string;
    total_attempted: number;
    correct_count: number;
    weak_students: number;
    students_tracked: number;
    class_accuracy_pct: number;
    needs_revision: boolean;
  }>;
  difficulty_performance: Array<{
    difficulty: DifficultyType;
    total: number;
    correct: number;
    accuracy_pct: number;
  }>;
  quiz_stats: Array<{
    quiz_id: number;
    title: string;
    track: string;
    subject: string;
    attempts: number;
    unique_students: number;
    completion_rate_pct: number;
    avg_accuracy_pct: number;
  }>;
  recent_attempts: Array<{
    attempt_id: number;
    student_name: string;
    roll_no?: string | null;
    quiz_title: string;
    track: string;
    attempt_mode: string;
    accuracy_pct: number;
    score: number;
    max_score: number;
    auto_submitted: boolean;
    submitted_at: string;
  }>;
}
