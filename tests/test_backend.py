import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlmodel import Session, select

from backend.database import create_db_engine, init_db
from backend.main import create_app
from backend.models import ReviewAction
from backend.seed_sample import import_sample
from backend.services.materials import UPLOAD_DIR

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
        "knowledge_point", "review_clue", "clue_evidence", "review_action", "media_link",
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


def test_create_course_and_session(client, db_engine):
    created = client.post("/api/courses", json={"name": "操作系统", "course_code": "CS-OS"})
    assert created.status_code == 201
    course = created.json()
    assert course["name"] == "操作系统"
    assert course["course_code"] == "CS-OS"
    assert course["session_count"] == 0
    assert course["id"].startswith("course-")

    duplicate = client.post("/api/courses", json={"name": "操作系统2", "course_code": "CS-OS"})
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "COURSE_CODE_EXISTS"

    generated = client.post("/api/courses", json={"name": "计算机组成原理"})
    assert generated.status_code == 201
    assert generated.json()["course_code"].startswith("COURSE-")

    created_session = client.post(
        f"/api/courses/{course['id']}/sessions",
        json={"title": "进程与线程", "date": "2026-12-18"},
    )
    assert created_session.status_code == 201
    assert created_session.json()["material_status"] == "pending"
    assert created_session.json()["id"].startswith("session-")
    assert client.get(f"/api/courses/{course['id']}/sessions").json() == [
        created_session.json(),
    ]
    session_list = client.get("/api/courses").json()
    assert next(item for item in session_list if item["id"] == course["id"])["session_count"] == 1
    assert client.post(
        "/api/courses/missing/sessions",
        json={"title": "不存在的课程", "date": "2026-12-18"},
    ).json()["code"] == "COURSE_NOT_FOUND"


def test_upload_legacy_ppt(client, db_engine):
    import_sample(db_engine)
    content = bytes.fromhex("D0CF11E0A1B11AE1") + b"\x00" * 512
    response = client.post(
        f"/api/sessions/{SESSION_ID}/materials",
        data={"type": "slide"},
        files={"file": ("lesson1.ppt", content, "application/vnd.ms-powerpoint")},
    )
    assert response.status_code == 201
    material = response.json()
    assert material["filename"] == "lesson1.ppt"
    assert material["type"] == "slide"
    assert material["status"] == "pending"
    for path in UPLOAD_DIR.glob(f"{material['material_id']}*"):
        path.unlink()

    invalid = client.post(
        f"/api/sessions/{SESSION_ID}/materials",
        data={"type": "slide"},
        files={"file": ("fake.ppt", b"not-a-powerpoint", "application/vnd.ms-powerpoint")},
    )
    assert invalid.status_code == 415
    assert invalid.json()["code"] == "UNSUPPORTED_FILE_TYPE"


def test_upload_image_note_and_list_materials(client, db_engine):
    import_sample(db_engine)
    content = b"\xff\xd8\xff\xe0" + b"\x00" * 512
    response = client.post(
        f"/api/sessions/{SESSION_ID}/materials",
        data={"type": "note", "caption": "手写笔记：后序遍历左右根"},
        files={"file": ("notes-photo.jpg", content, "image/jpeg")},
    )
    assert response.status_code == 201
    material = response.json()
    assert material["status"] == "completed"

    materials = client.get(f"/api/sessions/{SESSION_ID}/materials").json()
    uploaded = next(item for item in materials if item["material_id"] == material["material_id"])
    assert uploaded["file_url"] == f"/files/{material['material_id']}"
    assert uploaded["caption"] == "手写笔记：后序遍历左右根"

    file_response = client.get(uploaded["file_url"])
    assert file_response.status_code == 200
    assert file_response.content == content
    for path in UPLOAD_DIR.glob(f"{material['material_id']}*"):
        path.unlink()


def test_create_and_list_media_links(client, db_engine):
    import_sample(db_engine)
    created = client.post(
        f"/api/sessions/{SESSION_ID}/media-links",
        json={
            "kind": "video",
            "title": "二叉树遍历录播",
            "url": "https://example.com/lesson.mp4",
        },
    )
    assert created.status_code == 201
    link = created.json()
    assert link["kind"] == "video"
    assert link["session_id"] == SESSION_ID
    assert link["url"] == "https://example.com/lesson.mp4"

    listed = client.get(f"/api/sessions/{SESSION_ID}/media-links").json()
    assert [item["id"] for item in listed] == [link["id"]]

    invalid = client.post(
        f"/api/sessions/{SESSION_ID}/media-links",
        json={"kind": "video", "title": "非法链接", "url": "ftp://example.com/lesson.mp4"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"
