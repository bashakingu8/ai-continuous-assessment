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


# Curated fallback templates per track so instant offline generation is always realistic & pedagogically sound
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
            "difficulty": "Medium",
            "concept": "Time, Speed & Distance",
            "question": "A train 180 m long passes a signal pole in 9 seconds. What is its speed in km/h?",
            "options": ["60 km/h", "64 km/h", "72 km/h", "80 km/h"],
            "correct_option": 2,
            "explanation": "Speed = 180 / 9 = 20 m/s. Converting to km/h: 20 * (18 / 5) = 72 km/h.",
        },
        {
            "difficulty": "Hard",
            "concept": "Profit, Loss & Mixtures",
            "question": "Two vessels contain milk and water in ratios 3:1 and 5:3. In what ratio should they be mixed to obtain a 2:1 mixture?",
            "options": ["1:2", "2:1", "3:4", "4:3"],
            "correct_option": 0,
            "explanation": "Milk fractions are 3/4 and 5/8; target is 2/3. By alligation: (2/3 - 5/8) : (3/4 - 2/3) = 1/24 : 1/12 = 1:2.",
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
            "difficulty": "Medium",
            "concept": "Syllogisms & Deduction",
            "question": "Statements: All models are algorithms. Some algorithms are neural networks. Conclusion I: Some models are neural networks. Conclusion II: Some algorithms are models.",
            "options": ["Only I follows", "Only II follows", "Both I and II follow", "Neither follows"],
            "correct_option": 1,
            "explanation": "Since all models are algorithms, it necessarily follows that some algorithms are models (Conclusion II). Conclusion I is only a possibility.",
        },
        {
            "difficulty": "Hard",
            "concept": "Blood Relations & Seating",
            "question": "Six students A, B, C, D, E, F sit in a circle facing center. B is between F and C. A is between E and D. F is to the immediate left of D. Who sits opposite to F?",
            "options": ["A", "B", "C", "E"],
            "correct_option": 3,
            "explanation": "Clockwise order is D-F-B-C-E-A (or reverse). In a 6-seat circle, E is 3 places away from F, hence opposite F.",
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
            "difficulty": "Medium",
            "concept": "Data Structures & Hashing",
            "question": "Which data structure provides O(1) average lookup and is ideal for detecting duplicates in a single pass?",
            "options": ["Linked List", "Binary Search Tree", "Hash Set", "Min Heap"],
            "correct_option": 2,
            "explanation": "A Hash Set supports expected O(1) insertion and membership checks.",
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


def _synthesize_academic_mcq(
    sentence: str,
    concept: str,
    subject: str,
    track: TrackType,
    difficulty: DifficultyType,
    idx: int,
    all_concepts: List[str],
) -> GeneratedMCQSchema:
    """Create a grounded academic MCQ directly from an extracted sentence and concept."""
    clean_sent = sentence.strip().rstrip(".")
    distractors = [c for c in all_concepts if c.lower() != concept.lower()]
    while len(distractors) < 3:
        defaults = [
            "Heuristic Pruning",
            "Static Thresholding",
            "Unregularized Memorization",
            "Sequential Polling",
        ]
        for d in defaults:
            if d not in distractors and d.lower() != concept.lower():
                distractors.append(d)

    if difficulty == "Easy":
        question = f"In {subject}, which concept is directly described by: \"{clean_sent[:180]}\"?"
        options = [concept, distractors[0], distractors[1], distractors[2]]
        correct_idx = 0
        explanation = f"The excerpt specifically defines and characterizes '{concept}' within {subject}."
    elif difficulty == "Medium":
        question = f"When applying {concept} in {subject}, which statement accurately reflects the lecture material?"
        summary_opt = clean_sent[:140] + ("..." if len(clean_sent) > 140 else "")
        options = [
            f"It operates independently of {subject} constraints",
            summary_opt,
            f"It replaces all evaluation metrics with {distractors[0]}",
            f"It only applies when {distractors[1]} fails completely",
        ]
        correct_idx = 1
        explanation = f"According to the source material on {concept}: {summary_opt}"
    else:
        question = (
            f"A student struggles with '{concept}' while studying {subject}. "
            f"Which diagnostic insight aligns best with the material?"
        )
        options = [
            f"Ignore {concept} and focus exclusively on {distractors[0]}",
            f"Increase raw memorization without testing {concept}",
            f"Targeted practice on '{concept}' followed by reassessment verifies mastery of: {clean_sent[:90]}",
            f"Treat {concept} and {distractors[1]} as identical operations",
        ]
        correct_idx = 2
        explanation = (
            f"Continuous assessment isolates weak concepts like '{concept}' so targeted practice and "
            "reassessment close the gap effectively."
        )

    # Rotate options deterministically based on idx so correct answers aren't always in the same slot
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
            f"{subject} involves systematic problem solving, core principles, and analytical evaluation.",
            f"Understanding key concepts in {subject} improves accuracy under timed assessments.",
            f"Continuous practice and error analysis strengthen mastery across {subject} topics.",
        ]

    concepts = extract_candidate_concepts(full_text, fallback_subject=subject)
    difficulty_plan: List[DifficultyType] = (
        ["Easy"] * easy_count + ["Medium"] * medium_count + ["Hard"] * hard_count
    )

    results: List[GeneratedMCQSchema] = []
    track_bank = _TRACK_FALLBACK_BANK.get(track, [])

    for idx, diff in enumerate(difficulty_plan):
        # For CRT tracks, blend curated track items with content-grounded items
        if track in _TRACK_FALLBACK_BANK and idx < len(track_bank):
            matching = [item for item in track_bank if item["difficulty"] == diff]
            chosen = matching[0] if matching else track_bank[idx % len(track_bank)]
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
