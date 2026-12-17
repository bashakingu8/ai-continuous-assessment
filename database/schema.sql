-- Canonical PostgreSQL DDL for AI-Powered Instant Learning & Continuous Assessment System (Batch 18)

CREATE TABLE IF NOT EXISTS users (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(120) NOT NULL,
    email           VARCHAR(160) UNIQUE NOT NULL,
    roll_no         VARCHAR(40),
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(20) NOT NULL CHECK (role IN ('faculty', 'student')),
    department      VARCHAR(100) DEFAULT 'CSE (AI & ML)',
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS study_materials (
    id                  SERIAL PRIMARY KEY,
    faculty_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title               VARCHAR(200) NOT NULL,
    track               VARCHAR(30) NOT NULL CHECK (track IN ('academic', 'aptitude', 'reasoning', 'verbal', 'coding')),
    subject             VARCHAR(120) NOT NULL,
    source_type         VARCHAR(20) NOT NULL CHECK (source_type IN ('topic', 'text', 'pdf', 'image')),
    raw_filename        VARCHAR(255),
    extracted_text      TEXT NOT NULL,
    cleaned_chunks_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS quizzes (
    id               SERIAL PRIMARY KEY,
    title            VARCHAR(200) NOT NULL,
    description      TEXT DEFAULT '',
    track            VARCHAR(30) NOT NULL CHECK (track IN ('academic', 'aptitude', 'reasoning', 'verbal', 'coding')),
    subject          VARCHAR(120) NOT NULL,
    quiz_type        VARCHAR(20) NOT NULL DEFAULT 'standard' CHECK (quiz_type IN ('standard', 'practice', 'reassessment')),
    duration_seconds INTEGER NOT NULL DEFAULT 300 CHECK (duration_seconds > 0),
    status           VARCHAR(20) NOT NULL DEFAULT 'published' CHECK (status IN ('draft', 'published', 'archived')),
    created_by       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_user_id   INTEGER REFERENCES users(id) ON DELETE CASCADE,
    parent_quiz_id   INTEGER REFERENCES quizzes(id) ON DELETE SET NULL,
    created_at       TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS questions (
    id              SERIAL PRIMARY KEY,
    material_id     INTEGER REFERENCES study_materials(id) ON DELETE SET NULL,
    quiz_id         INTEGER REFERENCES quizzes(id) ON DELETE SET NULL,
    question_text   TEXT NOT NULL,
    options_json    JSONB NOT NULL,
    correct_option  INTEGER NOT NULL CHECK (correct_option BETWEEN 0 AND 3),
    explanation     TEXT NOT NULL,
    difficulty      VARCHAR(10) NOT NULL CHECK (difficulty IN ('Easy', 'Medium', 'Hard')),
    concept         VARCHAR(120) NOT NULL,
    track           VARCHAR(30) NOT NULL CHECK (track IN ('academic', 'aptitude', 'reasoning', 'verbal', 'coding')),
    subject         VARCHAR(120) NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'approved', 'rejected', 'published')),
    reviewed_by     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS assessment_attempts (
    id                  SERIAL PRIMARY KEY,
    quiz_id             INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    student_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    attempt_mode        VARCHAR(20) NOT NULL DEFAULT 'assessment' CHECK (attempt_mode IN ('assessment', 'practice', 'reassessment')),
    started_at          TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    submitted_at        TIMESTAMP WITH TIME ZONE,
    auto_submitted      BOOLEAN NOT NULL DEFAULT FALSE,
    status              VARCHAR(20) NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'submitted')),
    score               DOUBLE PRECISION NOT NULL DEFAULT 0,
    max_score           DOUBLE PRECISION NOT NULL DEFAULT 0,
    accuracy_pct        DOUBLE PRECISION NOT NULL DEFAULT 0,
    correct_count       INTEGER NOT NULL DEFAULT 0,
    total_questions     INTEGER NOT NULL DEFAULT 0,
    time_taken_seconds  INTEGER NOT NULL DEFAULT 0,
    rank_snapshot       INTEGER
);

CREATE TABLE IF NOT EXISTS attempt_answers (
    id              SERIAL PRIMARY KEY,
    attempt_id      INTEGER NOT NULL REFERENCES assessment_attempts(id) ON DELETE CASCADE,
    question_id     INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    selected_option INTEGER CHECK (selected_option IS NULL OR (selected_option BETWEEN 0 AND 3)),
    is_correct      BOOLEAN NOT NULL DEFAULT FALSE,
    concept         VARCHAR(120) NOT NULL,
    difficulty      VARCHAR(10) NOT NULL CHECK (difficulty IN ('Easy', 'Medium', 'Hard'))
);

CREATE TABLE IF NOT EXISTS concept_mastery (
    id                      SERIAL PRIMARY KEY,
    student_id              INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    concept                 VARCHAR(120) NOT NULL,
    track                   VARCHAR(30) NOT NULL,
    subject                 VARCHAR(120) NOT NULL,
    total_attempted         INTEGER NOT NULL DEFAULT 0,
    correct_count           INTEGER NOT NULL DEFAULT 0,
    accuracy_pct            DOUBLE PRECISION NOT NULL DEFAULT 0,
    baseline_accuracy_pct   DOUBLE PRECISION,
    latest_reassessment_pct DOUBLE PRECISION,
    improvement_delta       DOUBLE PRECISION NOT NULL DEFAULT 0,
    is_weak                 BOOLEAN NOT NULL DEFAULT FALSE,
    last_updated            TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_student_concept_track UNIQUE (student_id, concept, track)
);

CREATE INDEX IF NOT EXISTS idx_questions_status_track ON questions(status, track);
CREATE INDEX IF NOT EXISTS idx_questions_quiz_id ON questions(quiz_id);
CREATE INDEX IF NOT EXISTS idx_attempts_quiz_student ON assessment_attempts(quiz_id, student_id);
CREATE INDEX IF NOT EXISTS idx_concept_mastery_student_weak ON concept_mastery(student_id, is_weak);
