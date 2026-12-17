# Architecture & Design — AI-Powered Instant Learning and Continuous Assessment System

**Project:** Batch 18 — Final-Year B.Tech CSE (AI & ML)  
**Core Cycle:** `Learn → Assess → Analyze → Practice → Reassess → Improve`

---

## 1. Proposed Folder Structure

```text
ai-continuous-assessment/
├── README.md
├── .env.example
├── docker-compose.yml
├── docs/
│   └── ARCHITECTURE.md
├── database/
│   └── schema.sql                  # Canonical PostgreSQL DDL
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── app/
│   │   ├── main.py                 # FastAPI entrypoint, CORS, startup init & seed
│   │   ├── config.py               # Environment settings & defaults
│   │   ├── database.py             # SQLAlchemy engine & session (SQLite default / PostgreSQL ready)
│   │   ├── models.py               # Relational ORM models
│   │   ├── schemas.py              # Pydantic API & strict LLM MCQ schemas
│   │   ├── security.py             # Password hashing & JWT authentication
│   │   ├── seed.py                 # Academic + CRT sample seed data
│   │   ├── services/
│   │   │   ├── ingestion.py        # Topic/Text, PDF, Image OCR/Vision extractor + cleaner/chunker
│   │   │   ├── llm_generator.py    # Prompt templates + Gemini/OpenAI JSON + deterministic fallback
│   │   │   ├── assessment_engine.py# Timed sessions, auto-submit, grading, explanations
│   │   │   └── analytics_engine.py # Leaderboards, class gaps, weak concepts, improvement deltas
│   │   └── routers/
│   │       ├── auth.py
│   │       ├── faculty.py
│   │       ├── assessments.py
│   │       └── student.py
│   └── tests/
│       └── test_api_flow.py
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tailwind.config.js
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── index.css
        ├── types/index.ts
        ├── api/client.ts
        ├── context/AuthContext.tsx
        ├── components/
        │   ├── Navbar.tsx
        │   ├── LearningLoopStepper.tsx
        │   ├── DifficultyBadge.tsx
        │   └── TimerBar.tsx
        └── pages/
            ├── LandingLoginPage.tsx
            ├── FacultyDashboard.tsx
            ├── StudentDashboard.tsx
            ├── QuizPlayerPage.tsx
            └── PracticeReassessPage.tsx
```

---

## 2. Database Schema (PostgreSQL / Relational Models)

| Table | Purpose | Key Columns |
| :--- | :--- | :--- |
| `users` | Faculty & Student accounts | `id`, `name`, `email`, `roll_no`, `password_hash`, `role` (`faculty` \| `student`), `department` |
| `study_materials` | Ingested lecture sources | `id`, `faculty_id`, `title`, `track`, `subject`, `source_type` (`topic` \| `text` \| `pdf` \| `image`), `raw_filename`, `extracted_text`, `cleaned_chunks_json` |
| `quizzes` | Published, practice & reassessment quizzes | `id`, `title`, `description`, `track`, `subject`, `quiz_type` (`standard` \| `practice` \| `reassessment`), `duration_seconds`, `status`, `created_by`, `target_user_id`, `parent_quiz_id` |
| `questions` | AI-generated & curated Question Bank | `id`, `material_id`, `quiz_id`, `question_text`, `options_json`, `correct_option`, `explanation`, `difficulty` (`Easy` \| `Medium` \| `Hard`), `concept`, `track`, `subject`, `status` (`draft` \| `approved` \| `rejected` \| `published`) |
| `assessment_attempts` | Timed quiz sessions & results | `id`, `quiz_id`, `student_id`, `attempt_mode`, `started_at`, `expires_at`, `submitted_at`, `auto_submitted`, `status`, `score`, `max_score`, `accuracy_pct`, `time_taken_seconds` |
| `attempt_answers` | Per-question student responses | `id`, `attempt_id`, `question_id`, `selected_option`, `is_correct`, `concept`, `difficulty` |
| `concept_mastery` | Per-student concept tracking & deltas | `id`, `student_id`, `concept`, `track`, `subject`, `total_attempted`, `correct_count`, `accuracy_pct`, `baseline_accuracy_pct`, `latest_reassessment_pct`, `improvement_delta`, `is_weak` |

---

## 3. API & Service Design

### Pipeline Layers
1. **Input & Content Understanding (`services/ingestion.py`)**
   - `Topic / Raw Text`: Direct text normalization.
   - `PDF`: Extracts page text via `pypdf` with fallback decoding.
   - `Image`: Uses Gemini Vision when `GEMINI_API_KEY` is configured, optional `pytesseract` if Tesseract binary is installed, and structured metadata/OCR fallback otherwise so uploads never crash.
   - **Cleaning & Chunking**: Strips artifacts/extra whitespace and splits into overlapping semantic chunks for LLM context selection.

2. **AI / Question Generation (`services/llm_generator.py`)**
   - Prompt template enforces strict JSON schema:
     `{ "question": str, "options": [str, str, str, str], "correct_option": int(0..3), "explanation": str, "difficulty": "Easy"|"Medium"|"Hard", "concept": str, "track": str }`
   - Supports **Google Gemini** (`google-genai`), **OpenAI** (REST), and an **Intelligent Rule/NLP Fallback Generator** that extracts key sentences, terms, and domain concepts from the ingested material when no API key is present.

3. **Faculty Review Gate & Question Bank (`routers/faculty.py`)**
   - Generated questions enter as `draft`.
   - Faculty can edit text/options/answer/explanation/difficulty/concept, then `approve`, `reject`, or `publish` into a timed quiz.

4. **Timed Assessment, Analytics & Reassessment (`services/assessment_engine.py`, `services/analytics_engine.py`)**
   - Server sets `expires_at = started_at + duration_seconds` and enforces auto-submit on timeout.
   - Grading updates `attempt_answers`, `assessment_attempts`, and `concept_mastery`.
   - Weak concepts (`accuracy_pct < 65%`) trigger **Targeted Practice** and **Reassessment** quizzes, computing `improvement_delta = latest_reassessment_pct - baseline_accuracy_pct`.
