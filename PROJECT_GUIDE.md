# Complete Project & Demonstration Guide — EduPulse AI (Batch 18)

**Project Title:** AI-Powered Instant Learning and Continuous Assessment System for Education  
**Program:** Final-Year B.Tech CSE (AI & ML) — Batch 18, Narayana Engineering College, Gudur  
**Core Learning Loop:** `Learn → Assess → Analyze → Practice → Reassess → Improve`

---

## 1. Where to Open the Project

| Mode | URL | Notes |
| :--- | :--- | :--- |
| **Public Live Link (Internet / Mobile Data)** | `https://edupulse-ai-batch18.onrender.com` | Works from any phone/laptop anywhere. *(On Render free tier, if idle for 15+ min, first open takes ~30–50s to wake up.)* |
| **Local PC (Frontend UI)** | `http://localhost:5173` | Fastest for classroom/lab demos on your laptop. |
| **Same-Wi-Fi Phone Access** | `http://<YOUR_PC_IP>:5173` *(e.g. `http://192.168.1.6:5173`)* | Works when backend runs with `--host 0.0.0.0` and frontend runs with `--host 0.0.0.0`. |
| **Local Backend API & Swagger Docs** | `http://127.0.0.1:8000/docs` | Interactive FastAPI endpoint explorer. |
| **GitHub Repository** | `https://github.com/bashakingu8/ai-continuous-assessment` | Full source code & deployment configs. |

---

## 2. Login Credentials & Creating Accounts

### A. Pre-Seeded Accounts (Ready for Immediate Demonstration)

#### Teacher / Faculty Login (Use this to create & publish quizzes)
| Field | Value |
| :--- | :--- |
| **Name** | Dr. Priya Sharma (Faculty) |
| **Faculty ID** | `FAC-AIML-01` |
| **Email (Login ID)** | `faculty@nec.edu.in` |
| **Password** | `faculty123` |

#### Student Logins (Batch 18)
| Student Name | Roll No | Email (Login ID) | Password | Pre-Seeded State |
| :--- | :--- | :--- | :--- | :--- |
| **Padidam Chenchu Chetan** | `23F11A3338` | `chetan@nec.edu.in` | `student123` | Has baseline ML quiz attempt (`50%`) with weak concepts (`Bias-Variance Tradeoff`, `Gradient Descent`) ready to demonstrate **Practice & Reassess**. |
| **Shaik Arshad Basha** | `23F11A3348` | `arshad@nec.edu.in` | `student123` | Baseline ML attempt (`83.33%`, Rank `#1` initially). |
| **Karnati Venkat Santhosh Reddy** | `23F11A3323` | `santhosh@nec.edu.in` | `student123` | Baseline ML attempt (`66.67%`, Rank `#2` initially). |

> **Shortcut:** On the login screen, the **Instant Demo Access** buttons (`Faculty Portal`, `Student (Chetan)`, `Student (Arshad)`, `Student (Santhosh)`) log you in with 1 click without typing credentials.

---

### B. How to Sign In Manually
1. Open the app URL (e.g., `https://edupulse-ai-batch18.onrender.com` or `http://localhost:5173`).
2. Make sure the **Sign In** tab is selected at the top of the card on the right.
3. Enter **Email Address** (e.g., `faculty@nec.edu.in`) and **Password** (e.g., `faculty123`).
4. Click **Sign In**.
   - Faculty accounts open **Faculty Command Center**.
   - Student accounts open **Student Dashboard**.

---

### C. How to Create a New Teacher or Student Account
1. On the login card, click the **Create Account** tab.
2. Fill in the form:
   - **Full Name:** Minimum 2 characters (e.g., `K. Ravi Kumar`).
   - **Role:** Select **`Student`** or **`Faculty`**.
   - **Roll No / ID:** Optional identifier (e.g., `23F11A3350` for students, `FAC-02` for faculty).
   - **Email Address:** Must be unique (automatically lowercased).
   - **Password:** Minimum 6 characters.
3. Click **Create Account**.
4. You are immediately signed in with a JWT token and routed to your role's dashboard.
5. To switch users later on the same browser, click **Sign Out** in the top-right corner.

---

## 3. How the Faculty (Teacher) Portal Works — Step by Step

After signing in as Faculty (`faculty@nec.edu.in` / `faculty123`), you see **4 workflow tabs** at the top of the **Faculty Command Center**:

### Tab 1: `1. Ingest & AI Generate`
This is the **Learn → Content Understanding → Question Generation** stage.

1. **Select Input Source:**
   - **Topic:** Enter a short topic name (e.g., `Decision Trees and Entropy`).
   - **Raw Text:** Paste lecture notes, paragraphs, or study material (or see ready-to-copy samples in `maters list.txt`).
   - **PDF Doc:** Upload a `.pdf` lecture document (up to `15 MB`, selectable text extracted page-by-page via `pypdf`).
   - **Image OCR:** Upload a whiteboard/slide photo (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, up to `15 MB`). Uses Gemini Vision if `GEMINI_API_KEY` is configured, local `pytesseract` if installed, or Pillow metadata + your optional Topic Hint offline.
2. **Enter Metadata:**
   - **Lecture / Material Title:** e.g., `Lecture 05: Decision Trees & Bagging`.
   - **Track Mode:** Choose one of:
     - `Academic Subject`
     - `CRT: Aptitude`
     - `CRT: Reasoning`
     - `CRT: Verbal`
     - `CRT: Coding`
   - **Subject Name:** e.g., `Machine Learning`, `DBMS`, `CRT Logical Reasoning`.
3. **Configure Difficulty Engine Calibration:**
   - Set exact counts for **Easy** (`1 pt`), **Medium** (`2 pts`), and **Hard** (`3 pts`) MCQs.
4. **Click `Extract, Clean & Generate Draft MCQs`:**
   - **Backend Processing:** Cleans whitespace/page-number noise → splits into overlapping 900-character semantic chunks → invokes Gemini/OpenAI (if API key is set) or the **Offline Smart Generator** → validates strict JSON (`question`, 4 `options`, `correct_option`, `explanation`, `difficulty`, `concept`, `track`) → saves questions with status **`draft`**.
   - **Right Panel (`Content Understanding Pipeline`):** Shows the extraction method used, number of chunks, and cleaned text preview.
   - Automatically switches you to **Tab 2 (`2. Review Gate`)**, filtered specifically to your newly generated material.

---

### Tab 2: `2. Review Gate`
Students **never** see draft questions until the faculty reviews and publishes them here.

1. **Navigation & Filters:**
   - **`← Back to Ingest & Generate`** returns to Tab 1.
   - **AI Engine Indicator:** Displays whether `Offline Smart Bank` or live `gemini` / `openai` generated the questions.
   - **Material Filter Chip:** Shows `Filtered: "<Your Material Title>" • Show All Materials` so unrelated older drafts do not clutter your screen.
   - **Filter Queue:** `Draft (Needs Review)`, `Approved (Ready to Publish)`, `Published`, `Rejected`, `All Statuses`.
   - **Filter Track:** Filter by `All Tracks`, `Academic`, `CRT: Aptitude`, `CRT: Reasoning`, `CRT: Verbal`, or `CRT: Coding`.
2. **Review & Edit Questions:**
   - **Edit:** Modify the question text, all 4 options, the correct answer radio button, concept tag, difficulty (`Easy`/`Medium`/`Hard`), or explanation, then click **Save Changes**.
   - **Approve:** Marks the question `approved` for the Question Bank.
   - **Reject:** Marks the question `rejected` (cannot be published into quizzes).
3. **Publish a Timed Quiz:**
   - Newly generated drafts are pre-selected (or use checkboxes / **`Select All Visible`** / **`Clear Selection`**).
   - Enter **New Quiz Title** and **Duration (mins)** (e.g., `5`).
   - Click **`Publish Timed Quiz (N selected)`**.
   - *Note:* If you select a question that already belongs to an earlier quiz, the backend **clones** it into the new quiz so existing quizzes keep all their questions intact.

---

### Tab 3: `3. Published Quizzes`
- Displays every published standard quiz with its Track badge, `PUBLISHED` status, subject, total questions, timer duration, and student submission count.
- Click **`← Back to Review Gate`** to return to Tab 2.

---

### Tab 4: `4. Class Analytics`
Real-time classroom comprehension dashboard aggregated across all student submissions:
- **KPI Cards:** `Enrolled Students`, `Published Quizzes`, `Total Submissions`, `Class Avg Accuracy`.
- **Class Concept Gaps (Lowest Accuracy First):** Lists concepts sorted from weakest to strongest, showing class accuracy `%` and count of weak students (`< 65%` accuracy). Red bars indicate concepts needing immediate classroom revision.
- **Accuracy by Difficulty Engine Tier:** Separate accuracy rates across `Easy`, `Medium`, and `Hard` questions.
- **Quiz Completion:** Unique students attempted, completion rate `%`, and average accuracy `%` per published quiz.
- Click **`← Back to Published Quizzes`** to go back one step.

---

## 4. How the Student Portal Works — Step by Step

Sign in as a student (e.g., `chetan@nec.edu.in` / `student123`, or a newly registered student account).

### Continuous Learning Cycle Banner & KPIs
At the top of the dashboard:
- **Continuous Learning Cycle Stepper:** Highlights your current stage (`Learn → Assess → Analyze → Practice → Reassess → Improve`) and shows a **Recommended Next Step** banner with a quick action button.
- **4 KPI Cards:**
  1. **Overall Accuracy** across all submitted attempts.
  2. **Competitive Rank** (`#rank / total ranked students` on the global leaderboard).
  3. **Weak Concepts Detected** (number of concepts below `65%` accuracy).
  4. **Improvement Delta** (average change from initial baseline accuracy to latest reassessment).

---

### Tab 1: `Timed Assessments` (Assess)
1. Filter quizzes by track (`All Tracks`, `Academic`, `CRT: Aptitude`, `CRT: Reasoning`, `CRT: Verbal`, `CRT: Coding`).
2. Click **`Start Quiz`** on any published assessment.
3. **Inside the Timed Quiz Player:**
   - The server records `started_at` and computes `expires_at = started_at + duration_seconds`. Correct answers and explanations are **never** sent to the browser during the attempt.
   - The **Assessment Timer** bar counts down live and turns red/pulsing in the last 30 seconds.
   - If time reaches `00:00`, the quiz **auto-submits** automatically (`auto_submitted = true`).
   - Need to leave? Click **`← Back to Dashboard`** (confirms before leaving).
   - Otherwise, select answers (`A`–`D`) and click **`Submit Assessment`**.
4. **Instant Results & Feedback Screen:**
   - Shows **Accuracy %**, **Quiz Rank** (`#rank / total participants`), completion time, and `Auto-Submitted on Timeout` badge (if timed out).
   - **Weak Concepts Detected:** Lists any concepts from this quiz where accuracy was `< 65%`.
   - **Concept Accuracy Breakdown** & **Quiz Leaderboard**.
   - **Detailed Question Explanations:** Green highlights the correct option, red highlights a wrong selection, and displays the faculty/AI explanation below every question.
   - Direct 1-click buttons to continue the loop: **`Targeted Practice`** and **`Reassess Now`**.

---

### Tab 2: `Concept Mastery & Gaps` (Analyze)
- Shows every tracked concept with accuracy bar, correct/total counts, **Weak** vs **Mastered** indicator (`< 65%` threshold), and **Improvement Delta** badge (e.g., `+25% delta`).
- **Recent Attempts** panel lets you click **Review** on any past quiz, practice, or reassessment attempt to re-inspect explanations.

---

### Tab 3: `Targeted Practice & Reassess` (Practice → Reassess → Improve)
1. Select one or more concept chips (your weak concepts are pre-selected automatically).
2. Click **`Start Targeted Practice Set`** to generate a focused 4-question drill targeting those exact concepts (reusing bank questions + generating fresh reinforcement questions).
3. After practicing and reading explanations, click **`Take Reassessment Quiz (Measure Delta)`**.
4. When you submit a Reassessment quiz, the analytics engine updates:
   - Weighted mastery: `0.3 * cumulative_accuracy + 0.7 * reassessment_accuracy`
   - **`improvement_delta = latest_reassessment_pct - baseline_accuracy_pct`**
   - If your reassessment accuracy is `>= 65%`, the concept is cleared from **Weak Concepts**!

---

### Tab 4: `Leaderboard`
- Ranks all students across standard assessments by:
  1. Highest difficulty-weighted **Score** (`Easy = 1`, `Medium = 2`, `Hard = 3`)
  2. Highest **Average Accuracy %**
  3. Fastest **Completion Time**

---

## 5. Step-by-Step Script for Your Final-Year Project Demo (5 Minutes)

Use **two browsers** (e.g., Chrome/Edge as **Faculty**, Brave or your **Phone** as **Student**):

1. **Login Screen (30 sec):**
   - Point out the Batch 18 header and the 6-stage `Learn → Assess → Analyze → Practice → Reassess → Improve` architecture.
   - In Browser 1, click **Faculty Portal** (`faculty@nec.edu.in`).
   - In Browser 2 (or your Phone), open the same URL and click **Create Account → Student** (or **Student (Chetan)**).
2. **Faculty Instant Generation & Review Gate (90 sec):**
   - In Tab 1 (`1. Ingest & AI Generate`), choose **Raw Text**, pick a sample from `maters list.txt` (e.g., `[1] Decision Trees` or `[8] CRT Logical Reasoning`), set `Easy=2, Medium=2, Hard=1`, and click **Extract, Clean & Generate Draft MCQs**.
   - Show the **Content Understanding Pipeline** (cleaned text + chunks).
   - In Tab 2 (`2. Review Gate`), show how faculty can **Edit**, **Approve**, or **Reject** questions before students see them. Click **Publish Timed Quiz**.
3. **Student Timed Assessment (90 sec):**
   - Refresh Browser 2 / Phone → open **Timed Assessments** → click **Start Quiz** on the quiz you just published.
   - Answer some questions right and intentionally miss 1–2 concepts, then click **Submit Assessment**.
   - Show instant **Score**, **Rank**, **Weak Concepts Detected**, and **Detailed Question Explanations**.
4. **Targeted Practice → Reassessment → Improvement Delta (60 sec):**
   - Click **Targeted Practice** from the results screen, complete the drill, then click **Reassess Now** and score higher.
   - Open **Concept Mastery & Gaps** to show the positive **`+delta`** and cleared weak concept.
5. **Faculty Live Class Analytics (30 sec):**
   - Switch back to Browser 1 → **Tab 4 (`4. Class Analytics`)** → show the updated class average accuracy, concept gap bars, and difficulty breakdown.

---

## 6. Running Locally & Optional Upgrades

### Start Locally from `E:\BASHA\11_projects\final year project`
**Terminal 1 (Backend):**
```powershell
cd "E:\BASHA\11_projects\final year project\backend"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```
**Terminal 2 (Frontend):**
```powershell
cd "E:\BASHA\11_projects\final year project\frontend"
npm run dev -- --host 0.0.0.0 --port 5173
```

### Enable Live Gemini AI & Vision OCR (Optional)
Create `backend\.env` (copy from `backend\.env.example`) and add:
```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_google_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
```
*(Restart `uvicorn` — or add `GEMINI_API_KEY` in Render's **Environment** tab for the live cloud deployment.)*

### Run Automated End-to-End Verification Tests
```powershell
cd "E:\BASHA\11_projects\final year project\backend"
python -m pytest tests/test_api_flow.py -v
```
