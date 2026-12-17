from __future__ import annotations

import random
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AttemptAnswer, AssessmentAttempt, ConceptMastery, Question, Quiz, User
from app.schemas import StartAttemptResponse, TargetedPracticeRequest
from app.security import get_current_user
from app.services.analytics_engine import get_student_analytics
from app.services.assessment_engine import start_quiz_attempt
from app.services.llm_generator import generate_mcqs

router = APIRouter(prefix="/api/student", tags=["Student"])


@router.get("/dashboard")
def student_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return weak concepts, mastery progress, deltas, and recommended learning-loop step."""
    return get_student_analytics(db, current_user)


@router.post("/practice/generate", response_model=StartAttemptResponse)
def generate_targeted_practice_or_reassessment(
    payload: TargetedPracticeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Build a focused Practice or Reassessment quiz targeting weak concepts.
    Reuses existing published/approved questions on those concepts and supplements with AI/fallback MCQs if needed.
    """
    target_concepts: List[str] = [c.strip() for c in (payload.concepts or []) if c and c.strip()]

    if not target_concepts:
        weak_rows = list(
            db.scalars(
                select(ConceptMastery)
                .where(
                    ConceptMastery.student_id == current_user.id,
                    ConceptMastery.is_weak == True,  # noqa: E712
                )
                .order_by(ConceptMastery.accuracy_pct.asc())
            )
        )
        target_concepts = [w.concept for w in weak_rows[:4]]

    if not target_concepts:
        all_rows = list(
            db.scalars(
                select(ConceptMastery)
                .where(ConceptMastery.student_id == current_user.id)
                .order_by(ConceptMastery.accuracy_pct.asc())
            )
        )
        target_concepts = [r.concept for r in all_rows[:3]]

    if not target_concepts:
        raise HTTPException(
            status_code=400,
            detail="No weak or tracked concepts yet. Complete at least one assessment first or specify target concepts.",
        )

    track = payload.track or "academic"
    # Infer track/subject from concept mastery if available
    sample_mastery = db.scalar(
        select(ConceptMastery).where(
            ConceptMastery.student_id == current_user.id,
            ConceptMastery.concept.in_(target_concepts),
        )
    )
    if sample_mastery and payload.track is None:
        track = sample_mastery.track  # type: ignore[assignment]
    subject = sample_mastery.subject if sample_mastery else "Targeted Remediation"

    # Find candidate questions in bank matching these concepts (prefer unseen ones)
    seen_q_ids = set(
        db.scalars(
            select(AttemptAnswer.question_id)
            .join(AssessmentAttempt, AssessmentAttempt.id == AttemptAnswer.attempt_id)
            .where(AssessmentAttempt.student_id == current_user.id)
        )
    )
    candidate_questions = list(
        db.scalars(
            select(Question)
            .where(
                Question.concept.in_(target_concepts),
                Question.status.in_(["published", "approved"]),
            )
            .order_by(Question.id.desc())
        )
    )
    unseen_candidates = [q for q in candidate_questions if q.id not in seen_q_ids]
    seen_candidates = [q for q in candidate_questions if q.id in seen_q_ids]
    random.shuffle(unseen_candidates)
    random.shuffle(seen_candidates)
    ordered_candidates = unseen_candidates + seen_candidates

    quiz_title = (
        f"Reassessment: {', '.join(target_concepts[:2])}"
        if payload.mode == "reassessment"
        else f"Targeted Practice: {', '.join(target_concepts[:2])}"
    )

    quiz = Quiz(
        title=quiz_title[:190],
        description=f"Focused {payload.mode} covering: {', '.join(target_concepts)}",
        track=track,
        subject=subject,
        quiz_type=payload.mode,
        duration_seconds=max(120, payload.num_questions * 60),
        status="published",
        created_by=current_user.id,
        target_user_id=current_user.id,
        parent_quiz_id=payload.parent_quiz_id,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    cloned_questions: List[Question] = []
    # Clone up to num_questions//2 from bank and generate fresh ones for variety
    for src in ordered_candidates[: max(1, payload.num_questions // 2)]:
        clone = Question(
            material_id=src.material_id,
            quiz_id=quiz.id,
            question_text=src.question_text,
            options_json=src.options_json,
            correct_option=src.correct_option,
            explanation=src.explanation,
            difficulty=src.difficulty,
            concept=src.concept,
            track=src.track,
            subject=src.subject,
            status="published",
        )
        db.add(clone)
        cloned_questions.append(clone)

    remaining = payload.num_questions - len(cloned_questions)
    if remaining > 0:
        context_chunks = [
            f"Focus deeply on reinforcing weak concepts: {', '.join(target_concepts)} in {subject} ({track} track). "
            f"Provide clear diagnostic questions that help students verify conceptual mastery before reassessment."
        ]
        easy = max(1, remaining // 3)
        med = max(1, remaining // 2)
        hard = max(0, remaining - easy - med)
        generated, _engine = generate_mcqs(
            content_chunks=context_chunks,
            track=track,  # type: ignore[arg-type]
            subject=subject,
            easy_count=easy,
            medium_count=med,
            hard_count=hard,
        )
        for idx, item in enumerate(generated[:remaining]):
            concept_label = target_concepts[idx % len(target_concepts)]
            q = Question(
                quiz_id=quiz.id,
                question_text=item.question,
                options_json=item.options,
                correct_option=item.correct_option,
                explanation=item.explanation,
                difficulty=item.difficulty,
                concept=concept_label,
                track=track,
                subject=subject,
                status="published",
            )
            db.add(q)
            cloned_questions.append(q)

    db.commit()
    return start_quiz_attempt(db, quiz, current_user)
