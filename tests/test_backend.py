import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlmodel import Session, select

from backend.database import create_db_engine, init_db
from backend.main import create_app
from backend.models import ClassSession, Material, ReviewAction, ReviewClue, Slide
from backend.models.schemas import MaterialStatus
from backend.seed_sample import SAMPLE_PATH, import_sample
from backend.services.materials import UPLOAD_DIR

COURSE_ID = "course-data-structures"
SESSION_ID = "session-ds-tree"
CLUE_URL = "/api/review-clues/clue-ds-traversal"
LIST_URL = f"/api/sessions/{SESSION_ID}/review-clues"
TIMELINE_URL = f"/api/sessions/{SESSION_ID}/timeline"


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
        (TIMELINE_URL, "SESSION_NOT_FOUND"),
        (LIST_URL, "SESSION_NOT_FOUND"),
        (CLUE_URL, "CLUE_NOT_FOUND"),
    ):
        response = client.get(url)
        assert response.status_code == 404
        assert set(response.json()) == {"detail", "code"}
        assert response.json()["code"] == code
        assert response.json()["detail"]


def test_import_and_fetch_courses(client, db_engine):
    assert import_sample(db_engine) > 0
    assert import_sample(db_engine) == 0
    response = client.get("/api/courses")
    assert response.status_code == 200
    assert response.json() == [
        {"id": COURSE_ID, "name": "数据结构", "course_code": "CS-DS", "session_count": 1},
    ]
    sessions = client.get(f"/api/courses/{COURSE_ID}/sessions")
    assert sessions.status_code == 200
    assert [(row["id"], row["material_status"]) for row in sessions.json()] == [(SESSION_ID, "completed")]


def test_fetch_timeline(client, db_engine):
    import_sample(db_engine)
    response = client.get(TIMELINE_URL)
    assert response.status_code == 200
    items = response.json()["timeline_items"]
    assert [item["start_time"] for item in items] == [42.5, 58, 74, None, None]
    assert items[0] == {
        "start_time": 42.5,
        "end_time": 69,
        "transcript": "先序遍历先访问根结点，再遍历左子树和右子树。中序遍历在两棵子树之间访问根结点，后序遍历最后访问根结点。",
        "slide_id": None,
        "page": None,
        "note_excerpt": None,
        "question_mark": None,
        "knowledge_point_ids": ["kp-ds-traversal"],
    }
    assert items[1]["note_excerpt"]
    assert items[2]["knowledge_point_ids"] == ["kp-ds-recursion"]
    assert (items[3]["slide_id"], items[3]["page"]) == ("slide-ds-001", 1)
    assert items[4]["question_mark"] == "后序遍历什么时候访问根结点？"


def test_empty_session_timeline_and_clues(client, db_engine):
    import_sample(db_engine)
    with Session(db_engine) as db:
        db.add(ClassSession(id="session-empty", course_id=COURSE_ID, title="空课次", date=date(2026, 12, 17)))
        db.commit()

    timeline = client.get("/api/sessions/session-empty/timeline")
    assert timeline.status_code == 200
    assert timeline.json() == {"timeline_items": []}
    clues = client.get("/api/sessions/session-empty/review-clues")
    assert clues.status_code == 200
    assert clues.json() == []


def test_filter_knowledge_points(client, db_engine):
    import_sample(db_engine)
    url = "/api/knowledge-points"
    points = client.get(url, params={"course_id": COURSE_ID, "chapter_id": "chapter-ds-tree"})
    assert points.status_code == 200
    assert {point["id"] for point in points.json()} == {"kp-ds-traversal", "kp-ds-recursion", "kp-ds-threading"}
    assert all(set(point) == {"id", "name", "course_id", "chapter_id"} for point in points.json())
    for filters in ({"course_id": "missing"}, {"course_id": COURSE_ID, "chapter_id": "missing"}):
        response = client.get(url, params=filters)
        assert response.status_code == 200
        assert response.json() == []


def test_fetch_and_filter_clues(client, db_engine):
    import_sample(db_engine)
    response = client.get(LIST_URL)
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == ["clue-ds-recursion", "clue-ds-traversal"]
    assert response.json()[0]["evidence_summary"] == {"transcript": 1, "slide": 0, "note": 0, "question_mark": 0}
    response = client.get(LIST_URL, params={"status": "pending", "knowledge_point_id": "kp-ds-traversal"})
    assert response.status_code == 200
    assert response.json() == [{
        "id": "clue-ds-traversal",
        "clue": "请用自己的话回答「后序遍历什么时候访问根结点？」",
        "reason": "「二叉树的遍历」关联了学生记录的疑问。",
        "status": "pending",
        "evidence_summary": {"transcript": 1, "slide": 1, "note": 1, "question_mark": 1},
    }]
    assert client.get(LIST_URL, params={"status": "completed"}).json() == []
    assert client.get("/api/review-clues/clue-ds-threading").status_code == 404
    detail = client.get(CLUE_URL)
    assert detail.status_code == 200
    body = detail.json()
    assert set(body) == {
        "id", "knowledge_point", "prompt", "reason", "status", "confidence", "student_answer", "modified_text",
        "evidence",
    }
    assert body["knowledge_point"] == "二叉树的遍历"
    assert body["prompt"] == response.json()[0]["clue"]
    assert body["reason"] == response.json()[0]["reason"]
    assert body["confidence"] is body["student_answer"] is body["modified_text"] is None
    assert [item["type"] for item in body["evidence"]] == ["transcript", "slide", "note", "question_mark"]
    assert body["evidence"][0]["start_time"] == 42.5
    assert body["evidence"][1]["page"] == 1
    assert body["evidence"][3]["timestamp"] is None

    recursive_clue = client.get("/api/review-clues/clue-ds-recursion")
    assert recursive_clue.status_code == 200
    assert recursive_clue.json()["reason"] == "关联的课堂转写提到了「空结点」，关联笔记中未找到该关键词。"
    assert recursive_clue.json()["evidence"][0]["start_time"] == 74
    with Session(db_engine) as db:
        assert db.get(ReviewClue, "clue-ds-threading") is None


def test_clues_are_unpublished_when_their_sources_become_unavailable(client, db_engine):
    import_sample(db_engine)
    with Session(db_engine) as db:
        db.get(Slide, "slide-ds-001").file_url = "/files/material-ds-slide"
        db.get(Material, "material-ds-transcript").status = MaterialStatus.pending
        db.get(Material, "material-ds-note").status = MaterialStatus.pending
        db.commit()

    assert client.get(LIST_URL).json() == []
    assert client.get(CLUE_URL).json()["code"] == "CLUE_NOT_FOUND"
    assert client.patch(CLUE_URL, json={"status": "ignored"}).status_code == 404
    with Session(db_engine) as db:
        assert db.exec(select(ReviewAction)).all() == []


def test_sample_import_rejects_cross_session_evidence(db_engine, tmp_path):
    import_sample(db_engine)
    sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    sample["session"]["id"] = "session-other"
    sample["materials"] = []
    sample["transcript_segments"] = []
    sample["slides"] = []
    sample["notes"] = []
    sample["clue_candidates"] = [{
        "id": "clue-other", "session_id": "session-other", "knowledge_point_id": "kp-ds-traversal",
    }]
    sample["clue_evidence"] = [{
        "id": "evidence-other", "clue_id": "clue-other", "type": "transcript",
        "transcript_segment_id": "transcript-ds-001",
    }]
    sample_path = tmp_path / "cross-session.json"
    sample_path.write_text(json.dumps(sample), encoding="utf-8")

    with pytest.raises(ValueError, match="证据与线索的课次不匹配"):
        import_sample(db_engine, sample_path)
    with Session(db_engine) as db:
        assert db.get(ClassSession, "session-other") is None
        assert db.get(ReviewClue, "clue-other") is None


@pytest.mark.parametrize("url, params", [
    (LIST_URL, {"status": "invalid"}),
    (LIST_URL, {"knowledge_point_id": "invalid!"}),
    ("/api/knowledge-points", {"course_id": "invalid!"}),
    ("/api/courses/invalid!/sessions", {}),
])
def test_invalid_query_input(client, url, params):
    response = client.get(url, params=params)
    assert response.status_code == 422
    assert set(response.json()) == {"detail", "code"}
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_query_openapi_examples(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    for path in (
        "/api/courses",
        "/api/courses/{course_id}/sessions",
        "/api/sessions/{session_id}/timeline",
        "/api/sessions/{session_id}/review-clues",
        "/api/review-clues/{clue_id}",
        "/api/knowledge-points",
    ):
        operation = paths[path]["get"]
        content = operation["responses"]["200"]["content"]["application/json"]
        assert "example" in content and content["schema"]
        assert all(parameter["description"] and parameter["examples"] for parameter in operation.get("parameters", []))
    patch = paths["/api/review-clues/{clue_id}"]["patch"]
    body = patch["requestBody"]["content"]["application/json"]
    assert body["examples"]["modified"]["value"]["status"] == "modified"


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
        with Session(db_engine) as db:
            old_clue = db.get(ReviewClue, "clue-ds-traversal")
            old_clue.prompt = "请用自己的话回答「二叉树的遍历」的疑问。"
            old_clue.trigger_reason = "模拟规则：该知识点关联了学生的疑问标记。"
            db.commit()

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


def test_upload_classroom_audio(client, db_engine):
    import_sample(db_engine)
    content = b"ID3" + b"\x00" * 512
    response = client.post(
        f"/api/sessions/{SESSION_ID}/materials",
        data={"type": "audio"},
        files={"file": ("lecture.mp3", content, "audio/mpeg")},
    )
    assert response.status_code == 201
    material = response.json()
    assert material["type"] == "audio"
    assert material["status"] == "pending"
    for path in UPLOAD_DIR.glob(f"{material['material_id']}*"):
        path.unlink()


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
