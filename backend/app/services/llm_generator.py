from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Tuple

import httpx
from pydantic import ValidationError

from app.config import settings
from app.schemas import DifficultyType, GeneratedMCQSchema, TrackType
from app.services.ingestion import extract_candidate_concepts


SYSTEM_PROMPT = """You are an expert university professor and competitive placement (CRT) assessment designer.
Generate multiple-choice questions strictly from the provided educational content and difficulty distribution.

Return ONLY a valid JSON array (no markdown fences, no commentary) where every item matches this exact schema:
{
  "question": "Clear, unambiguous question text",
  "options": ["Option A", "Option B", "Option C", "Option D"],
  "correct_option": 0,
  "explanation": "Concise pedagogical explanation of why the correct option is right and others are not",
  "difficulty": "Easy" | "Medium" | "Hard",
  "concept": "Specific sub-concept name (2-5 words)",
  "track": "academic" | "aptitude" | "reasoning" | "verbal" | "coding"
}
Rules:
- Exactly 4 distinct options per question.
- correct_option MUST be an integer index: 0, 1, 2, or 3.
- Distribute difficulty counts accurately according to the request.
"""


def build_generation_prompt(
    *,
    content_chunks: List[str],
    track: TrackType,
    subject: str,
    easy_count: int,
    medium_count: int,
    hard_count: int,
) -> str:
    context = "\n\n---\n\n".join(content_chunks[:6])
    total = easy_count + medium_count + hard_count
    return (
        f"Track: {track}\n"
        f"Subject / Topic: {subject}\n"
        f"Total Questions Required: {total}\n"
        f"Difficulty Engine Targets: Easy={easy_count}, Medium={medium_count}, Hard={hard_count}\n\n"
        f"Source Content:\n{context}\n\n"
        "Generate the JSON array now."
    )


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    # Extract outermost JSON array if extra prose slipped in
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return cleaned


def parse_and_validate_mcqs(raw_text: str, default_track: TrackType) -> List[GeneratedMCQSchema]:
    """Parse LLM response text and enforce strict GeneratedMCQSchema validation."""
    cleaned = _strip_json_fences(raw_text)
    data = json.loads(cleaned)
    if isinstance(data, dict) and "questions" in data:
        data = data["questions"]
    if not isinstance(data, list):
        raise ValueError("LLM output must be a JSON array of question objects")

    validated: List[GeneratedMCQSchema] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        item.setdefault("track", default_track)
        # Normalize letter answers ("A"-"D") if a model returned a letter
        ans = item.get("correct_option")
        if isinstance(ans, str):
            mapping = {"A": 0, "B": 1, "C": 2, "D": 3}
            item["correct_option"] = mapping.get(ans.strip().upper(), 0)
        try:
            validated.append(GeneratedMCQSchema.model_validate(item))
        except ValidationError:
            continue
    if not validated:
        raise ValueError("No valid MCQs passed strict schema validation")
    return validated


def _call_gemini(prompt: str, default_track: TrackType) -> List[GeneratedMCQSchema]:
    from google import genai

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=f"{SYSTEM_PROMPT}\n\n{prompt}",
    )
    return parse_and_validate_mcqs(response.text or "", default_track=default_track)


def _call_openai(prompt: str, default_track: TrackType) -> List[GeneratedMCQSchema]:
    headers = {
        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.OPENAI_MODEL,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    with httpx.Client(timeout=45.0) as client:
        resp = client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
    return parse_and_validate_mcqs(content, default_track=default_track)


# Curated fallback banks so offline generation produces authentic, non-repetitive MCQs
_TRACK_FALLBACK_BANK: Dict[str, List[Dict[str, Any]]] = {
    "aptitude": [
        {
            "difficulty": "Easy",
            "concept": "Percentages & Ratios",
            "question": "If a student's quiz score improves from 50 to 65 after targeted practice, what is the percentage increase?",
            "options": ["15%", "25%", "30%", "35%"],
            "correct_option": 2,
            "explanation": "Percentage increase = ((65 - 50) / 50) * 100 = (15 / 50) * 100 = 30%.",
        },
        {
            "difficulty": "Easy",
            "concept": "Averages",
            "question": "The average score of 5 students is 72. If a 6th student scores 90, what is the new class average?",
            "options": ["74", "75", "76", "78"],
            "correct_option": 1,
            "explanation": "Total = 5 * 72 + 90 = 360 + 90 = 450. New average = 450 / 6 = 75.",
        },
        {
            "difficulty": "Medium",
            "concept": "Time, Speed & Distance",
            "question": "A train 180 m long passes a signal pole in 9 seconds. What is its speed in km/h?",
            "options": ["60 km/h", "64 km/h", "72 km/h", "80 km/h"],
            "correct_option": 2,
            "explanation": "Speed = 180 / 9 = 20 m/s. Converting to km/h: 20 * (18 / 5) = 72 km/h.",
        },
        {
            "difficulty": "Medium",
            "concept": "Time & Work",
            "question": "A can complete a project in 10 days and B in 15 days. Working together, in how many days will they finish?",
            "options": ["5 days", "6 days", "7 days", "8 days"],
            "correct_option": 1,
            "explanation": "Combined rate = 1/10 + 1/15 = 5/30 = 1/6 per day, so 6 days.",
        },
        {
            "difficulty": "Hard",
            "concept": "Profit, Loss & Mixtures",
            "question": "Two vessels contain milk and water in ratios 3:1 and 5:3. In what ratio should they be mixed to obtain a 2:1 mixture?",
            "options": ["1:2", "2:1", "3:4", "4:3"],
            "correct_option": 0,
            "explanation": "Milk fractions are 3/4 and 5/8; target is 2/3. By alligation: (2/3 - 5/8) : (3/4 - 2/3) = 1/24 : 1/12 = 1:2.",
        },
        {
            "difficulty": "Hard",
            "concept": "Permutations & Probability",
            "question": "From a group of 4 boys and 3 girls, in how many ways can a committee of 3 be formed with at least 1 girl?",
            "options": ["25", "30", "31", "35"],
            "correct_option": 2,
            "explanation": "Total ways C(7,3) = 35 minus all-boys ways C(4,3) = 4 gives 35 - 4 = 31.",
        },
    ],
    "reasoning": [
        {
            "difficulty": "Easy",
            "concept": "Number Series",
            "question": "Find the next term in the series: 3, 9, 27, 81, ?",
            "options": ["162", "216", "243", "324"],
            "correct_option": 2,
            "explanation": "Each term is multiplied by 3: 81 * 3 = 243.",
        },
        {
            "difficulty": "Easy",
            "concept": "Coding & Decoding",
            "question": "If 'LOGIC' is coded as 'MPHID' (each letter shifted +1), how is 'BRAIN' coded?",
            "options": ["CSBJO", "CSBKO", "CRBJO", "DTBJO"],
            "correct_option": 0,
            "explanation": "Shifting each letter forward by 1: B->C, R->S, A->B, I->J, N->O gives 'CSBJO'.",
        },
        {
            "difficulty": "Medium",
            "concept": "Syllogisms & Deduction",
            "question": "Statements: All models are algorithms. Some algorithms are neural networks. Conclusion I: Some models are neural networks. Conclusion II: Some algorithms are models.",
            "options": ["Only I follows", "Only II follows", "Both I and II follow", "Neither follows"],
            "correct_option": 1,
            "explanation": "Since all models are algorithms, it necessarily follows that some algorithms are models (Conclusion II). Conclusion I is only a possibility.",
        },
        {
            "difficulty": "Medium",
            "concept": "Direction Sense",
            "question": "Ravi walks 10 m North, turns Right and walks 15 m, then turns Right and walks 10 m. How far and in which direction is he from the start?",
            "options": ["15 m East", "15 m West", "10 m North", "25 m South"],
            "correct_option": 0,
            "explanation": "10 m North and 10 m South cancel vertically; he moved 15 m East.",
        },
        {
            "difficulty": "Hard",
            "concept": "Blood Relations & Seating",
            "question": "Six students A, B, C, D, E, F sit in a circle facing center. B is between F and C. A is between E and D. F is to the immediate left of D. Who sits opposite to F?",
            "options": ["A", "B", "C", "E"],
            "correct_option": 3,
            "explanation": "Clockwise order is D-F-B-C-E-A (or reverse). In a 6-seat circle, E is 3 places away from F, hence opposite F.",
        },
        {
            "difficulty": "Hard",
            "concept": "Data Sufficiency",
            "question": "Is integer X even? Statement I: X + Y is odd. Statement II: 2X + Y is even.",
            "options": [
                "Statement I alone is sufficient",
                "Statement II alone is sufficient",
                "Both I and II together are sufficient",
                "Neither statement is sufficient",
            ],
            "correct_option": 2,
            "explanation": "From II, 2X + Y is even => Y must be even. Substituting even Y into I (X + Y is odd) forces X to be odd, answering 'No' definitively.",
        },
    ],
    "verbal": [
        {
            "difficulty": "Easy",
            "concept": "Synonyms & Vocabulary",
            "question": "Choose the closest synonym for 'MITIGATE':",
            "options": ["Aggravate", "Alleviate", "Fabricate", "Procrastinate"],
            "correct_option": 1,
            "explanation": "'Mitigate' means to make less severe or painful, which matches 'alleviate'.",
        },
        {
            "difficulty": "Easy",
            "concept": "Antonyms & Vocabulary",
            "question": "Choose the word most opposite in meaning to 'PRAGMATIC':",
            "options": ["Practical", "Idealistic", "Realistic", "Efficient"],
            "correct_option": 1,
            "explanation": "'Pragmatic' means dealing with things practically; its opposite is 'idealistic'.",
        },
        {
            "difficulty": "Medium",
            "concept": "Sentence Correction",
            "question": "Identify the grammatically correct sentence:",
            "options": [
                "Neither the faculty nor the students was aware of the schedule change.",
                "Neither the faculty nor the students were aware of the schedule change.",
                "Neither the faculty or the students were aware of the schedule change.",
                "Neither the faculty nor the students has been aware of the schedule change.",
            ],
            "correct_option": 1,
            "explanation": "With 'neither...nor', the verb agrees with the nearer subject ('students', plural -> 'were').",
        },
        {
            "difficulty": "Medium",
            "concept": "Prepositions & Idioms",
            "question": "Choose the correct option to complete: 'The committee decided to ______ the meeting until next Monday.'",
            "options": ["call off", "put off", "look into", "carry out"],
            "correct_option": 1,
            "explanation": "'Put off' means to postpone, whereas 'call off' means to cancel permanently.",
        },
        {
            "difficulty": "Hard",
            "concept": "Critical Reading & Inference",
            "question": "If an assessment provides immediate concept-level feedback rather than delayed end-term grades, what primary pedagogical shift occurs?",
            "options": [
                "Summative ranking replaces learning completely",
                "Formative remediation happens before misconceptions solidify",
                "Students no longer need faculty guidance",
                "Difficulty calibration becomes unnecessary",
            ],
            "correct_option": 1,
            "explanation": "Immediate feedback transforms evaluation into formative assessment, allowing gaps to be addressed early.",
        },
    ],
    "coding": [
        {
            "difficulty": "Easy",
            "concept": "Time Complexity",
            "question": "What is the average-case time complexity of binary search on a sorted array of N elements?",
            "options": ["O(N)", "O(log N)", "O(N log N)", "O(1)"],
            "correct_option": 1,
            "explanation": "Binary search halves the search interval at each comparison, giving O(log N) complexity.",
        },
        {
            "difficulty": "Easy",
            "concept": "Stacks & Queues",
            "question": "Which data structure follows the Last-In, First-Out (LIFO) principle and is used to manage function call frames?",
            "options": ["Queue", "Stack", "Priority Queue", "Hash Table"],
            "correct_option": 1,
            "explanation": "A Stack pushes and pops from the top (LIFO), matching the runtime call stack.",
        },
        {
            "difficulty": "Medium",
            "concept": "Data Structures & Hashing",
            "question": "Which data structure provides O(1) average lookup and is ideal for detecting duplicates in a single pass?",
            "options": ["Linked List", "Binary Search Tree", "Hash Set", "Min Heap"],
            "correct_option": 2,
            "explanation": "A Hash Set supports expected O(1) insertion and membership checks.",
        },
        {
            "difficulty": "Medium",
            "concept": "Sorting Algorithms",
            "question": "Which sorting algorithm guarantees O(N log N) worst-case time complexity and is stable?",
            "options": ["Quick Sort", "Merge Sort", "Selection Sort", "Heap Sort"],
            "correct_option": 1,
            "explanation": "Merge Sort always runs in O(N log N) time and preserves the relative order of equal keys (stable).",
        },
        {
            "difficulty": "Hard",
            "concept": "Dynamic Programming",
            "question": "In 0/1 Knapsack with N items and capacity W, what is the space complexity after optimizing the 2D DP table to a 1D array?",
            "options": ["O(N)", "O(W)", "O(N * W)", "O(log W)"],
            "correct_option": 1,
            "explanation": "Iterating capacity backwards from W down to item weight lets us reuse a single 1D array of size O(W).",
        },
    ],
}

_ACADEMIC_TOPIC_BANKS: List[Tuple[Tuple[str, ...], List[Dict[str, Any]]]] = [
    (
        ("decision tree", "entropy", "gini", "random forest", "pruning"),
        [
            {
                "difficulty": "Easy",
                "concept": "Entropy & Impurity",
                "question": "What does an Entropy value of 0 at a Decision Tree node indicate?",
                "options": [
                    "Equal split between all classes",
                    "The node is pure and all samples belong to a single class",
                    "The tree has reached maximum overfitting",
                    "Missing values exist in the feature column",
                ],
                "correct_option": 1,
                "explanation": "Zero entropy means zero uncertainty — every sample at that node shares the same target label.",
            },
            {
                "difficulty": "Easy",
                "concept": "Information Gain",
                "question": "How does the ID3 / C4.5 algorithm choose which feature to split on at each node?",
                "options": [
                    "Selects the feature with highest Information Gain",
                    "Selects the feature with highest Entropy after splitting",
                    "Always splits alphabetically by column name",
                    "Selects the feature with the fewest unique values only",
                ],
                "correct_option": 0,
                "explanation": "Information Gain measures the reduction in entropy achieved by splitting on a feature; higher gain is preferred.",
            },
            {
                "difficulty": "Medium",
                "concept": "Tree Pruning",
                "question": "Why is pruning applied to a fully grown Decision Tree?",
                "options": [
                    "To increase training accuracy to 100%",
                    "To remove low-gain branches and prevent overfitting on noise",
                    "To convert classification trees into linear regression",
                    "To eliminate the root node",
                ],
                "correct_option": 1,
                "explanation": "Unpruned trees memorize noise in training data; pruning trades a small training-score drop for better generalization.",
            },
            {
                "difficulty": "Medium",
                "concept": "Gini Impurity",
                "question": "For a binary node with 50% positive and 50% negative samples, what is the Gini Impurity?",
                "options": ["0.0", "0.25", "0.5", "1.0"],
                "correct_option": 2,
                "explanation": "Gini = 1 - (0.5^2 + 0.5^2) = 1 - (0.25 + 0.25) = 0.5 (maximum binary impurity).",
            },
            {
                "difficulty": "Hard",
                "concept": "Random Forests & Bagging",
                "question": "How does Random Forest reduce the high variance of individual Decision Trees?",
                "options": [
                    "By training all trees sequentially on misclassified weights (boosting)",
                    "By training each tree on a bootstrap sample with random feature subsets at splits and averaging predictions",
                    "By forcing every tree to have depth 1",
                    "By sharing identical weights across all leaves",
                ],
                "correct_option": 1,
                "explanation": "Bootstrap aggregating (bagging) plus random feature subspacing decorrelates trees, lowering ensemble variance.",
            },
        ],
    ),
    (
        ("dbms", "normalization", "acid", "sql", "1nf", "2nf", "3nf", "transaction"),
        [
            {
                "difficulty": "Easy",
                "concept": "ACID Properties",
                "question": "In DBMS transactions, what does the 'A' (Atomicity) property guarantee?",
                "options": [
                    "Data is encrypted at rest",
                    "Either all operations of a transaction succeed together or none take effect",
                    "Concurrent transactions always run one by one",
                    "Tables have atomic primary keys only",
                ],
                "correct_option": 1,
                "explanation": "Atomicity ensures 'all-or-nothing' execution via rollback if any step fails.",
            },
            {
                "difficulty": "Medium",
                "concept": "Normalization Forms",
                "question": "Which anomaly is specifically eliminated when converting a relation from 2NF to Third Normal Form (3NF)?",
                "options": [
                    "Multi-valued attributes",
                    "Partial functional dependency",
                    "Transitive dependency of non-key attributes on the primary key",
                    "Missing foreign key indexes",
                ],
                "correct_option": 2,
                "explanation": "2NF removes partial dependencies; 3NF removes transitive dependencies (A -> B -> C).",
            },
            {
                "difficulty": "Hard",
                "concept": "Concurrency & Isolation",
                "question": "Which transaction isolation anomaly occurs when a transaction re-executes a range query and sees newly inserted rows committed by another transaction?",
                "options": ["Dirty Read", "Lost Update", "Phantom Read", "Deadlock"],
                "correct_option": 2,
                "explanation": "A Phantom Read happens when new rows matching a WHERE condition are inserted and committed mid-transaction.",
            },
        ],
    ),
    (
        ("neural", "deep learning", "backpropagation", "cnn", "transformer", "activation"),
        [
            {
                "difficulty": "Easy",
                "concept": "Activation Functions",
                "question": "Why are non-linear activation functions (like ReLU) essential in hidden layers of a neural network?",
                "options": [
                    "Without non-linearity, stacked layers collapse into a single linear transformation",
                    "They reduce GPU memory usage by half",
                    "They eliminate the need for training labels",
                    "They force all outputs to be negative",
                ],
                "correct_option": 0,
                "explanation": "A composition of linear matrices is still linear; non-linear activations allow learning complex decision boundaries.",
            },
            {
                "difficulty": "Medium",
                "concept": "Backpropagation",
                "question": "Which calculus rule enables Backpropagation to compute gradients from the output loss backward to early layers?",
                "options": ["Bayes' Theorem", "Chain Rule", "L'Hopital's Rule", "Simpson's Rule"],
                "correct_option": 1,
                "explanation": "The Chain Rule decomposes dL/dW across nested layer activations efficiently.",
            },
            {
                "difficulty": "Hard",
                "concept": "Gradient Vanishing",
                "question": "Why does ReLU help mitigate the vanishing gradient problem compared to Sigmoid in deep networks?",
                "options": [
                    "ReLU has a constant gradient of 1 for positive inputs instead of saturating near 0",
                    "ReLU outputs probabilities between 0 and 1",
                    "ReLU removes the bias term from every layer",
                    "ReLU doubles the learning rate automatically",
                ],
                "correct_option": 0,
                "explanation": "Sigmoid's derivative maxes at 0.25 and approaches 0 at extremes, whereas ReLU maintains derivative 1 for x > 0.",
            },
        ],
    ),
]


def _synthesize_academic_mcq(
    sentence: str,
    concept: str,
    subject: str,
    track: TrackType,
    difficulty: DifficultyType,
    idx: int,
    all_concepts: List[str],
) -> GeneratedMCQSchema:
    """Create a clean, readable comprehension MCQ grounded in the uploaded lecture text."""
    clean_sent = sentence.strip().rstrip(".")
    # Extract meaningful keywords from the sentence for clean fill-in-the-blank or concept identification
    words = re.findall(r"\b[A-Za-z][A-Za-z0-9-]{3,}\b", clean_sent)
    stop = {
        "that", "this", "with", "from", "into", "which", "where", "when", "they", "their",
        "there", "these", "those", "have", "been", "were", "will", "would", "could", "should",
        "about", "between", "through", "during", "while", "using", "based", "more", "most",
        "such", "only", "also", "other", "than", "then", "into", "each", "some", "many",
    }
    keywords = [w for w in words if w.lower() not in stop and w.lower() != subject.lower()]
    target_term = keywords[-1] if keywords else concept

    distractors = [c for c in all_concepts if c.lower() != target_term.lower() and c.lower() != concept.lower()]
    generic_pool = [
        "Linear Approximation",
        "Random Sampling",
        "Manual Indexing",
        "Fixed Partitioning",
        "Unweighted Averaging",
    ]
    for g in generic_pool:
        if len(distractors) >= 3:
            break
        if g.lower() != target_term.lower():
            distractors.append(g)

    if difficulty == "Easy" and len(clean_sent) > 35 and target_term in clean_sent:
        blanked = re.sub(rf"\b{re.escape(target_term)}\b", "______", clean_sent, count=1)
        question = f"Complete the statement from {subject}: \"{blanked[:190]}.\""
        options = [target_term, distractors[0], distractors[1], distractors[2]]
        correct_idx = 0
        explanation = f"From the lecture material: \"{clean_sent[:180]}.\""
    elif difficulty == "Medium":
        question = f"According to the {subject} material on {concept}, which statement is accurate?"
        summary_opt = clean_sent[:150] + ("..." if len(clean_sent) > 150 else "")
        options = [
            f"{concept} cannot be applied within {subject}.",
            summary_opt,
            f"{concept} works only when {distractors[0]} is disabled.",
            f"{concept} is identical to {distractors[1]} in every scenario.",
        ]
        correct_idx = 1
        explanation = f"The source notes state: \"{summary_opt}\""
    else:
        question = f"Which conclusion is directly supported by this excerpt on {concept} in {subject}?"
        summary_opt = clean_sent[:140] + ("..." if len(clean_sent) > 140 else "")
        options = [
            f"It contradicts core principles of {subject}.",
            f"It applies only to {distractors[0]} and never to {concept}.",
            summary_opt,
            f"It removes the need to evaluate {concept}.",
        ]
        correct_idx = 2
        explanation = f"Key takeaway from the material: \"{summary_opt}\""

    shift = idx % 4
    rotated = options[-shift:] + options[:-shift] if shift else options
    new_correct = (correct_idx + shift) % 4

    return GeneratedMCQSchema(
        question=question,
        options=rotated,
        correct_option=new_correct,
        explanation=explanation,
        difficulty=difficulty,
        concept=concept[:100],
        track=track,
    )


def _select_curated_bank(track: TrackType, subject: str, full_text: str) -> List[Dict[str, Any]]:
    """Pick the best matching curated offline bank based on track and topic keywords."""
    haystack = f"{subject} {full_text}".lower()
    if track in _TRACK_FALLBACK_BANK:
        return _TRACK_FALLBACK_BANK[track]
    # Check if user typed a CRT topic while leaving track='academic'
    if any(k in haystack for k in ("reasoning", "syllogism", "blood relation", "number series")):
        return _TRACK_FALLBACK_BANK["reasoning"]
    if any(k in haystack for k in ("aptitude", "percentage", "time and work", "probability")):
        return _TRACK_FALLBACK_BANK["aptitude"]
    if any(k in haystack for k in ("verbal", "synonym", "antonym", "grammar")):
        return _TRACK_FALLBACK_BANK["verbal"]
    if any(k in haystack for k in ("coding", "dsa", "algorithm", "knapsack", "binary search")):
        return _TRACK_FALLBACK_BANK["coding"]
    # Check academic CS/AI topic banks
    for keywords, bank in _ACADEMIC_TOPIC_BANKS:
        if any(kw in haystack for kw in keywords):
            return bank
    return []


def _generate_fallback_mcqs(
    *,
    content_chunks: List[str],
    track: TrackType,
    subject: str,
    easy_count: int,
    medium_count: int,
    hard_count: int,
) -> List[GeneratedMCQSchema]:
    """Deterministic fallback generator producing valid, content-grounded MCQs offline."""
    full_text = "\n".join(content_chunks)
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+|\n+", full_text)
        if len(s.strip()) >= 25
    ]
    if not sentences:
        sentences = [
            f"{subject} involves structured problem solving and analytical evaluation.",
            f"Mastering core principles in {subject} improves accuracy under timed assessments.",
        ]

    concepts = extract_candidate_concepts(full_text, fallback_subject=subject)
    difficulty_plan: List[DifficultyType] = (
        ["Easy"] * easy_count + ["Medium"] * medium_count + ["Hard"] * hard_count
    )

    curated_bank = _select_curated_bank(track, subject, full_text)
    used_curated_indices: set[int] = set()
    results: List[GeneratedMCQSchema] = []

    for idx, diff in enumerate(difficulty_plan):
        chosen_idx = None
        for b_idx, item in enumerate(curated_bank):
            if b_idx not in used_curated_indices and item["difficulty"] == diff:
                chosen_idx = b_idx
                break
        if chosen_idx is None:
            for b_idx in range(len(curated_bank)):
                if b_idx not in used_curated_indices:
                    chosen_idx = b_idx
                    break

        if chosen_idx is not None:
            used_curated_indices.add(chosen_idx)
            chosen = curated_bank[chosen_idx]
            results.append(
                GeneratedMCQSchema(
                    question=chosen["question"],
                    options=chosen["options"],
                    correct_option=chosen["correct_option"],
                    explanation=chosen["explanation"],
                    difficulty=diff,
                    concept=chosen["concept"],
                    track=track,
                )
            )
            continue

        sent = sentences[idx % len(sentences)]
        concept = concepts[idx % len(concepts)]
        results.append(
            _synthesize_academic_mcq(
                sentence=sent,
                concept=concept,
                subject=subject,
                track=track,
                difficulty=diff,
                idx=idx,
                all_concepts=concepts,
            )
        )

    return results


def generate_mcqs(
    *,
    content_chunks: List[str],
    track: TrackType,
    subject: str,
    easy_count: int,
    medium_count: int,
    hard_count: int,
) -> Tuple[List[GeneratedMCQSchema], str]:
    """
    Generate structured MCQs with Difficulty Engine tags (Easy/Medium/Hard).
    Tries configured LLM provider first, falling back gracefully if keys are absent or parsing fails.
    """
    prompt = build_generation_prompt(
        content_chunks=content_chunks,
        track=track,
        subject=subject,
        easy_count=easy_count,
        medium_count=medium_count,
        hard_count=hard_count,
    )

    provider = settings.LLM_PROVIDER

    if provider in ("auto", "gemini") and settings.GEMINI_API_KEY:
        try:
            items = _call_gemini(prompt, default_track=track)
            return items, f"gemini ({settings.GEMINI_MODEL})"
        except Exception:
            if provider == "gemini":
                pass

    if provider in ("auto", "openai") and settings.OPENAI_API_KEY:
        try:
            items = _call_openai(prompt, default_track=track)
            return items, f"openai ({settings.OPENAI_MODEL})"
        except Exception:
            if provider == "openai":
                pass

    items = _generate_fallback_mcqs(
        content_chunks=content_chunks,
        track=track,
        subject=subject,
        easy_count=easy_count,
        medium_count=medium_count,
        hard_count=hard_count,
    )
    return items, "intelligent-fallback-engine"
