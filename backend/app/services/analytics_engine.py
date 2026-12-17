from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AssessmentAttempt, AttemptAnswer, ConceptMastery, Question, Quiz, User
from app.schemas import LeaderboardEntryOut


def get_quiz_leaderboard(db: Session, quiz_id: int) -> List[LeaderboardEntryOut]:
    """Return competitive ranked leaderboard for a specific quiz."""
    attempts = list(
        db.scalars(
            select(AssessmentAttempt).where(
                AssessmentAttempt.quiz_id == quiz_id,
                AssessmentAttempt.status == "submitted",
            )
        )
    )
    best_by_student: Dict[int, AssessmentAttempt] = {}
    counts_by_student: Dict[int, int] = defaultdict(int)
    for att in attempts:
        counts_by_student[att.student_id] += 1
        prev = best_by_student.get(att.student_id)
        if prev is None or (att.score, att.accuracy_pct, -att.time_taken_seconds) > (
            prev.score,
            prev.accuracy_pct,
            -prev.time_taken_seconds,
        ):
            best_by_student[att.student_id] = att

    ranked = sorted(
        best_by_student.values(),
        key=lambda a: (-a.score, -a.accuracy_pct, a.time_taken_seconds, a.id),
    )

    entries: List[LeaderboardEntryOut] = []
    for idx, att in enumerate(ranked, start=1):
        user = db.get(User, att.student_id)
        if not user:
            continue
        entries.append(
            LeaderboardEntryOut(
                rank=idx,
                student_id=user.id,
                student_name=user.name,
                roll_no=user.roll_no,
                accuracy_pct=att.accuracy_pct,
                score=att.score,
                max_score=att.max_score,
                time_taken_seconds=att.time_taken_seconds,
                attempts_count=counts_by_student[user.id],
            )
        )
    return entries


def get_global_leaderboard(db: Session) -> List[LeaderboardEntryOut]:
    """Aggregate competitive leaderboard across all standard assessments."""
    stmt = (
        select(AssessmentAttempt)
        .join(Quiz, Quiz.id == AssessmentAttempt.quiz_id)
        .where(
            AssessmentAttempt.status == "submitted",
            Quiz.quiz_type == "standard",
        )
    )
    attempts = list(db.scalars(stmt))
    agg: Dict[int, Dict[str, Any]] = {}
    for att in attempts:
        entry = agg.setdefault(
            att.student_id,
            {"score": 0.0, "max_score": 0.0, "acc_sum": 0.0, "time": 0, "count": 0},
        )
        entry["score"] += att.score
        entry["max_score"] += att.max_score
        entry["acc_sum"] += att.accuracy_pct
        entry["time"] += att.time_taken_seconds
        entry["count"] += 1

    rows: List[LeaderboardEntryOut] = []
    for student_id, data in agg.items():
        user = db.get(User, student_id)
        if not user:
            continue
        avg_acc = round(data["acc_sum"] / data["count"], 2) if data["count"] else 0.0
        rows.append(
            LeaderboardEntryOut(
                rank=0,
                student_id=user.id,
                student_name=user.name,
                roll_no=user.roll_no,
                accuracy_pct=avg_acc,
                score=round(data["score"], 2),
                max_score=round(data["max_score"], 2),
                time_taken_seconds=data["time"],
                attempts_count=data["count"],
            )
        )

    rows.sort(key=lambda r: (-r.score, -r.accuracy_pct, r.time_taken_seconds))
    for idx, row in enumerate(rows, start=1):
        row.rank = idx
    return rows


def get_faculty_class_analytics(db: Session) -> Dict[str, Any]:
    """Compute class-level scores, completion stats, difficulty accuracy, and concept gaps."""
    students_count = len(list(db.scalars(select(User).where(User.role == "student"))))
    published_quizzes = list(
        db.scalars(
            select(Quiz).where(Quiz.quiz_type == "standard", Quiz.status == "published")
        )
    )
    submitted_attempts = list(
        db.scalars(
            select(AssessmentAttempt)
            .where(AssessmentAttempt.status == "submitted")
            .order_by(AssessmentAttempt.submitted_at.desc())
        )
    )

    avg_accuracy = (
        round(sum(a.accuracy_pct for a in submitted_attempts) / len(submitted_attempts), 2)
        if submitted_attempts
        else 0.0
    )

    # Concept gaps across all students
    masteries = list(db.scalars(select(ConceptMastery)))
    concept_map: Dict[str, Dict[str, Any]] = {}
    for m in masteries:
        c = concept_map.setdefault(
            f"{m.track}::{m.concept}",
            {
                "concept": m.concept,
                "track": m.track,
                "subject": m.subject,
                "total_attempted": 0,
                "correct_count": 0,
                "weak_students": 0,
                "students_tracked": 0,
            },
        )
        c["total_attempted"] += m.total_attempted
        c["correct_count"] += m.correct_count
        c["students_tracked"] += 1
        if m.is_weak:
            c["weak_students"] += 1

    concept_gaps = []
    for item in concept_map.values():
        acc = (
            round((item["correct_count"] / item["total_attempted"]) * 100.0, 2)
            if item["total_attempted"]
            else 0.0
        )
        concept_gaps.append(
            {
                **item,
                "class_accuracy_pct": acc,
                "needs_revision": acc < settings.WEAK_CONCEPT_THRESHOLD or item["weak_students"] > 0,
            }
        )
    concept_gaps.sort(key=lambda x: x["class_accuracy_pct"])

    # Difficulty breakdown across all submitted answers
    all_answers = list(db.scalars(select(AttemptAnswer)))
    diff_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    for ans in all_answers:
        diff_counts[ans.difficulty]["total"] += 1
        if ans.is_correct:
            diff_counts[ans.difficulty]["correct"] += 1

    difficulty_performance = []
    for diff in ("Easy", "Medium", "Hard"):
        d = diff_counts[diff]
        acc = round((d["correct"] / d["total"]) * 100.0, 2) if d["total"] else 0.0
        difficulty_performance.append(
            {"difficulty": diff, "total": d["total"], "correct": d["correct"], "accuracy_pct": acc}
        )

    # Quiz completion summary
    quiz_stats = []
    for q in published_quizzes:
        q_attempts = [a for a in submitted_attempts if a.quiz_id == q.id]
        unique_students = len({a.student_id for a in q_attempts})
        q_avg = round(sum(a.accuracy_pct for a in q_attempts) / len(q_attempts), 2) if q_attempts else 0.0
        completion_rate = round((unique_students / students_count) * 100.0, 1) if students_count else 0.0
        quiz_stats.append(
            {
                "quiz_id": q.id,
                "title": q.title,
                "track": q.track,
                "subject": q.subject,
                "attempts": len(q_attempts),
                "unique_students": unique_students,
                "completion_rate_pct": min(100.0, completion_rate),
                "avg_accuracy_pct": q_avg,
            }
        )

    recent_attempts = []
    for att in submitted_attempts[:12]:
        student = db.get(User, att.student_id)
        quiz = db.get(Quiz, att.quiz_id)
        recent_attempts.append(
            {
                "attempt_id": att.id,
                "student_name": student.name if student else "Student",
                "roll_no": student.roll_no if student else None,
                "quiz_title": quiz.title if quiz else "Quiz",
                "track": quiz.track if quiz else "academic",
                "attempt_mode": att.attempt_mode,
                "accuracy_pct": att.accuracy_pct,
                "score": att.score,
                "max_score": att.max_score,
                "auto_submitted": att.auto_submitted,
                "submitted_at": att.submitted_at,
            }
        )

    question_counts = {
        "draft": len(list(db.scalars(select(Question).where(Question.status == "draft")))),
        "approved": len(list(db.scalars(select(Question).where(Question.status == "approved")))),
        "published": len(list(db.scalars(select(Question).where(Question.status == "published")))),
        "rejected": len(list(db.scalars(select(Question).where(Question.status == "rejected")))),
    }

    return {
        "total_students": students_count,
        "published_quizzes_count": len(published_quizzes),
        "total_submissions": len(submitted_attempts),
        "class_avg_accuracy_pct": avg_accuracy,
        "question_bank_counts": question_counts,
        "concept_gaps": concept_gaps,
        "difficulty_performance": difficulty_performance,
        "quiz_stats": quiz_stats,
        "recent_attempts": recent_attempts,
    }


def get_student_analytics(db: Session, student: User) -> Dict[str, Any]:
    """Return personalized concept mastery, weak concepts, improvement deltas, and loop stage."""
    attempts = list(
        db.scalars(
            select(AssessmentAttempt)
            .where(
                AssessmentAttempt.student_id == student.id,
                AssessmentAttempt.status == "submitted",
            )
            .order_by(AssessmentAttempt.submitted_at.desc())
        )
    )
    masteries = list(
        db.scalars(
            select(ConceptMastery)
            .where(ConceptMastery.student_id == student.id)
            .order_by(ConceptMastery.accuracy_pct.asc())
        )
    )

    overall_accuracy = (
        round(sum(a.accuracy_pct for a in attempts) / len(attempts), 2) if attempts else 0.0
    )

    concept_records = [
        {
            "id": m.id,
            "concept": m.concept,
            "track": m.track,
            "subject": m.subject,
            "total_attempted": m.total_attempted,
            "correct_count": m.correct_count,
            "accuracy_pct": m.accuracy_pct,
            "baseline_accuracy_pct": m.baseline_accuracy_pct,
            "latest_reassessment_pct": m.latest_reassessment_pct,
            "improvement_delta": m.improvement_delta,
            "is_weak": m.is_weak,
        }
        for m in masteries
    ]

    weak_concepts = [c for c in concept_records if c["is_weak"]]
    mastered_concepts = [c for c in concept_records if not c["is_weak"]]
    avg_delta = (
        round(sum(c["improvement_delta"] for c in concept_records) / len(concept_records), 2)
        if concept_records
        else 0.0
    )

    # Determine current stage in Learn -> Assess -> Analyze -> Practice -> Reassess -> Improve
    has_assessment = any(a.attempt_mode == "assessment" for a in attempts)
    has_practice = any(a.attempt_mode == "practice" for a in attempts)
    has_reassessment = any(a.attempt_mode == "reassessment" for a in attempts)

    if not has_assessment:
        recommended_stage = "Assess"
        next_action = "Take an available timed assessment to establish your concept baseline."
    elif weak_concepts and not has_practice:
        recommended_stage = "Practice"
        next_action = f"Practice weak concepts ({', '.join(c['concept'] for c in weak_concepts[:3])})."
    elif weak_concepts and has_practice:
        recommended_stage = "Reassess"
        next_action = "Take a targeted reassessment quiz to verify improvement on weak concepts."
    elif has_reassessment and avg_delta > 0:
        recommended_stage = "Improve"
        next_action = f"Great progress! Average concept delta is +{avg_delta}%. Challenge yourself with Hard quizzes."
    else:
        recommended_stage = "Analyze"
        next_action = "Review your concept accuracy breakdown and attempt another track."

    recent_attempts = []
    for att in attempts[:10]:
        quiz = db.get(Quiz, att.quiz_id)
        recent_attempts.append(
            {
                "attempt_id": att.id,
                "quiz_id": att.quiz_id,
                "quiz_title": quiz.title if quiz else "Quiz",
                "track": quiz.track if quiz else "academic",
                "subject": quiz.subject if quiz else "",
                "attempt_mode": att.attempt_mode,
                "accuracy_pct": att.accuracy_pct,
                "score": att.score,
                "max_score": att.max_score,
                "rank": att.rank_snapshot,
                "auto_submitted": att.auto_submitted,
                "submitted_at": att.submitted_at,
            }
        )

    global_lb = get_global_leaderboard(db)
    my_rank = next((row.rank for row in global_lb if row.student_id == student.id), None)

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "roll_no": student.roll_no,
            "email": student.email,
        },
        "total_attempts": len(attempts),
        "overall_accuracy_pct": overall_accuracy,
        "global_rank": my_rank,
        "total_ranked_students": len(global_lb),
        "average_improvement_delta": avg_delta,
        "recommended_stage": recommended_stage,
        "next_action": next_action,
        "weak_concepts": weak_concepts,
        "mastered_concepts": mastered_concepts,
        "all_concepts": concept_records,
        "recent_attempts": recent_attempts,
    }
