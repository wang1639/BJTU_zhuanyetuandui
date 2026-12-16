import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlmodel import Session, select

from backend.database import create_db_engine, init_db
from backend.main import create_app
from backend.models import ReviewAction
from backend.seed_sample import import_sample

COURSE_ID = "course-data-structures"
SESSION_ID = "session-ds-tree"
CLUE_URL = "/api/review-clues/clue-ds-traversal"
LIST_URL = f"/api/sessions/{SESSION_ID}/review-clues"


@pytest.fixture
def db_engine(tmp_path):
    engine = create_db_engine(tmp_path / "review.sqlite3")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def client(db_engine):
    with TestClient(create_app(db_engine)) as test_client:
        yield test_client


def test_database_initialization(db_engine):
    init_db(db_engine)
    init_db(db_engine)
    assert set(inspect(db_engine).get_table_names()) == {
        "course", "class_session", "material", "transcript_segment", "slide", "note",
        "knowledge_point", "review_clue", "clue_evidence", "review_action",
    }
    with db_engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1


def test_empty_courses_and_missing_resources(client):
    response = client.get("/api/courses")
    assert response.status_code == 200
    assert response.json() == []
    for url, code in (
        (f"/api/courses/{COURSE_ID}/sessions", "COURSE_NOT_FOUND"),
        (LIST_URL, "SESSION_NOT_FOUND"),
        (CLUE_URL, "CLUE_NOT_FOUND"),
    ):
        response = client.get(url)
        assert response.status_code == 404
        assert set(response.json()) == {"detail", "code"}
        assert response.json()["code"] == code


def test_import_and_fetch_courses(client, db_engine):
    assert import_sample(db_engine) == 17
    assert import_sample(db_engine) == 0
    response = client.get("/api/courses")
    assert response.status_code == 200
    assert response.json() == [
        {"id": COURSE_ID, "name": "数据结构", "course_code": "CS-DS", "session_count": 1},
    ]
    sessions = client.get(f"/api/courses/{COURSE_ID}/sessions")
    assert sessions.status_code == 200
    assert [(row["id"], row["material_status"]) for row in sessions.json()] == [(SESSION_ID, "completed")]


def test_fetch_and_filter_clues(client, db_engine):
    import_sample(db_engine)
    response = client.get(LIST_URL, params={"status": "pending", "knowledge_point_id": "kp-ds-traversal"})
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == ["clue-ds-traversal"]
    assert client.get(LIST_URL, params={"status": "completed"}).json() == []
    assert client.get("/api/review-clues/clue-ds-threading").status_code == 404
    detail = client.get(CLUE_URL)
    assert detail.status_code == 200
    assert detail.json()["knowledge_point"] == "二叉树的遍历"
    assert {item["type"] for item in detail.json()["evidence"]} == {
        "transcript", "slide", "note", "question_mark",
    }


def test_patch_persists_status_and_answers(db_engine):
    with TestClient(create_app(db_engine)) as client:
        import_sample(db_engine)
        edited = client.patch(CLUE_URL, json={
            "status": "modified", "student_answer": "访问左右子树", "modified_text": "最后访问根结点",
        })
        assert edited.status_code == 200
        confirmed = client.patch(CLUE_URL, json={"status": "confirmed", "student_answer": None})
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "confirmed"
        assert confirmed.json()["student_answer"] is None
        assert confirmed.json()["modified_text"] == "最后访问根结点"
        assert confirmed.json()["evidence"] == edited.json()["evidence"]

    with TestClient(create_app(db_engine)) as restarted:
        assert import_sample(db_engine) == 0
        response = restarted.get(CLUE_URL)
        assert response.status_code == 200
        assert response.json() == confirmed.json()
        with Session(db_engine) as db:
            assert len(db.exec(select(ReviewAction)).all()) == 2


@pytest.mark.parametrize("payload", [
    {"status": "invalid"}, {"status": "modified"}, {"status": "modified", "modified_text": "  "},
])
def test_invalid_patch_leaves_state_unchanged(client, db_engine, payload):
    import_sample(db_engine)
    response = client.patch(CLUE_URL, json=payload)
    assert response.status_code == 422
    assert set(response.json()) == {"detail", "code"}
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert client.get(CLUE_URL).json()["status"] == "pending"
    with Session(db_engine) as db:
        assert db.exec(select(ReviewAction)).all() == []
