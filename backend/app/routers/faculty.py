from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AssessmentAttempt, Question, Quiz, StudyMaterial, User
from app.schemas import (
    CreateQuizRequest,
    GenerateQuestionsRequest,
    MaterialIngestOut,
    QuestionDecisionRequest,
    QuestionOut,
    QuestionUpdateRequest,
    QuizSummaryOut,
)
from app.security import require_faculty
from app.services.analytics_engine import get_faculty_class_analytics
from app.services.ingestion import chunk_text, clean_text, ingest_material
from app.services.llm_generator import generate_mcqs

router = APIRouter(prefix="/api/faculty", tags=["Faculty"])


def _to_question_out(q: Question) -> QuestionOut:
    return QuestionOut(
        id=q.id,
        material_id=q.material_id,
        quiz_id=q.quiz_id,
        question_text=q.question_text,
        options=q.options_json,
        correct_option=q.correct_option,
        explanation=q.explanation,
        difficulty=q.difficulty,
        concept=q.concept,
        track=q.track,
        subject=q.subject,
        status=q.status,
        created_at=q.created_at,
    )


@router.post("/ingest", response_model=MaterialIngestOut)
async def ingest_lecture_material(
    source_type: str = Form(...),
    title: str = Form(...),
    track: str = Form("academic"),
    subject: str = Form("Machine Learning"),
    topic_or_text: str = Form(""),
    file: Optional[UploadFile] = File(default=None),
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    """Ingest topic, raw text, PDF, or image (OCR/Vision) and produce cleaned semantic chunks."""
    if track not in ("academic", "aptitude", "reasoning", "verbal", "coding"):
        raise HTTPException(status_code=400, detail="Invalid track selected.")

    file_bytes = await file.read() if file else None
    filename = file.filename if file else None

    result = ingest_material(
        source_type=source_type,
        title=title.strip(),
        track=track,
        subject=subject.strip(),
        topic_or_text=topic_or_text,
        file_bytes=file_bytes,
        filename=filename,
    )

    material = StudyMaterial(
        faculty_id=faculty.id,
        title=title.strip(),
        track=track,
        subject=subject.strip(),
        source_type=source_type,
        raw_filename=filename,
        extracted_text=result.extracted_text,
        cleaned_chunks_json=result.cleaned_chunks,
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    return MaterialIngestOut(
        id=material.id,
        title=material.title,
        track=material.track,
        subject=material.subject,
        source_type=material.source_type,
        raw_filename=material.raw_filename,
        extracted_text=material.extracted_text,
        chunks=material.cleaned_chunks_json,
        extraction_method=result.extraction_method,
        created_at=material.created_at,
    )


@router.get("/materials")
def list_materials(
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    materials = list(
        db.scalars(select(StudyMaterial).order_by(StudyMaterial.created_at.desc()))
    )
    return [
        {
            "id": m.id,
            "title": m.title,
            "track": m.track,
            "subject": m.subject,
            "source_type": m.source_type,
            "raw_filename": m.raw_filename,
            "chunks_count": len(m.cleaned_chunks_json or []),
            "preview": m.extracted_text[:220],
            "created_at": m.created_at,
        }
        for m in materials
    ]


@router.post("/generate")
def generate_draft_questions(
    payload: GenerateQuestionsRequest,
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    """Generate Easy/Medium/Hard MCQs with structured JSON output into the Faculty Review Queue."""
    material: Optional[StudyMaterial] = None
    chunks: List[str] = []
    track = payload.track
    subject = payload.subject

    if payload.material_id is not None:
        material = db.get(StudyMaterial, payload.material_id)
        if not material:
            raise HTTPException(status_code=404, detail="Study material not found.")
        chunks = material.cleaned_chunks_json or chunk_text(material.extracted_text)
        track = material.track  # type: ignore[assignment]
        subject = material.subject
    else:
        raw_source = clean_text(payload.raw_text or payload.topic or "")
        if not raw_source:
            raise HTTPException(
                status_code=400,
                detail="Provide either material_id or topic/raw_text to generate questions.",
            )
        chunks = chunk_text(raw_source)
        material = StudyMaterial(
            faculty_id=faculty.id,
            title=(payload.title or payload.topic or subject)[:180],
            track=track,
            subject=subject,
            source_type="topic" if payload.topic and not payload.raw_text else "text",
            extracted_text=raw_source,
            cleaned_chunks_json=chunks,
        )
        db.add(material)
        db.commit()
        db.refresh(material)

    easy = payload.easy_count
    medium = payload.medium_count
    hard = payload.hard_count
    if easy + medium + hard == 0:
        # Auto-split num_questions across Easy/Medium/Hard
        easy = max(1, payload.num_questions // 3)
        medium = max(1, payload.num_questions // 3)
        hard = max(0, payload.num_questions - easy - medium)

    mcqs, engine_used = generate_mcqs(
        content_chunks=chunks,
        track=track,
        subject=subject,
        easy_count=easy,
        medium_count=medium,
        hard_count=hard,
    )

    saved: List[Question] = []
    for item in mcqs:
        q = Question(
            material_id=material.id if material else None,
            question_text=item.question,
            options_json=item.options,
            correct_option=item.correct_option,
            explanation=item.explanation,
            difficulty=item.difficulty,
            concept=item.concept,
            track=item.track,
            subject=subject,
            status="draft",
        )
        db.add(q)
        saved.append(q)

    db.commit()
    for q in saved:
        db.refresh(q)

    return {
        "material_id": material.id if material else None,
        "engine_used": engine_used,
        "generated_count": len(saved),
        "questions": [_to_question_out(q) for q in saved],
    }


@router.get("/review-queue", response_model=List[QuestionOut])
def get_review_queue(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    track: Optional[str] = Query(default=None),
    material_id: Optional[int] = Query(default=None),
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    stmt = select(Question).order_by(Question.id.desc())
    if status_filter and status_filter != "all":
        stmt = stmt.where(Question.status == status_filter)
    if track and track != "all":
        stmt = stmt.where(Question.track == track)
    if material_id is not None:
        stmt = stmt.where(Question.material_id == material_id)

    questions = list(db.scalars(stmt))
    return [_to_question_out(q) for q in questions]


@router.put("/questions/{question_id}", response_model=QuestionOut)
def update_question(
    question_id: int,
    payload: QuestionUpdateRequest,
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    q = db.get(Question, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")

    if payload.question_text is not None:
        q.question_text = payload.question_text.strip()
    if payload.options is not None:
        cleaned_opts = [opt.strip() for opt in payload.options if opt and opt.strip()]
        if len(cleaned_opts) != 4:
            raise HTTPException(status_code=400, detail="Exactly 4 non-empty options are required.")
        q.options_json = cleaned_opts
    if payload.correct_option is not None:
        q.correct_option = payload.correct_option
    if payload.explanation is not None:
        q.explanation = payload.explanation.strip()
    if payload.difficulty is not None:
        q.difficulty = payload.difficulty
    if payload.concept is not None:
        q.concept = payload.concept.strip()

    q.reviewed_by = faculty.id
    db.commit()
    db.refresh(q)
    return _to_question_out(q)


@router.post("/questions/{question_id}/decision", response_model=QuestionOut)
def decide_question(
    question_id: int,
    payload: QuestionDecisionRequest,
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    q = db.get(Question, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")

    mapping = {
        "approve": "approved",
        "reject": "rejected",
        "publish": "published",
        "draft": "draft",
    }
    q.status = mapping[payload.decision]
    q.reviewed_by = faculty.id
    db.commit()
    db.refresh(q)
    return _to_question_out(q)


@router.post("/quizzes", response_model=QuizSummaryOut, status_code=status.HTTP_201_CREATED)
def create_and_publish_quiz(
    payload: CreateQuizRequest,
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    """Bundle approved/selected questions into a timed assessment and optionally publish it."""
    selected_questions = list(
        db.scalars(select(Question).where(Question.id.in_(payload.question_ids)))
    )
    if not selected_questions:
        raise HTTPException(status_code=400, detail="No valid questions selected.")

    rejected = [q.id for q in selected_questions if q.status == "rejected"]
    if rejected:
        raise HTTPException(
            status_code=400,
            detail=f"Rejected questions cannot be published (IDs: {rejected}).",
        )

    quiz_status = "published" if payload.publish_immediately else "draft"
    quiz = Quiz(
        title=payload.title.strip(),
        description=payload.description.strip(),
        track=payload.track,
        subject=payload.subject.strip(),
        quiz_type="standard",
        duration_seconds=payload.duration_seconds,
        status=quiz_status,
        created_by=faculty.id,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    target_q_status = "published" if payload.publish_immediately else "approved"
    for q in selected_questions:
        if q.quiz_id is None:
            q.quiz_id = quiz.id
            q.status = target_q_status
            q.reviewed_by = faculty.id
        else:
            # Preserve existing quizzes by cloning already-assigned questions
            db.add(
                Question(
                    material_id=q.material_id,
                    quiz_id=quiz.id,
                    question_text=q.question_text,
                    options_json=list(q.options_json),
                    correct_option=q.correct_option,
                    explanation=q.explanation,
                    difficulty=q.difficulty,
                    concept=q.concept,
                    track=q.track,
                    subject=q.subject,
                    status=target_q_status,
                    reviewed_by=faculty.id,
                )
            )

    db.commit()

    return QuizSummaryOut(
        id=quiz.id,
        title=quiz.title,
        description=quiz.description,
        track=quiz.track,
        subject=quiz.subject,
        quiz_type=quiz.quiz_type,
        duration_seconds=quiz.duration_seconds,
        status=quiz.status,
        question_count=len(selected_questions),
        attempt_count=0,
        created_at=quiz.created_at,
    )


@router.get("/quizzes", response_model=List[QuizSummaryOut])
def list_faculty_quizzes(
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    quizzes = list(
        db.scalars(
            select(Quiz)
            .where(Quiz.quiz_type == "standard")
            .order_by(Quiz.created_at.desc())
        )
    )
    summaries = []
    for quiz in quizzes:
        q_count = len(list(db.scalars(select(Question).where(Question.quiz_id == quiz.id))))
        a_count = len(
            list(
                db.scalars(
                    select(AssessmentAttempt).where(
                        AssessmentAttempt.quiz_id == quiz.id,
                        AssessmentAttempt.status == "submitted",
                    )
                )
            )
        )
        summaries.append(
            QuizSummaryOut(
                id=quiz.id,
                title=quiz.title,
                description=quiz.description,
                track=quiz.track,
                subject=quiz.subject,
                quiz_type=quiz.quiz_type,
                duration_seconds=quiz.duration_seconds,
                status=quiz.status,
                question_count=q_count,
                attempt_count=a_count,
                created_at=quiz.created_at,
            )
        )
    return summaries


@router.delete("/quizzes/{quiz_id}")
def delete_faculty_quiz(
    quiz_id: int,
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    """Delete a quiz and unlink its questions back to approved status in the Question Bank."""
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    for q in db.scalars(select(Question).where(Question.quiz_id == quiz.id)):
        q.quiz_id = None
        if q.status == "published":
            q.status = "approved"
    db.delete(quiz)
    db.commit()
    return {"deleted": True, "id": quiz_id}


@router.get("/analytics")
def faculty_analytics(
    faculty: User = Depends(require_faculty),
    db: Session = Depends(get_db),
):
    return get_faculty_class_analytics(db)
