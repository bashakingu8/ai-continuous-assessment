from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AssessmentAttempt, Question, Quiz, User
from app.schemas import (
    AttemptResultOut,
    LeaderboardEntryOut,
    QuizSummaryOut,
    StartAttemptResponse,
    SubmitAttemptRequest,
)
from app.security import get_current_user
from app.services.analytics_engine import get_global_leaderboard, get_quiz_leaderboard
from app.services.assessment_engine import (
    build_attempt_result,
    start_quiz_attempt,
    submit_quiz_attempt,
)

router = APIRouter(prefix="/api/assessments", tags=["Assessments"])


@router.get("/published", response_model=List[QuizSummaryOut])
def list_published_quizzes(
    track: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List published assessments available for students (excluding other students' private practice sets)."""
    stmt = (
        select(Quiz)
        .where(
            Quiz.status == "published",
            Quiz.quiz_type == "standard",
        )
        .order_by(Quiz.created_at.desc())
    )
    if track and track != "all":
        stmt = stmt.where(Quiz.track == track)

    quizzes = list(db.scalars(stmt))
    result: List[QuizSummaryOut] = []
    for quiz in quizzes:
        q_count = len(
            list(
                db.scalars(
                    select(Question).where(
                        Question.quiz_id == quiz.id, Question.status == "published"
                    )
                )
            )
        )
        if q_count == 0:
            continue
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
        result.append(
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
    return result


@router.post("/{quiz_id}/start", response_model=StartAttemptResponse)
def start_assessment(
    quiz_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    if quiz.target_user_id is not None and quiz.target_user_id != current_user.id and current_user.role != "faculty":
        raise HTTPException(status_code=403, detail="This personalized quiz belongs to another student.")
    return start_quiz_attempt(db, quiz, current_user)


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptResultOut)
def submit_assessment(
    attempt_id: int,
    payload: SubmitAttemptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = db.get(AssessmentAttempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")
    if attempt.student_id != current_user.id and current_user.role != "faculty":
        raise HTTPException(status_code=403, detail="You cannot submit another user's attempt.")
    return submit_quiz_attempt(db, attempt, payload.answers, auto_submitted=payload.auto_submitted)


@router.get("/attempts/{attempt_id}", response_model=AttemptResultOut)
def get_attempt_result(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = db.get(AssessmentAttempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")
    if attempt.student_id != current_user.id and current_user.role != "faculty":
        raise HTTPException(status_code=403, detail="Access denied.")
    if attempt.status != "submitted":
        raise HTTPException(status_code=400, detail="Attempt has not been submitted yet.")
    return build_attempt_result(db, attempt)


@router.get("/leaderboard/global", response_model=List[LeaderboardEntryOut])
def global_leaderboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_global_leaderboard(db)


@router.get("/{quiz_id}/leaderboard", response_model=List[LeaderboardEntryOut])
def quiz_leaderboard(
    quiz_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return get_quiz_leaderboard(db, quiz_id)
