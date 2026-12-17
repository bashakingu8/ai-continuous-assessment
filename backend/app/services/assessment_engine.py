from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AssessmentAttempt, AttemptAnswer, ConceptMastery, Question, Quiz, User
from app.schemas import (
    AnswerSubmissionItem,
    AttemptResultOut,
    ConceptBreakdownItem,
    DifficultyBreakdownItem,
    QuestionReviewOut,
    StartAttemptResponse,
    StudentQuestionOut,
)

DIFFICULTY_POINTS = {"Easy": 1.0, "Medium": 2.0, "Hard": 3.0}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def start_quiz_attempt(db: Session, quiz: Quiz, student: User) -> StartAttemptResponse:
    """Create a timed attempt for a published/practice/reassessment quiz."""
    if quiz.status != "published":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This quiz is not published for student attempts.",
        )

    questions = list(
        db.scalars(
            select(Question)
            .where(Question.quiz_id == quiz.id, Question.status == "published")
            .order_by(Question.id.asc())
        )
    )
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quiz has no published questions yet.",
        )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=quiz.duration_seconds)
    mode = "assessment"
    if quiz.quiz_type == "practice":
        mode = "practice"
    elif quiz.quiz_type == "reassessment":
        mode = "reassessment"

    attempt = AssessmentAttempt(
        quiz_id=quiz.id,
        student_id=student.id,
        attempt_mode=mode,
        started_at=now,
        expires_at=expires_at,
        status="in_progress",
        total_questions=len(questions),
        max_score=sum(DIFFICULTY_POINTS.get(q.difficulty, 1.0) for q in questions),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return StartAttemptResponse(
        attempt_id=attempt.id,
        quiz_id=quiz.id,
        quiz_title=quiz.title,
        track=quiz.track,
        subject=quiz.subject,
        attempt_mode=attempt.attempt_mode,
        duration_seconds=quiz.duration_seconds,
        started_at=attempt.started_at,
        expires_at=attempt.expires_at,
        remaining_seconds=quiz.duration_seconds,
        questions=[
            StudentQuestionOut(
                id=q.id,
                question_text=q.question_text,
                options=q.options_json,
                difficulty=q.difficulty,
                concept=q.concept,
                track=q.track,
                subject=q.subject,
            )
            for q in questions
        ],
    )


def _update_concept_mastery(
    db: Session,
    *,
    student_id: int,
    concept_stats: Dict[str, Dict[str, int]],
    track: str,
    subject: str,
    attempt_mode: str,
) -> None:
    """Update student concept mastery, weak flags, and reassessment improvement delta."""
    for concept, counts in concept_stats.items():
        total = counts["total"]
        correct = counts["correct"]
        session_acc = round((correct / total) * 100.0, 2) if total > 0 else 0.0

        record = db.scalar(
            select(ConceptMastery).where(
                ConceptMastery.student_id == student_id,
                ConceptMastery.concept == concept,
                ConceptMastery.track == track,
            )
        )
        if not record:
            record = ConceptMastery(
                student_id=student_id,
                concept=concept,
                track=track,
                subject=subject,
                total_attempted=total,
                correct_count=correct,
                accuracy_pct=session_acc,
                baseline_accuracy_pct=session_acc,
                latest_reassessment_pct=session_acc if attempt_mode == "reassessment" else None,
                improvement_delta=0.0,
                is_weak=session_acc < settings.WEAK_CONCEPT_THRESHOLD,
            )
            db.add(record)
        else:
            record.total_attempted += total
            record.correct_count += correct
            cumulative_acc = round((record.correct_count / record.total_attempted) * 100.0, 2)
            if record.baseline_accuracy_pct is None:
                record.baseline_accuracy_pct = cumulative_acc

            if attempt_mode == "reassessment":
                record.latest_reassessment_pct = session_acc
                record.accuracy_pct = round(0.3 * cumulative_acc + 0.7 * session_acc, 2)
                record.improvement_delta = round(session_acc - record.baseline_accuracy_pct, 2)
                record.is_weak = session_acc < settings.WEAK_CONCEPT_THRESHOLD
            else:
                record.accuracy_pct = cumulative_acc
                if record.latest_reassessment_pct is not None:
                    record.improvement_delta = round(
                        record.latest_reassessment_pct - record.baseline_accuracy_pct, 2
                    )
                else:
                    record.improvement_delta = round(session_acc - record.baseline_accuracy_pct, 2)
                record.is_weak = cumulative_acc < settings.WEAK_CONCEPT_THRESHOLD
            record.last_updated = datetime.now(timezone.utc)


def compute_quiz_rank(db: Session, quiz_id: int, attempt_id: int) -> tuple[Optional[int], int]:
    """Compute student's rank among submitted attempts for this quiz (best per student)."""
    submitted = list(
        db.scalars(
            select(AssessmentAttempt)
            .where(
                AssessmentAttempt.quiz_id == quiz_id,
                AssessmentAttempt.status == "submitted",
            )
            .order_by(
                AssessmentAttempt.score.desc(),
                AssessmentAttempt.accuracy_pct.desc(),
                AssessmentAttempt.time_taken_seconds.asc(),
                AssessmentAttempt.id.asc(),
            )
        )
    )
    if not submitted:
        return None, 0

    best_by_student: Dict[int, AssessmentAttempt] = {}
    for att in submitted:
        prev = best_by_student.get(att.student_id)
        if prev is None:
            best_by_student[att.student_id] = att
        elif (att.score, att.accuracy_pct, -att.time_taken_seconds) > (
            prev.score,
            prev.accuracy_pct,
            -prev.time_taken_seconds,
        ):
            best_by_student[att.student_id] = att

    ranked = sorted(
        best_by_student.values(),
        key=lambda a: (-a.score, -a.accuracy_pct, a.time_taken_seconds, a.id),
    )
    target = db.get(AssessmentAttempt, attempt_id)
    if not target:
        return None, len(ranked)
    for idx, att in enumerate(ranked, start=1):
        if att.student_id == target.student_id:
            return idx, len(ranked)
    return None, len(ranked)


def submit_quiz_attempt(
    db: Session,
    attempt: AssessmentAttempt,
    answers_payload: List[AnswerSubmissionItem],
    auto_submitted: bool = False,
) -> AttemptResultOut:
    """Grade a quiz attempt, update mastery/weak concepts, and return instant analytics."""
    if attempt.status == "submitted":
        return build_attempt_result(db, attempt)

    quiz = db.get(Quiz, attempt.quiz_id)
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found")

    questions = list(
        db.scalars(
            select(Question)
            .where(Question.quiz_id == quiz.id, Question.status == "published")
            .order_by(Question.id.asc())
        )
    )
    answer_map = {item.question_id: item.selected_option for item in answers_payload}

    now = datetime.now(timezone.utc)
    started = _ensure_utc(attempt.started_at)
    expires = _ensure_utc(attempt.expires_at)
    timed_out = now > expires
    effective_auto = auto_submitted or timed_out

    elapsed = max(1, int((min(now, expires) - started).total_seconds()))
    if elapsed > quiz.duration_seconds:
        elapsed = quiz.duration_seconds

    total_score = 0.0
    max_score = 0.0
    correct_count = 0
    concept_stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})

    for q in questions:
        selected = answer_map.get(q.id)
        is_correct = selected is not None and selected == q.correct_option
        pts = DIFFICULTY_POINTS.get(q.difficulty, 1.0)
        max_score += pts
        if is_correct:
            total_score += pts
            correct_count += 1

        concept_stats[q.concept]["total"] += 1
        if is_correct:
            concept_stats[q.concept]["correct"] += 1

        db.add(
            AttemptAnswer(
                attempt_id=attempt.id,
                question_id=q.id,
                selected_option=selected,
                is_correct=is_correct,
                concept=q.concept,
                difficulty=q.difficulty,
            )
        )

    total_q = len(questions)
    accuracy_pct = round((correct_count / total_q) * 100.0, 2) if total_q > 0 else 0.0

    attempt.submitted_at = now
    attempt.auto_submitted = effective_auto
    attempt.status = "submitted"
    attempt.score = round(total_score, 2)
    attempt.max_score = round(max_score, 2)
    attempt.accuracy_pct = accuracy_pct
    attempt.correct_count = correct_count
    attempt.total_questions = total_q
    attempt.time_taken_seconds = elapsed

    _update_concept_mastery(
        db,
        student_id=attempt.student_id,
        concept_stats=concept_stats,
        track=quiz.track,
        subject=quiz.subject,
        attempt_mode=attempt.attempt_mode,
    )
    db.commit()

    rank, _participants = compute_quiz_rank(db, quiz.id, attempt.id)
    attempt.rank_snapshot = rank
    db.commit()
    db.refresh(attempt)

    return build_attempt_result(db, attempt)


def build_attempt_result(db: Session, attempt: AssessmentAttempt) -> AttemptResultOut:
    quiz = db.get(Quiz, attempt.quiz_id)
    if not quiz:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found")

    ans_rows = list(
        db.scalars(
            select(AttemptAnswer)
            .where(AttemptAnswer.attempt_id == attempt.id)
            .order_by(AttemptAnswer.id.asc())
        )
    )

    concept_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    diff_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    reviews: List[QuestionReviewOut] = []

    for row in ans_rows:
        q = db.get(Question, row.question_id)
        if not q:
            continue
        concept_agg[row.concept]["total"] += 1
        diff_agg[row.difficulty]["total"] += 1
        if row.is_correct:
            concept_agg[row.concept]["correct"] += 1
            diff_agg[row.difficulty]["correct"] += 1

        reviews.append(
            QuestionReviewOut(
                question_id=q.id,
                question_text=q.question_text,
                options=q.options_json,
                selected_option=row.selected_option,
                correct_option=q.correct_option,
                is_correct=row.is_correct,
                explanation=q.explanation,
                difficulty=q.difficulty,
                concept=q.concept,
            )
        )

    concept_breakdown: List[ConceptBreakdownItem] = []
    weak_concepts: List[str] = []
    for concept, counts in concept_agg.items():
        acc = round((counts["correct"] / counts["total"]) * 100.0, 2) if counts["total"] else 0.0
        is_weak = acc < settings.WEAK_CONCEPT_THRESHOLD
        if is_weak:
            weak_concepts.append(concept)
        concept_breakdown.append(
            ConceptBreakdownItem(
                concept=concept,
                total=counts["total"],
                correct=counts["correct"],
                accuracy_pct=acc,
                is_weak=is_weak,
            )
        )

    difficulty_breakdown: List[DifficultyBreakdownItem] = []
    for diff in ("Easy", "Medium", "Hard"):
        if diff in diff_agg:
            counts = diff_agg[diff]
            acc = round((counts["correct"] / counts["total"]) * 100.0, 2) if counts["total"] else 0.0
            difficulty_breakdown.append(
                DifficultyBreakdownItem(
                    difficulty=diff,
                    total=counts["total"],
                    correct=counts["correct"],
                    accuracy_pct=acc,
                )
            )

    rank, participants = compute_quiz_rank(db, quiz.id, attempt.id)

    return AttemptResultOut(
        attempt_id=attempt.id,
        quiz_id=quiz.id,
        quiz_title=quiz.title,
        track=quiz.track,
        subject=quiz.subject,
        attempt_mode=attempt.attempt_mode,
        status=attempt.status,
        auto_submitted=attempt.auto_submitted,
        score=attempt.score,
        max_score=attempt.max_score,
        accuracy_pct=attempt.accuracy_pct,
        correct_count=attempt.correct_count,
        total_questions=attempt.total_questions,
        time_taken_seconds=attempt.time_taken_seconds,
        rank=rank,
        total_participants=participants,
        submitted_at=attempt.submitted_at,
        concept_breakdown=concept_breakdown,
        difficulty_breakdown=difficulty_breakdown,
        weak_concepts_detected=weak_concepts,
        question_reviews=reviews,
    )
