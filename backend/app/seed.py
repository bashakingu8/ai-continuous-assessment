from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AssessmentAttempt,
    AttemptAnswer,
    ConceptMastery,
    Question,
    Quiz,
    StudyMaterial,
    User,
)
from app.security import hash_password


def seed_initial_data(db: Session) -> None:
    """Populate realistic Academic + CRT seed data on first startup."""
    existing_faculty = db.scalar(select(User).where(User.email == "faculty@nec.edu.in"))
    if existing_faculty:
        return

    faculty = User(
        name="Dr. Priya Sharma (Faculty)",
        email="faculty@nec.edu.in",
        roll_no="FAC-AIML-01",
        password_hash=hash_password("faculty123"),
        role="faculty",
        department="CSE (AI & ML)",
    )
    chetan = User(
        name="Padidam Chenchu Chetan",
        email="chetan@nec.edu.in",
        roll_no="23F11A3338",
        password_hash=hash_password("student123"),
        role="student",
        department="CSE (AI & ML)",
    )
    arshad = User(
        name="Shaik Arshad Basha",
        email="arshad@nec.edu.in",
        roll_no="23F11A3348",
        password_hash=hash_password("student123"),
        role="student",
        department="CSE (AI & ML)",
    )
    santhosh = User(
        name="Karnati Venkat Santhosh Reddy",
        email="santhosh@nec.edu.in",
        roll_no="23F11A3323",
        password_hash=hash_password("student123"),
        role="student",
        department="CSE (AI & ML)",
    )
    db.add_all([faculty, chetan, arshad, santhosh])
    db.commit()
    for u in (faculty, chetan, arshad, santhosh):
        db.refresh(u)

    # 1. Academic Material & Quiz: Machine Learning Fundamentals
    ml_text = (
        "Supervised Machine Learning maps input features X to target labels Y using labeled training data. "
        "Gradient Descent iteratively updates model weights opposite to the gradient of the loss function scaled by learning rate alpha. "
        "The Bias-Variance Tradeoff explains generalization error: high bias causes underfitting, while high variance causes overfitting. "
        "L2 Regularization (Ridge) penalizes squared weights to reduce overfitting. "
        "For imbalanced classification, Precision, Recall, and F1-score are more informative than raw Accuracy."
    )
    ml_material = StudyMaterial(
        faculty_id=faculty.id,
        title="Lecture 04: Supervised Learning & Generalization",
        track="academic",
        subject="Machine Learning",
        source_type="text",
        extracted_text=ml_text,
        cleaned_chunks_json=[ml_text],
    )
    db.add(ml_material)
    db.commit()
    db.refresh(ml_material)

    ml_quiz = Quiz(
        title="ML Post-Lecture Instant Quiz: Generalization & Metrics",
        description="Immediate check covering Gradient Descent, Bias-Variance Tradeoff, Regularization, and Evaluation Metrics.",
        track="academic",
        subject="Machine Learning",
        quiz_type="standard",
        duration_seconds=360,
        status="published",
        created_by=faculty.id,
    )
    db.add(ml_quiz)
    db.commit()
    db.refresh(ml_quiz)

    ml_questions = [
        Question(
            material_id=ml_material.id,
            quiz_id=ml_quiz.id,
            question_text="What does high variance in a machine learning model typically indicate?",
            options_json=[
                "The model underfits the training data",
                "The model overfits training noise and generalizes poorly to unseen data",
                "The learning rate is zero",
                "The dataset has too few features",
            ],
            correct_option=1,
            explanation="High variance means the model captures training-set noise closely, causing low training error but high test error (overfitting).",
            difficulty="Easy",
            concept="Bias-Variance Tradeoff",
            track="academic",
            subject="Machine Learning",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            material_id=ml_material.id,
            quiz_id=ml_quiz.id,
            question_text="Which evaluation metric is most reliable when classifying rare fraud cases in an imbalanced dataset (1% positive)?",
            options_json=[
                "Raw Classification Accuracy",
                "F1-Score (harmonic mean of Precision and Recall)",
                "Mean Squared Error",
                "Training Loss only",
            ],
            correct_option=1,
            explanation="A model predicting all negatives achieves 99% accuracy on 1% positive data; Precision, Recall, and F1-score measure minority-class effectiveness.",
            difficulty="Easy",
            concept="Evaluation Metrics",
            track="academic",
            subject="Machine Learning",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            material_id=ml_material.id,
            quiz_id=ml_quiz.id,
            question_text="In Gradient Descent, what happens if the learning rate (alpha) is chosen too large?",
            options_json=[
                "Weights always converge faster to the exact global minimum",
                "Updates may overshoot the minimum and cause the loss to diverge",
                "The gradient automatically becomes zero",
                "L2 regularization stops working",
            ],
            correct_option=1,
            explanation="An excessively large step size causes parameter updates to jump across the valley of the loss surface, oscillating or diverging.",
            difficulty="Medium",
            concept="Gradient Descent",
            track="academic",
            subject="Machine Learning",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            material_id=ml_material.id,
            quiz_id=ml_quiz.id,
            question_text="How does L2 (Ridge) regularization help control model complexity?",
            options_json=[
                "By adding the sum of squared weights multiplied by lambda to the loss function",
                "By deleting 50% of the training rows randomly",
                "By forcing all activation functions to be linear",
                "By doubling the polynomial degree of features",
            ],
            correct_option=0,
            explanation="L2 regularization adds lambda * ||w||^2 to the objective, shrinking large weights smoothly and reducing variance.",
            difficulty="Medium",
            concept="Regularization",
            track="academic",
            subject="Machine Learning",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            material_id=ml_material.id,
            quiz_id=ml_quiz.id,
            question_text="A model has 99% training accuracy and 61% validation accuracy. Which intervention directly addresses this gap?",
            options_json=[
                "Increase polynomial feature degree and remove regularization",
                "Apply regularization, gather more diverse training data, or reduce model complexity",
                "Train for 500 additional epochs without early stopping",
                "Evaluate only on the training split",
            ],
            correct_option=1,
            explanation="99% train vs 61% validation indicates overfitting (high variance). Regularization, simpler hypotheses, or more data reduce variance.",
            difficulty="Hard",
            concept="Bias-Variance Tradeoff",
            track="academic",
            subject="Machine Learning",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            material_id=ml_material.id,
            quiz_id=ml_quiz.id,
            question_text="Why is k-fold Cross-Validation preferred over a single train/test split for small-to-medium datasets?",
            options_json=[
                "It eliminates the need for feature scaling",
                "Every sample is used for both training and validation, reducing variance in performance estimates",
                "It guarantees zero bias on unseen production data",
                "It reduces training compute time by k times",
            ],
            correct_option=1,
            explanation="Averaging validation scores across k folds gives a lower-variance estimate of generalization error than a single split.",
            difficulty="Hard",
            concept="Cross-Validation",
            track="academic",
            subject="Machine Learning",
            status="published",
            reviewed_by=faculty.id,
        ),
    ]
    db.add_all(ml_questions)

    # 2. CRT Aptitude Quiz
    apt_quiz = Quiz(
        title="CRT Placement Sprint: Quantitative Aptitude",
        description="Timed campus recruitment test covering Percentages, Time & Work, Probability, and Speed & Distance.",
        track="aptitude",
        subject="CRT Quantitative Aptitude",
        quiz_type="standard",
        duration_seconds=300,
        status="published",
        created_by=faculty.id,
    )
    db.add(apt_quiz)
    db.commit()
    db.refresh(apt_quiz)

    apt_questions = [
        Question(
            quiz_id=apt_quiz.id,
            question_text="A laptop price is marked up by 25% and then sold at a 20% discount. What is the net percentage change?",
            options_json=["0% (no profit/loss)", "5% profit", "5% loss", "4% profit"],
            correct_option=0,
            explanation="100 -> +25% = 125. Then 20% discount on 125 = 125 * 0.8 = 100. Net change = 0%.",
            difficulty="Easy",
            concept="Percentages & Discounts",
            track="aptitude",
            subject="CRT Quantitative Aptitude",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=apt_quiz.id,
            question_text="Pipe A fills a tank in 12 hours and Pipe B fills it in 18 hours. Working together, how long will they take?",
            options_json=["6.5 hours", "7.2 hours", "7.5 hours", "8 hours"],
            correct_option=1,
            explanation="Combined rate = 1/12 + 1/18 = 5/36 tank/hour. Total time = 36/5 = 7.2 hours.",
            difficulty="Medium",
            concept="Time & Work",
            track="aptitude",
            subject="CRT Quantitative Aptitude",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=apt_quiz.id,
            question_text="Two fair six-sided dice are rolled simultaneously. What is the probability that the sum is 9?",
            options_json=["1/12", "1/9", "1/6", "5/36"],
            correct_option=1,
            explanation="Favorable outcomes for sum 9: (3,6), (4,5), (5,4), (6,3) = 4 out of 36 -> 4/36 = 1/9.",
            difficulty="Medium",
            concept="Probability",
            track="aptitude",
            subject="CRT Quantitative Aptitude",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=apt_quiz.id,
            question_text="A car travels from A to B at 60 km/h and returns at 40 km/h. What is the average speed for the round trip?",
            options_json=["50 km/h", "48 km/h", "52 km/h", "45 km/h"],
            correct_option=1,
            explanation="Average speed for equal distances = 2ab / (a + b) = (2 * 60 * 40) / 100 = 48 km/h.",
            difficulty="Hard",
            concept="Time, Speed & Distance",
            track="aptitude",
            subject="CRT Quantitative Aptitude",
            status="published",
            reviewed_by=faculty.id,
        ),
    ]
    db.add_all(apt_questions)

    # 3. CRT Coding Quiz
    coding_quiz = Quiz(
        title="CRT Technical Assessment: DSA & Algorithms",
        description="Core data structures, time complexity, hashing, and dynamic programming questions for coding interviews.",
        track="coding",
        subject="Data Structures & Algorithms",
        quiz_type="standard",
        duration_seconds=360,
        status="published",
        created_by=faculty.id,
    )
    db.add(coding_quiz)
    db.commit()
    db.refresh(coding_quiz)

    coding_questions = [
        Question(
            quiz_id=coding_quiz.id,
            question_text="Which traversal of a Binary Search Tree (BST) produces node values in sorted ascending order?",
            options_json=["Pre-order", "In-order", "Post-order", "Level-order"],
            correct_option=1,
            explanation="In-order traversal visits Left -> Root -> Right, yielding ascending order in a valid BST.",
            difficulty="Easy",
            concept="Trees & BST",
            track="coding",
            subject="Data Structures & Algorithms",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=coding_quiz.id,
            question_text="What is the worst-case time complexity of Quicksort when the pivot is consistently the smallest or largest element?",
            options_json=["O(N)", "O(N log N)", "O(N^2)", "O(log N)"],
            correct_option=2,
            explanation="Unbalanced partitions of sizes 0 and N-1 lead to T(N) = T(N-1) + O(N) = O(N^2).",
            difficulty="Medium",
            concept="Time Complexity",
            track="coding",
            subject="Data Structures & Algorithms",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=coding_quiz.id,
            question_text="Which algorithm finds the shortest path in an unweighted graph in O(V + E) time?",
            options_json=["Depth-First Search (DFS)", "Breadth-First Search (BFS)", "Floyd-Warshall", "Kruskal's Algorithm"],
            correct_option=1,
            explanation="BFS explores vertices level by level by edge count, guaranteeing shortest paths in unweighted graphs.",
            difficulty="Medium",
            concept="Graph Algorithms",
            track="coding",
            subject="Data Structures & Algorithms",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=coding_quiz.id,
            question_text="In the Two-Sum problem on an unsorted array of N integers, using a Hash Map reduces time complexity from O(N^2) to:",
            options_json=["O(N log N)", "O(N)", "O(log N)", "O(1)"],
            correct_option=1,
            explanation="Storing seen numbers in a hash map allows O(1) complement lookup per element, giving O(N) overall time.",
            difficulty="Easy",
            concept="Hashing",
            track="coding",
            subject="Data Structures & Algorithms",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=coding_quiz.id,
            question_text="Which property must hold for a problem to be solved effectively via Dynamic Programming?",
            options_json=[
                "Greedy choice alone is sufficient",
                "Overlapping subproblems and optimal substructure",
                "Graph must contain negative cycles",
                "Input array must always be sorted",
            ],
            correct_option=1,
            explanation="DP caches solutions to overlapping subproblems and combines optimal sub-solutions via optimal substructure.",
            difficulty="Hard",
            concept="Dynamic Programming",
            track="coding",
            subject="Data Structures & Algorithms",
            status="published",
            reviewed_by=faculty.id,
        ),
    ]
    db.add_all(coding_questions)

    # 4. CRT Reasoning & Verbal Quiz
    rv_quiz = Quiz(
        title="CRT Aptitude Pack: Reasoning & Verbal Ability",
        description="Syllogisms, number series, grammar correction, and reading inference.",
        track="reasoning",
        subject="Logical Reasoning & Verbal",
        quiz_type="standard",
        duration_seconds=240,
        status="published",
        created_by=faculty.id,
    )
    db.add(rv_quiz)
    db.commit()
    db.refresh(rv_quiz)

    rv_questions = [
        Question(
            quiz_id=rv_quiz.id,
            question_text="Find the missing number in the series: 2, 6, 12, 20, 30, ?",
            options_json=["36", "40", "42", "44"],
            correct_option=2,
            explanation="Differences are +4, +6, +8, +10, so next difference is +12: 30 + 12 = 42.",
            difficulty="Easy",
            concept="Number Series",
            track="reasoning",
            subject="Logical Reasoning & Verbal",
            status="published",
            reviewed_by=faculty.id,
        ),
        Question(
            quiz_id=rv_quiz.id,
            question_text="Choose the word most opposite in meaning to 'EPHEMERAL':",
            options_json=["Transient", "Perpetual", "Fragile", "Brief"],
            correct_option=1,
            explanation="'Ephemeral' means short-lived; its antonym is 'perpetual' (everlasting).",
            difficulty="Medium",
            concept="Antonyms & Vocabulary",
            track="verbal",
            subject="Logical Reasoning & Verbal",
            status="published",
            reviewed_by=faculty.id,
        ),
    ]
    db.add_all(rv_questions)

    # 5. Two Draft Questions sitting in Faculty Review Gate
    draft_q1 = Question(
        material_id=ml_material.id,
        question_text="Which technique randomly drops neuron activations during training to prevent co-adaptation?",
        options_json=["Dropout", "Batch Size Scaling", "Label Encoding", "One-Hot Hashing"],
        correct_option=0,
        explanation="Dropout randomly zeroes activations during training steps, acting as an implicit ensemble regularizer.",
        difficulty="Medium",
        concept="Regularization",
        track="academic",
        subject="Machine Learning",
        status="draft",
    )
    draft_q2 = Question(
        material_id=ml_material.id,
        question_text="What is the primary goal of Mini-Batch Gradient Descent compared to full-batch Gradient Descent?",
        options_json=[
            "Avoid computing gradients completely",
            "Balance noisy fast updates of SGD with stable vectorized updates of batch GD",
            "Guarantee zero training loss in one epoch",
            "Eliminate the learning rate hyperparameter",
        ],
        correct_option=1,
        explanation="Mini-batches leverage GPU/vectorized parallelism while introducing helpful stochasticity to escape shallow local minima.",
        difficulty="Hard",
        concept="Gradient Descent",
        track="academic",
        subject="Machine Learning",
        status="draft",
    )
    db.add_all([draft_q1, draft_q2])
    db.commit()

    # Refresh ML questions to seed realistic baseline attempts for Leaderboard & Weak Concept Demo
    db.refresh(ml_quiz)
    ml_qs = list(db.scalars(select(Question).where(Question.quiz_id == ml_quiz.id).order_by(Question.id.asc())))

    now = datetime.now(timezone.utc)

    def _seed_attempt(student: User, picks: list[int], minutes_ago: int, duration_s: int):
        started = now - timedelta(minutes=minutes_ago)
        att = AssessmentAttempt(
            quiz_id=ml_quiz.id,
            student_id=student.id,
            attempt_mode="assessment",
            started_at=started,
            expires_at=started + timedelta(seconds=ml_quiz.duration_seconds),
            submitted_at=started + timedelta(seconds=duration_s),
            auto_submitted=False,
            status="submitted",
            time_taken_seconds=duration_s,
            total_questions=len(ml_qs),
        )
        db.add(att)
        db.commit()
        db.refresh(att)

        pts_map = {"Easy": 1.0, "Medium": 2.0, "Hard": 3.0}
        score = 0.0
        max_score = 0.0
        correct = 0
        c_stats: dict[str, dict[str, int]] = {}
        for q, sel in zip(ml_qs, picks):
            ok = sel == q.correct_option
            p = pts_map[q.difficulty]
            max_score += p
            if ok:
                score += p
                correct += 1
            st = c_stats.setdefault(q.concept, {"total": 0, "correct": 0})
            st["total"] += 1
            if ok:
                st["correct"] += 1
            db.add(
                AttemptAnswer(
                    attempt_id=att.id,
                    question_id=q.id,
                    selected_option=sel,
                    is_correct=ok,
                    concept=q.concept,
                    difficulty=q.difficulty,
                )
            )
        att.score = score
        att.max_score = max_score
        att.correct_count = correct
        att.accuracy_pct = round((correct / len(ml_qs)) * 100.0, 2)

        for concept, counts in c_stats.items():
            acc = round((counts["correct"] / counts["total"]) * 100.0, 2)
            db.add(
                ConceptMastery(
                    student_id=student.id,
                    concept=concept,
                    track="academic",
                    subject="Machine Learning",
                    total_attempted=counts["total"],
                    correct_count=counts["correct"],
                    accuracy_pct=acc,
                    baseline_accuracy_pct=acc,
                    improvement_delta=0.0,
                    is_weak=acc < 65.0,
                )
            )
        db.commit()

    # Arshad: 5/6 correct (Rank 1 initially)
    _seed_attempt(arshad, [1, 1, 1, 0, 1, 0], minutes_ago=45, duration_s=142)
    # Chetan: 3/6 correct — weak in Bias-Variance Tradeoff & Gradient Descent (ready for Practice & Reassessment!)
    _seed_attempt(chetan, [0, 1, 0, 0, 2, 1], minutes_ago=30, duration_s=185)
    # Santhosh: 4/6 correct (Rank 2)
    _seed_attempt(santhosh, [1, 1, 1, 2, 1, 0], minutes_ago=20, duration_s=168)

    # Update rank snapshots on seeded attempts
    from app.services.assessment_engine import compute_quiz_rank

    for att in db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.quiz_id == ml_quiz.id)):
        rank, _ = compute_quiz_rank(db, ml_quiz.id, att.id)
        att.rank_snapshot = rank
    db.commit()
