from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

# Ensure backend/ is importable and use an isolated test SQLite database
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

TEST_DB_PATH = BACKEND_DIR / "test_edu_pulse.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["LLM_PROVIDER"] = "mock"

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_health_and_seed_login(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    fac_token = _login(client, "faculty@nec.edu.in", "faculty123")
    stu_token = _login(client, "chetan@nec.edu.in", "student123")
    assert fac_token and stu_token


def test_faculty_ingest_generate_review_publish_and_student_continuous_loop(client: TestClient):
    fac_token = _login(client, "faculty@nec.edu.in", "faculty123")
    fac_headers = {"Authorization": f"Bearer {fac_token}"}

    # 1. Faculty ingests lecture text
    ingest_resp = client.post(
        "/api/faculty/ingest",
        headers=fac_headers,
        data={
            "source_type": "text",
            "title": "DBMS Normalization & ACID Properties",
            "track": "academic",
            "subject": "Database Management Systems",
            "topic_or_text": (
                "Database Normalization removes insertion, update, and deletion anomalies. "
                "First Normal Form (1NF) requires atomic attributes. Second Normal Form (2NF) removes partial dependencies. "
                "Third Normal Form (3NF) removes transitive dependencies. "
                "ACID properties guarantee Atomicity, Consistency, Isolation, and Durability in transactions."
            ),
        },
    )
    assert ingest_resp.status_code == 200, ingest_resp.text
    material_id = ingest_resp.json()["id"]
    assert len(ingest_resp.json()["chunks"]) >= 1

    # 2. Faculty ingests an Image (OCR/Vision fallback test)
    img = Image.new("RGB", (320, 120), color=(240, 245, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 40), "Binary Trees & AVL Rotation", fill=(20, 20, 20))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    img_buf.seek(0)

    img_ingest = client.post(
        "/api/faculty/ingest",
        headers=fac_headers,
        data={
            "source_type": "image",
            "title": "Whiteboard: AVL Tree Rotations",
            "track": "coding",
            "subject": "Data Structures",
            "topic_or_text": "AVL Tree Rotations",
        },
        files={"file": ("avl_board.png", img_buf.getvalue(), "image/png")},
    )
    assert img_ingest.status_code == 200, img_ingest.text
    assert "AVL Tree Rotations" in img_ingest.json()["extracted_text"]

    # 3. Faculty generates Easy / Medium / Hard MCQs from material
    gen_resp = client.post(
        "/api/faculty/generate",
        headers=fac_headers,
        json={
            "material_id": material_id,
            "track": "academic",
            "subject": "Database Management Systems",
            "easy_count": 1,
            "medium_count": 1,
            "hard_count": 1,
        },
    )
    assert gen_resp.status_code == 200, gen_resp.text
    gen_data = gen_resp.json()
    assert gen_data["generated_count"] == 3
    q_ids = [q["id"] for q in gen_data["questions"]]
    assert {q["difficulty"] for q in gen_data["questions"]} == {"Easy", "Medium", "Hard"}

    # 4. Faculty edits one question, approves all 3, and publishes a timed quiz
    edit_resp = client.put(
        f"/api/faculty/questions/{q_ids[0]}",
        headers=fac_headers,
        json={"concept": "Normalization Forms"},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["concept"] == "Normalization Forms"

    for qid in q_ids:
        dec = client.post(
            f"/api/faculty/questions/{qid}/decision",
            headers=fac_headers,
            json={"decision": "approve"},
        )
        assert dec.status_code == 200
        assert dec.json()["status"] == "approved"

    quiz_resp = client.post(
        "/api/faculty/quizzes",
        headers=fac_headers,
        json={
            "title": "DBMS Instant Quiz 01",
            "description": "Post-lecture DBMS assessment",
            "track": "academic",
            "subject": "Database Management Systems",
            "duration_seconds": 180,
            "question_ids": q_ids,
            "publish_immediately": True,
        },
    )
    assert quiz_resp.status_code == 201, quiz_resp.text
    quiz_id = quiz_resp.json()["id"]

    # 5. Student starts timed quiz (answers hidden)
    stu_token = _login(client, "chetan@nec.edu.in", "student123")
    stu_headers = {"Authorization": f"Bearer {stu_token}"}

    pub_list = client.get("/api/assessments/published", headers=stu_headers)
    assert pub_list.status_code == 200
    assert any(q["id"] == quiz_id for q in pub_list.json())

    start_resp = client.post(f"/api/assessments/{quiz_id}/start", headers=stu_headers)
    assert start_resp.status_code == 200, start_resp.text
    attempt_data = start_resp.json()
    attempt_id = attempt_data["attempt_id"]
    assert "correct_option" not in attempt_data["questions"][0]

    # Submit wrong answers intentionally to trigger weak concept detection (with auto_submitted=True)
    wrong_answers = [
        {"question_id": q["id"], "selected_option": 3}
        for q in attempt_data["questions"]
    ]
    submit_resp = client.post(
        f"/api/assessments/attempts/{attempt_id}/submit",
        headers=stu_headers,
        json={"answers": wrong_answers, "auto_submitted": True},
    )
    assert submit_resp.status_code == 200, submit_resp.text
    res = submit_resp.json()
    assert res["auto_submitted"] is True
    assert res["rank"] == 1
    assert len(res["question_reviews"]) == 3

    # 6. Student launches Targeted Practice on weak concepts
    practice_resp = client.post(
        "/api/student/practice/generate",
        headers=stu_headers,
        json={"concepts": ["Normalization Forms"], "num_questions": 3, "mode": "practice"},
    )
    assert practice_resp.status_code == 200, practice_resp.text
    p_attempt = practice_resp.json()
    client.post(
        f"/api/assessments/attempts/{p_attempt['attempt_id']}/submit",
        headers=stu_headers,
        json={
            "answers": [
                {"question_id": q["id"], "selected_option": 0}
                for q in p_attempt["questions"]
            ],
            "auto_submitted": False,
        },
    )

    # 7. Student launches Reassessment and answers accurately (using faculty queue to inspect ground truth in test)
    reassess_resp = client.post(
        "/api/student/practice/generate",
        headers=stu_headers,
        json={"concepts": ["Normalization Forms"], "num_questions": 2, "mode": "reassessment"},
    )
    assert reassess_resp.status_code == 200, reassess_resp.text
    r_attempt = reassess_resp.json()
    r_quiz_id = r_attempt["quiz_id"]

    # Look up correct options via faculty endpoint for deterministic verification
    all_qs = client.get("/api/faculty/review-queue", headers=fac_headers).json()
    ans_lookup = {q["id"]: q["correct_option"] for q in all_qs if q["quiz_id"] == r_quiz_id}
    r_submit = client.post(
        f"/api/assessments/attempts/{r_attempt['attempt_id']}/submit",
        headers=stu_headers,
        json={
            "answers": [
                {"question_id": q["id"], "selected_option": ans_lookup[q["id"]]}
                for q in r_attempt["questions"]
            ],
            "auto_submitted": False,
        },
    )
    assert r_submit.status_code == 200
    assert r_submit.json()["accuracy_pct"] == 100.0

    # 8. Verify student dashboard & faculty class analytics reflect improvement
    stu_dash = client.get("/api/student/dashboard", headers=stu_headers).json()
    assert stu_dash["total_attempts"] >= 3
    norm_record = next(
        (c for c in stu_dash["all_concepts"] if c["concept"] == "Normalization Forms"),
        None,
    )
    assert norm_record is not None
    assert norm_record["latest_reassessment_pct"] == 100.0
    assert norm_record["improvement_delta"] >= 0.0

    fac_analytics = client.get("/api/faculty/analytics", headers=fac_headers).json()
    assert fac_analytics["total_submissions"] >= 4
    assert fac_analytics["published_quizzes_count"] >= 4

    # 9. Verify faculty quiz deletion returns questions to approved status
    del_resp = client.delete(f"/api/faculty/quizzes/{quiz_id}", headers=fac_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    approved_qs = client.get("/api/faculty/review-queue?status=approved", headers=fac_headers).json()
    assert any(q["id"] in q_ids for q in approved_qs)
