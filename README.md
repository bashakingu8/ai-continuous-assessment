# AI-Powered Instant Learning and Continuous Assessment System for Education

**Batch 18 — Final-Year B.Tech CSE (AI & ML) Project**  
*Narayana Engineering College, Gudur*

Implements the continuous learning loop:  
**Learn → Assess → Analyze → Practice → Reassess → Improve**

---

## Key Capabilities

### Faculty Workflow
- **Multi-Source Content Ingestion:** Enter a topic or raw lecture notes, upload a PDF document, or upload an image (OCR / Gemini Vision extraction with automatic cleaning and chunking).
- **Academic & CRT Tracks:** Supports Academic subjects (e.g., Machine Learning, DBMS) and CRT areas (`Aptitude`, `Reasoning`, `Verbal`, `Coding`).
- **AI Difficulty Engine:** Generates structured JSON MCQs tagged `Easy`, `Medium`, and `Hard` with options, correct answer, explanation, and target `concept`. Includes a built-in deterministic NLP fallback so generation works even without external API keys.
- **Faculty Review Gate:** Edit, approve, reject, or publish draft questions into the Question Bank and launch timed quizzes.
- **Class Analytics:** Monitor class scores, quiz completion, difficulty performance, and concept-level learning gaps.

### Student Workflow
- **Timed & Competitive Assessments:** Live countdown timer, server-validated expiry, automatic submission on timeout, instant scoring, global/quiz leaderboards, and detailed explanations.
- **Weak-Concept Detection:** Pinpoints concepts below mastery threshold (`< 65%` accuracy) across topics and difficulty levels.
- **Targeted Practice & Reassessment:** Generates focused practice sets on weak concepts followed by reassessment quizzes that track pre/post improvement deltas.

---

## Quick Start (Zero-Config Local Run)

The system runs end-to-end immediately with SQLite and built-in fallback AI generation + sample seed data.

### 1. Backend Setup
```bash
cd backend
pip install -r requirements.txt
# Optional: copy .env.example to .env and add GEMINI_API_KEY or OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000
```
API docs will be available at `http://localhost:8000/docs`.

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### 3. Demo Accounts (Pre-seeded)
| Role | Email | Password |
| :--- | :--- | :--- |
| **Faculty** | `faculty@nec.edu.in` | `faculty123` |
| **Student 1** | `chetan@nec.edu.in` (`23F11A3338`) | `student123` |
| **Student 2** | `arshad@nec.edu.in` (`23F11A3348`) | `student123` |
| **Student 3** | `santhosh@nec.edu.in` (`23F11A3323`) | `student123` |

---

## Switching to PostgreSQL (Optional)
1. Start PostgreSQL (e.g. `docker compose up -d`).
2. Install the PostgreSQL driver: `pip install psycopg[binary]`.
3. Set `DATABASE_URL=postgresql+psycopg://edupulse:edupulse_pass@localhost:5432/edupulse_db` in `backend/.env`.

---

## One-Click Cloud Deployment (Shareable Link for Friends)
This repository includes a `render.yaml` Blueprint that builds the React frontend and serves the full-stack app from FastAPI on a single public HTTPS URL:
1. Open [Render Blueprint Deploy](https://render.com/deploy?repo=https://github.com/bashakingu8/ai-continuous-assessment).
2. Sign in with GitHub (`bashakingu8`) and click **Apply** — Render builds and launches `edupulse-ai-batch18` automatically.

---

## Running Tests
```bash
cd backend
pytest -v
```
