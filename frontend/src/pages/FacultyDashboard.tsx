import { useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  BarChart3,
  Check,
  CheckCircle2,
  Edit3,
  FileText,
  Image as ImageIcon,
  Layers,
  PlusCircle,
  Send,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "../api/client";
import { DifficultyBadge, TrackBadge } from "../components/DifficultyBadge";
import type {
  DifficultyType,
  FacultyAnalyticsData,
  MaterialIngestOut,
  QuestionItem,
  QuizSummary,
  TrackType,
} from "../types";

type FacultyTab = "ingest" | "review" | "quizzes" | "analytics";

export function FacultyDashboard() {
  const [tab, setTab] = useState<FacultyTab>("ingest");
  const [banner, setBanner] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  // Ingestion & Generation state
  const [sourceType, setSourceType] = useState<"topic" | "text" | "pdf" | "image">("text");
  const [title, setTitle] = useState("Lecture: Decision Trees & Entropy");
  const [track, setTrack] = useState<TrackType>("academic");
  const [subject, setSubject] = useState("Machine Learning");
  const [topicOrText, setTopicOrText] = useState(
    "Decision Trees split data recursively using impurity measures like Gini Impurity and Information Gain (Entropy). Pruning prevents overfitting by removing low-gain branches. Random Forests combine multiple decision trees via bagging to reduce variance."
  );
  const [file, setFile] = useState<File | null>(null);
  const [easyCount, setEasyCount] = useState(2);
  const [mediumCount, setMediumCount] = useState(2);
  const [hardCount, setHardCount] = useState(1);
  const [ingested, setIngested] = useState<MaterialIngestOut | null>(null);
  const [generating, setGenerating] = useState(false);

  // Review Queue state
  const [questions, setQuestions] = useState<QuestionItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("draft");
  const [trackFilter, setTrackFilter] = useState<string>("all");
  const [materialFilter, setMaterialFilter] = useState<{ id: number; title: string } | null>(null);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editDraft, setEditDraft] = useState<{
    question_text: string;
    options: string[];
    correct_option: number;
    explanation: string;
    difficulty: DifficultyType;
    concept: string;
  } | null>(null);

  // Publish quiz form
  const [quizTitle, setQuizTitle] = useState("");
  const [quizDurationMins, setQuizDurationMins] = useState(5);

  // Quizzes & Analytics
  const [quizzes, setQuizzes] = useState<QuizSummary[]>([]);
  const [analytics, setAnalytics] = useState<FacultyAnalyticsData | null>(null);
  const [llmMode, setLlmMode] = useState<string>("checking...");

  useEffect(() => {
    api
      .health()
      .then((d) => setLlmMode(d.llm_mode || "intelligent-fallback"))
      .catch(() => setLlmMode("intelligent-fallback"));
  }, []);

  const loadQueue = async (
    overrideStatus?: string,
    overrideTrack?: string,
    overrideMaterialId?: number | null
  ) => {
    try {
      const st = overrideStatus ?? statusFilter;
      const tr = overrideTrack ?? trackFilter;
      const mat = overrideMaterialId !== undefined ? overrideMaterialId : materialFilter?.id ?? null;
      const data = await api.getReviewQueue(st, tr, mat);
      setQuestions(data);
    } catch (e) {
      setBanner({ type: "err", text: e instanceof Error ? e.message : "Failed to load queue" });
    }
  };

  const loadQuizzes = async () => {
    try {
      setQuizzes(await api.listFacultyQuizzes());
    } catch {
      // ignore
    }
  };

  const loadAnalytics = async () => {
    try {
      setAnalytics(await api.getFacultyAnalytics());
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadQueue();
    loadQuizzes();
    loadAnalytics();
  }, []);

  useEffect(() => {
    loadQueue();
  }, [statusFilter, trackFilter, materialFilter]);

  const handleIngestAndGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);
    setGenerating(true);
    try {
      const fd = new FormData();
      fd.append("source_type", sourceType);
      fd.append("title", title);
      fd.append("track", track);
      fd.append("subject", subject);
      fd.append("topic_or_text", topicOrText);
      if (file) {
        fd.append("file", file);
      }

      const material = await api.ingestMaterial(fd);
      setIngested(material);

      const genRes = await api.generateQuestions({
        material_id: material.id,
        track,
        subject,
        easy_count: easyCount,
        medium_count: mediumCount,
        hard_count: hardCount,
      });

      setBanner({
        type: "ok",
        text: `Ingested (${material.extraction_method}) and generated ${genRes.generated_count} structured MCQs via ${genRes.engine_used}. Review them below!`,
      });
      setMaterialFilter({ id: material.id, title: material.title });
      setTrackFilter("all");
      setStatusFilter("draft");
      setSelectedIds(genRes.questions.map((q) => q.id));
      await loadQueue("draft", "all", material.id);
      setTab("review");
      setQuizTitle(`${title} — Instant Quiz`);
    } catch (err) {
      setBanner({
        type: "err",
        text: err instanceof Error ? err.message : "Ingestion/Generation failed",
      });
    } finally {
      setGenerating(false);
    }
  };

  const handleDecision = async (id: number, decision: "approve" | "reject" | "publish" | "draft") => {
    try {
      await api.decideQuestion(id, decision);
      await loadQueue();
      await loadAnalytics();
    } catch (err) {
      setBanner({ type: "err", text: err instanceof Error ? err.message : "Update failed" });
    }
  };

  const startEditing = (q: QuestionItem) => {
    setEditingId(q.id);
    setEditDraft({
      question_text: q.question_text,
      options: [...q.options],
      correct_option: q.correct_option,
      explanation: q.explanation,
      difficulty: q.difficulty,
      concept: q.concept,
    });
  };

  const saveEdit = async (id: number) => {
    if (!editDraft) return;
    try {
      await api.updateQuestion(id, editDraft);
      setEditingId(null);
      setEditDraft(null);
      await loadQueue();
      setBanner({ type: "ok", text: `Updated Question #${id}.` });
    } catch (err) {
      setBanner({ type: "err", text: err instanceof Error ? err.message : "Save failed" });
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handlePublishQuiz = async () => {
    const chosen = questions.filter((q) => selectedIds.includes(q.id));
    if (chosen.length === 0) {
      setBanner({ type: "err", text: "Select at least one visible approved/draft question to publish." });
      return;
    }
    const first = chosen[0];
    try {
      const created = await api.createQuiz({
        title: quizTitle.trim() || `${first.subject} Instant Assessment`,
        description: `Faculty-curated timed assessment covering ${Array.from(
          new Set(chosen.map((q) => q.concept))
        ).join(", ")}.`,
        track: first.track,
        subject: first.subject,
        duration_seconds: Math.max(60, quizDurationMins * 60),
        question_ids: chosen.map((q) => q.id),
        publish_immediately: true,
      });
      setSelectedIds([]);
      setQuizTitle("");
      await loadQueue();
      await loadQuizzes();
      await loadAnalytics();
      setBanner({
        type: "ok",
        text: `Published "${created.title}" with ${created.question_count} questions! Students can take it now.`,
      });
      setTab("quizzes");
    } catch (err) {
      setBanner({ type: "err", text: err instanceof Error ? err.message : "Publish failed" });
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
      {/* Top Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Faculty Command Center</h1>
          <p className="text-sm text-slate-500">
            Ingest materials, review AI-generated MCQs, publish timed quizzes, and inspect class learning gaps.
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5 rounded-2xl border border-slate-200 bg-white p-1.5 shadow-sm">
          {[
            { id: "ingest", label: "1. Ingest & AI Generate", icon: Sparkles },
            { id: "review", label: "2. Review Gate", icon: Layers },
            { id: "quizzes", label: "3. Published Quizzes", icon: Send },
            { id: "analytics", label: "4. Class Analytics", icon: BarChart3 },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id as FacultyTab)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </button>
            );
          })}
        </div>
      </div>

      {banner && (
        <div
          className={`flex items-center justify-between rounded-2xl border px-4 py-3 text-sm ${
            banner.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          <div className="flex items-center gap-2">
            {banner.type === "ok" ? (
              <CheckCircle2 className="h-4 w-4 shrink-0" />
            ) : (
              <AlertCircle className="h-4 w-4 shrink-0" />
            )}
            <span>{banner.text}</span>
          </div>
          <button onClick={() => setBanner(null)} className="text-xs font-semibold underline">
            Dismiss
          </button>
        </div>
      )}

      {/* TAB 1: INGEST & GENERATE */}
      {tab === "ingest" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <form onSubmit={handleIngestAndGenerate} className="card-surface space-y-5 p-6 lg:col-span-7">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-slate-900">
                Input Source &amp; Difficulty Engine
              </h2>
              <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
                Structured JSON Output
              </span>
            </div>

            {/* Source Type Selector */}
            <div className="grid grid-cols-4 gap-2">
              {[
                { id: "topic", label: "Topic", icon: Sparkles },
                { id: "text", label: "Raw Text", icon: FileText },
                { id: "pdf", label: "PDF Doc", icon: Upload },
                { id: "image", label: "Image OCR", icon: ImageIcon },
              ].map((src) => {
                const Icon = src.icon;
                const active = sourceType === src.id;
                return (
                  <button
                    key={src.id}
                    type="button"
                    onClick={() => {
                      setSourceType(src.id as typeof sourceType);
                      setFile(null);
                    }}
                    className={`flex flex-col items-center gap-1 rounded-xl border p-3 text-xs font-semibold transition ${
                      active
                        ? "border-indigo-500 bg-indigo-50 text-indigo-800"
                        : "border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {src.label}
                  </button>
                );
              })}
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Lecture / Material Title
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Track Mode
                </label>
                <select
                  value={track}
                  onChange={(e) => setTrack(e.target.value as TrackType)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                >
                  <option value="academic">Academic Subject</option>
                  <option value="aptitude">CRT: Aptitude</option>
                  <option value="reasoning">CRT: Reasoning</option>
                  <option value="verbal">CRT: Verbal</option>
                  <option value="coding">CRT: Coding</option>
                </select>
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Subject Name
              </label>
              <input
                type="text"
                required
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g., Machine Learning, DBMS, CRT Quantitative Aptitude"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
              />
            </div>

            {(sourceType === "topic" || sourceType === "text" || sourceType === "image") && (
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  {sourceType === "topic"
                    ? "Enter Topic Prompt"
                    : sourceType === "image"
                    ? "Optional Topic Hint (alongside image OCR)"
                    : "Paste Lecture Notes / Study Material"}
                </label>
                <textarea
                  rows={sourceType === "topic" ? 2 : 5}
                  required={sourceType !== "image"}
                  value={topicOrText}
                  onChange={(e) => setTopicOrText(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500"
                />
              </div>
            )}

            {(sourceType === "pdf" || sourceType === "image") && (
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Upload {sourceType === "pdf" ? "PDF Document (.pdf)" : "Board / Slide Image (.png, .jpg)"}
                </label>
                <input
                  type="file"
                  required
                  accept={sourceType === "pdf" ? ".pdf" : ".png,.jpg,.jpeg,.webp,.bmp"}
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="w-full rounded-xl border border-dashed border-slate-300 bg-slate-50 px-3.5 py-3 text-sm"
                />
              </div>
            )}

            {/* Difficulty Engine Allocation */}
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-600">
                Difficulty Engine Calibration (MCQs to Generate)
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-emerald-700">Easy</label>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    value={easyCount}
                    onChange={(e) => setEasyCount(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-amber-700">Medium</label>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    value={mediumCount}
                    onChange={(e) => setMediumCount(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-rose-700">Hard</label>
                  <input
                    type="number"
                    min={0}
                    max={10}
                    value={hardCount}
                    onChange={(e) => setHardCount(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
              </div>
            </div>

            <button
              type="submit"
              disabled={generating}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
            >
              <Sparkles className="h-4 w-4" />
              {generating
                ? "Processing Content & Generating MCQs..."
                : "Extract, Clean & Generate Draft MCQs"}
            </button>
          </form>

          {/* Right Pipeline Preview */}
          <div className="space-y-4 lg:col-span-5">
            <div className="card-surface p-6">
              <h3 className="mb-2 text-base font-bold text-slate-900">
                Content Understanding Pipeline
              </h3>
              <p className="mb-4 text-xs text-slate-500">
                Every upload passes through modular extraction, whitespace/noise cleaning, and overlapping chunking before structured LLM generation.
              </p>
              {ingested ? (
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="rounded-full bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-700">
                      Method: {ingested.extraction_method}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-1 font-semibold text-slate-700">
                      Chunks: {ingested.chunks.length}
                    </span>
                  </div>
                  <div className="max-h-64 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
                    {ingested.extracted_text}
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
                  Submit a topic, lecture text, PDF, or image to inspect the cleaned text and semantic chunks here.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: FACULTY REVIEW GATE */}
      {tab === "review" && (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => setTab("ingest")}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Ingest &amp; Generate
            </button>
            <div className="text-xs text-slate-500">
              AI Engine:{" "}
              <strong className="text-slate-700">
                {llmMode === "intelligent-fallback"
                  ? "Offline Smart Bank (Add GEMINI_API_KEY in backend/.env for live LLM)"
                  : llmMode}
              </strong>
            </div>
          </div>

          <div className="rounded-2xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-xs text-indigo-950">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <strong>What is this step?</strong> These are <strong>draft MCQ questions</strong>{" "}
                generated for you to review before students see them. Check the boxes of questions
                you want in your quiz, edit or reject any you don&apos;t want, then click{" "}
                <strong>Publish Timed Quiz</strong>.
              </div>
              {materialFilter && (
                <button
                  type="button"
                  onClick={() => {
                    setMaterialFilter(null);
                    setSelectedIds([]);
                  }}
                  className="rounded-lg border border-indigo-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                >
                  Filtered: &ldquo;{materialFilter.title}&rdquo; • Show All Materials
                </button>
              )}
            </div>
          </div>

          {/* Publish Selected Bar */}
          <div className="card-surface flex flex-wrap items-end justify-between gap-4 p-5">
            <div className="flex flex-wrap items-center gap-3">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Filter Queue
                </label>
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold"
                >
                  <option value="all">All Statuses</option>
                  <option value="draft">Draft (Needs Review)</option>
                  <option value="approved">Approved (Ready to Publish)</option>
                  <option value="published">Published</option>
                  <option value="rejected">Rejected</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Filter Track
                </label>
                <select
                  value={trackFilter}
                  onChange={(e) => setTrackFilter(e.target.value)}
                  className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold"
                >
                  <option value="all">All Tracks</option>
                  <option value="academic">Academic</option>
                  <option value="aptitude">CRT: Aptitude</option>
                  <option value="reasoning">CRT: Reasoning</option>
                  <option value="verbal">CRT: Verbal</option>
                  <option value="coding">CRT: Coding</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  New Quiz Title
                </label>
                <input
                  type="text"
                  value={quizTitle}
                  onChange={(e) => setQuizTitle(e.target.value)}
                  placeholder="e.g., Lecture 05 Instant Quiz"
                  className="w-60 rounded-xl border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">
                  Duration (mins)
                </label>
                <input
                  type="number"
                  min={1}
                  max={120}
                  value={quizDurationMins}
                  onChange={(e) => setQuizDurationMins(Number(e.target.value))}
                  className="w-24 rounded-xl border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  const selectable = questions
                    .filter((q) => q.status !== "rejected")
                    .map((q) => q.id);
                  setSelectedIds(
                    selectedIds.length === selectable.length ? [] : selectable
                  );
                }}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                {selectedIds.length > 0 ? "Clear Selection" : "Select All Visible"}
              </button>
              <button
                onClick={handlePublishQuiz}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700"
              >
                <PlusCircle className="h-4 w-4" />
                Publish Timed Quiz ({selectedIds.length} selected)
              </button>
            </div>
          </div>

          {/* Question Cards */}
          <div className="space-y-3">
            {questions.map((q) => {
              const isEditing = editingId === q.id && editDraft;
              const isSelected = selectedIds.includes(q.id);
              return (
                <div
                  key={q.id}
                  className={`card-surface p-5 transition ${
                    isSelected ? "ring-2 ring-indigo-500" : ""
                  }`}
                >
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      {q.status !== "rejected" && (
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => toggleSelect(q.id)}
                          className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                        />
                      )}
                      <span className="text-xs font-bold text-slate-400">#{q.id}</span>
                      <DifficultyBadge difficulty={q.difficulty} />
                      <TrackBadge track={q.track} />
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        Concept: {q.concept}
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                          q.status === "published"
                            ? "bg-emerald-100 text-emerald-800"
                            : q.status === "approved"
                            ? "bg-blue-100 text-blue-800"
                            : q.status === "rejected"
                            ? "bg-rose-100 text-rose-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {q.status}
                      </span>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => (isEditing ? setEditingId(null) : startEditing(q))}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        {isEditing ? "Cancel" : "Edit"}
                      </button>
                      <button
                        onClick={() => handleDecision(q.id, "approve")}
                        className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Approve
                      </button>
                      <button
                        onClick={() => handleDecision(q.id, "reject")}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Reject
                      </button>
                    </div>
                  </div>

                  {isEditing && editDraft ? (
                    <div className="space-y-3 rounded-xl bg-slate-50 p-4">
                      <textarea
                        rows={2}
                        value={editDraft.question_text}
                        onChange={(e) =>
                          setEditDraft({ ...editDraft, question_text: e.target.value })
                        }
                        className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-sm"
                      />
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        {editDraft.options.map((opt, idx) => (
                          <div key={idx} className="flex items-center gap-2">
                            <input
                              type="radio"
                              name={`correct-${q.id}`}
                              checked={editDraft.correct_option === idx}
                              onChange={() =>
                                setEditDraft({ ...editDraft, correct_option: idx })
                              }
                            />
                            <input
                              type="text"
                              value={opt}
                              onChange={(e) => {
                                const next = [...editDraft.options];
                                next[idx] = e.target.value;
                                setEditDraft({ ...editDraft, options: next });
                              }}
                              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                            />
                          </div>
                        ))}
                      </div>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                        <input
                          type="text"
                          value={editDraft.concept}
                          onChange={(e) => setEditDraft({ ...editDraft, concept: e.target.value })}
                          placeholder="Concept"
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        />
                        <select
                          value={editDraft.difficulty}
                          onChange={(e) =>
                            setEditDraft({
                              ...editDraft,
                              difficulty: e.target.value as DifficultyType,
                            })
                          }
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        >
                          <option value="Easy">Easy</option>
                          <option value="Medium">Medium</option>
                          <option value="Hard">Hard</option>
                        </select>
                        <button
                          type="button"
                          onClick={() => saveEdit(q.id)}
                          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                        >
                          Save Changes
                        </button>
                      </div>
                      <input
                        type="text"
                        value={editDraft.explanation}
                        onChange={(e) =>
                          setEditDraft({ ...editDraft, explanation: e.target.value })
                        }
                        placeholder="Explanation"
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                      />
                    </div>
                  ) : (
                    <>
                      <p className="mb-3 text-sm font-semibold text-slate-900">
                        {q.question_text}
                      </p>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        {q.options.map((opt, idx) => (
                          <div
                            key={idx}
                            className={`rounded-xl border px-3 py-2 text-xs ${
                              idx === q.correct_option
                                ? "border-emerald-300 bg-emerald-50 font-semibold text-emerald-900"
                                : "border-slate-200 bg-slate-50 text-slate-700"
                            }`}
                          >
                            <span className="mr-1.5 font-bold">
                              {String.fromCharCode(65 + idx)}.
                            </span>
                            {opt}
                          </div>
                        ))}
                      </div>
                      <p className="mt-2.5 text-xs text-slate-500">
                        <strong className="text-slate-700">Explanation:</strong> {q.explanation}
                      </p>
                    </>
                  )}
                </div>
              );
            })}
            {questions.length === 0 && (
              <div className="card-surface p-8 text-center text-sm text-slate-500">
                No questions match this filter. Generate new MCQs in Tab 1.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: PUBLISHED QUIZZES */}
      {tab === "quizzes" && (
        <div className="space-y-4">
          <button
            type="button"
            onClick={() => setTab("review")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Review Gate
          </button>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {quizzes.map((qz) => (
            <div key={qz.id} className="card-surface p-5">
              <div className="mb-2 flex items-center justify-between">
                <TrackBadge track={qz.track} />
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                    {qz.status.toUpperCase()}
                  </span>
                  <button
                    type="button"
                    onClick={async () => {
                      if (!window.confirm(`Delete "${qz.title}"? Its questions will return to Approved in the Review Gate.`)) {
                        return;
                      }
                      try {
                        await api.deleteQuiz(qz.id);
                        await loadQuizzes();
                        await loadQueue();
                        await loadAnalytics();
                        setBanner({ type: "ok", text: `Deleted "${qz.title}".` });
                      } catch (err) {
                        setBanner({ type: "err", text: err instanceof Error ? err.message : "Delete failed" });
                      }
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2 py-1 text-[11px] font-semibold text-rose-700 hover:bg-rose-100"
                  >
                    <Trash2 className="h-3 w-3" />
                    Delete
                  </button>
                </div>
              </div>
              <h3 className="text-base font-bold text-slate-900">{qz.title}</h3>
              <p className="mt-1 text-xs text-slate-500">{qz.description}</p>
              <div className="mt-4 flex flex-wrap gap-3 text-xs font-semibold text-slate-600">
                <span>Subject: {qz.subject}</span>
                <span>• {qz.question_count} Questions</span>
                <span>• {Math.round(qz.duration_seconds / 60)} Mins</span>
                <span>• {qz.attempt_count} Submissions</span>
              </div>
            </div>
          ))}
          </div>
        </div>
      )}

      {/* TAB 4: CLASS ANALYTICS */}
      {tab === "analytics" && analytics && (
        <div className="space-y-6">
          <button
            type="button"
            onClick={() => setTab("quizzes")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Published Quizzes
          </button>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Enrolled Students", val: analytics.total_students },
              { label: "Published Quizzes", val: analytics.published_quizzes_count },
              { label: "Total Submissions", val: analytics.total_submissions },
              { label: "Class Avg Accuracy", val: `${analytics.class_avg_accuracy_pct}%` },
            ].map((kpi) => (
              <div key={kpi.label} className="card-surface p-5">
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {kpi.label}
                </div>
                <div className="mt-2 text-2xl font-extrabold text-slate-900">{kpi.val}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Concept Gaps */}
            <div className="card-surface p-6 lg:col-span-7">
              <h3 className="mb-3 text-base font-bold text-slate-900">
                Class Concept Gaps (Lowest Accuracy First)
              </h3>
              <div className="space-y-3">
                {analytics.concept_gaps.map((cg) => (
                  <div
                    key={`${cg.track}-${cg.concept}`}
                    className="rounded-xl border border-slate-200 p-3.5"
                  >
                    <div className="mb-1.5 flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-800">{cg.concept}</span>
                        <TrackBadge track={cg.track} />
                      </div>
                      <span
                        className={`font-bold ${
                          cg.needs_revision ? "text-rose-600" : "text-emerald-600"
                        }`}
                      >
                        {cg.class_accuracy_pct}% ({cg.weak_students} weak)
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full ${
                          cg.needs_revision ? "bg-rose-500" : "bg-emerald-500"
                        }`}
                        style={{ width: `${Math.min(100, cg.class_accuracy_pct)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Difficulty & Quiz Completion */}
            <div className="space-y-6 lg:col-span-5">
              <div className="card-surface p-6">
                <h3 className="mb-3 text-base font-bold text-slate-900">
                  Accuracy by Difficulty Engine Tier
                </h3>
                <div className="space-y-3">
                  {analytics.difficulty_performance.map((d) => (
                    <div key={d.difficulty} className="flex items-center justify-between text-xs">
                      <DifficultyBadge difficulty={d.difficulty} />
                      <span className="font-semibold text-slate-700">
                        {d.correct}/{d.total} correct ({d.accuracy_pct}%)
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card-surface p-6">
                <h3 className="mb-3 text-base font-bold text-slate-900">Quiz Completion</h3>
                <div className="space-y-2.5 text-xs">
                  {analytics.quiz_stats.map((qs) => (
                    <div
                      key={qs.quiz_id}
                      className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2"
                    >
                      <div>
                        <div className="font-semibold text-slate-800">{qs.title}</div>
                        <div className="text-slate-500">
                          {qs.unique_students} students • Avg {qs.avg_accuracy_pct}%
                        </div>
                      </div>
                      <span className="font-bold text-indigo-600">{qs.completion_rate_pct}%</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
