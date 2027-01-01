import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Event
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlmodel import Session, select

from backend.database import create_db_engine, init_db
from backend.extractors import recognition as extractor
from backend.extractors import video_source
from backend.main import create_app
from backend.models import ClassSession, Material, ReviewAction, ReviewClue, Slide
from backend.models.schemas import MaterialStatus, RecognitionSegment
from backend.seed_sample import SAMPLE_PATH, import_sample
from backend.services import materials as material_service

COURSE_ID = "course-data-structures"
SESSION_ID = "session-ds-tree"
CLUE_URL = "/api/review-clues/clue-ds-traversal"
LIST_URL = f"/api/sessions/{SESSION_ID}/review-clues"
TIMELINE_URL = f"/api/sessions/{SESSION_ID}/timeline"
MATERIALS_URL = f"/api/sessions/{SESSION_ID}/materials"
MEDIA_LINKS_URL = f"/api/sessions/{SESSION_ID}/media-links"


@pytest.fixture
def db_engine(tmp_path):
    engine = create_db_engine(tmp_path / "review.sqlite3")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    directory = tmp_path / "uploads"
    monkeypatch.setattr(material_service, "UPLOAD_DIR", directory)
    return directory


@pytest.fixture
def client(db_engine, upload_dir):
    with TestClient(create_app(db_engine)) as test_client:
        yield test_client


def test_database_initialization(db_engine):
    init_db(db_engine)
    init_db(db_engine)
    assert set(inspect(db_engine).get_table_names()) == {
        "course", "class_session", "material", "transcript_segment", "slide", "note",
        "knowledge_point", "review_clue", "clue_evidence", "review_action", "media_link",
        "ocr_result", "media_processing_task", "video_segment_source",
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
        (MATERIALS_URL, "SESSION_NOT_FOUND"),
        (MEDIA_LINKS_URL, "SESSION_NOT_FOUND"),
        ("/files/missing", "FILE_NOT_FOUND"),
        ("/api/missing", "NOT_FOUND"),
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


def test_seed_cli_reports_missing_sample(tmp_path):
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "data.seed", str(tmp_path / "missing.json")],
        capture_output=True,
        encoding="utf-8",
        timeout=10,
    )
    assert result.returncode == 1
    assert "无法读取样例" in result.stderr
    assert "Traceback" not in result.stderr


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
    assert client.get("/api/sessions/session-empty/materials").json() == []
    assert client.get("/api/sessions/session-empty/media-links").json() == []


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
    upload = paths["/api/sessions/{session_id}/materials"]["post"]
    assert "multipart/form-data" in upload["requestBody"]["content"]
    assert "application/octet-stream" in paths["/files/{material_id}"]["get"]["responses"]["200"]["content"]
    for code in ("400", "404", "413", "415", "422", "500"):
        assert upload["responses"][code]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/ErrorResponse",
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


def test_malformed_requests_use_common_error_format(client):
    invalid_json = client.post("/api/courses", content="{", headers={"Content-Type": "application/json"})
    invalid_form = client.post(MATERIALS_URL, content="invalid", headers={"Content-Type": "multipart/form-data"})
    for response in (invalid_json, invalid_form):
        assert response.status_code == 422
        assert set(response.json()) == {"detail", "code"}
        assert response.json()["code"] == "VALIDATION_ERROR"

    wrong_method = client.delete("/api/courses")
    assert wrong_method.status_code == 405
    assert "allow" in wrong_method.headers
    assert wrong_method.json()["code"] == "METHOD_NOT_ALLOWED"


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
    partial = client.get(uploaded["file_url"], headers={"Range": "bytes=0-3"})
    assert partial.status_code == 206
    assert partial.content == content[:4]
    assert partial.headers["content-range"] == f"bytes 0-3/{len(content)}"

    malformed = client.get(uploaded["file_url"], headers={"Range": "items=0-3"})
    assert malformed.status_code == 400
    assert malformed.json()["code"] == "INVALID_RANGE"

    unsatisfiable = client.get(uploaded["file_url"], headers={"Range": "bytes=1000-"})
    assert unsatisfiable.status_code == 416
    assert unsatisfiable.headers["content-range"] == f"bytes */{len(content)}"
    assert unsatisfiable.json()["code"] == "RANGE_NOT_SATISFIABLE"


def test_create_and_list_media_links(client, db_engine):
    import_sample(db_engine)
    created = client.post(
        f"/api/sessions/{SESSION_ID}/media-links",
        json={
            "kind": "video",
            "title": "二叉树遍历录播",
            "url": "https://example.com:8443/lesson.m3u8?token=a%2Bb&expires=123",
        },
    )
    assert created.status_code == 201
    link = created.json()
    assert link["kind"] == "video"
    assert link["session_id"] == SESSION_ID
    assert link["url"] == "https://example.com:8443/lesson.m3u8?token=a%2Bb&expires=123"

    listed = client.get(f"/api/sessions/{SESSION_ID}/media-links").json()
    assert [item["id"] for item in listed] == [link["id"]]

    invalid = client.post(
        f"/api/sessions/{SESSION_ID}/media-links",
        json={"kind": "video", "title": "非法链接", "url": "ftp://example.com/lesson.mp4"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "VALIDATION_ERROR"


def wait_for_recognition(client, url, status):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        response = client.get(url)
        assert response.status_code == 200
        result = response.json()
        if result["status"] == status:
            return result
        assert result["status"] not in {"completed", "failed"}, result
        sleep(0.03)
    pytest.fail(f"{url} did not reach {status}")


def test_ocr_correction_evidence_and_restart(db_engine, upload_dir, monkeypatch):
    image = b"\x89PNG\r\n\x1a\n" + b"test-image"
    monkeypatch.setattr(extractor, "recognize_image", lambda path, check: ("二叉树的遍历 初稿", 0.41))
    with TestClient(create_app(db_engine)) as client:
        import_sample(db_engine)
        upload = client.post(MATERIALS_URL, data={"type": "note", "caption": "原始摘要"},
                             files={"file": ("notes.png", image, "image/png")})
        assert upload.status_code == 201
        material = upload.json()["material_id"]
        url = f"/api/materials/{material}/ocr"
        result = wait_for_recognition(client, url, "completed")
        assert result["needs_review"] and result["confidence"] == 0.41
        assert client.get(result["image_url"]).content == image
        assert client.patch(url, json={"corrected_text": " "}).status_code == 422
        corrected = "二叉树的遍历 校正版"
        assert client.patch(url, json={"corrected_text": corrected}).json()["corrected_text"] == corrected
        monkeypatch.setattr(extractor, "recognize_image", lambda path, check: ("新识别结果", 0.89))
        assert client.post(url).json()["retry_count"] == 1
        result = wait_for_recognition(client, url, "completed")
        assert result["recognized_text"] == "新识别结果"
        assert not result["needs_review"]
        materials = client.get(MATERIALS_URL).json()
        assert next(row for row in materials if row["material_id"] == material)["caption"] == "原始摘要"
    with TestClient(create_app(db_engine)) as client:
        assert client.get(url).json()["corrected_text"] == corrected
        items = client.get(TIMELINE_URL).json()["timeline_items"]
        note = next(item for item in items if item["note_excerpt"] == corrected)
        assert note["corrected"] and note["image_url"] == f"/files/{material}"
        clues = client.get(LIST_URL).json()
        clue = next(clue for clue in clues if clue["id"].startswith("recognition-"))
        evidence, = client.get(f"/api/review-clues/{clue['id']}").json()["evidence"]
        assert evidence["text"] == corrected and evidence["image_url"] == note["image_url"]


def test_ocr_failure_accepts_manual_text(client, db_engine, monkeypatch):
    import_sample(db_engine)
    monkeypatch.delenv("REVIEW_AZURE_OCR_ENDPOINT", raising=False)
    monkeypatch.delenv("REVIEW_AZURE_OCR_KEY", raising=False)
    monkeypatch.setenv("REVIEW_TESSERACT", "missing-review-tesseract-program")
    upload = client.post(MATERIALS_URL, data={"type": "note"},
                         files={"file": ("notes.webp", b"RIFF\x00\x00\x00\x00WEBP", "image/webp")})
    assert upload.status_code == 201
    url = f"/api/materials/{upload.json()['material_id']}/ocr"
    failed = wait_for_recognition(client, url, "failed")
    assert failed["error"]["code"] == "ENGINE_UNAVAILABLE"
    assert failed["needs_review"] and failed["recognized_text"] is None
    response = client.patch(url, json={"corrected_text": "人工补录"})
    assert response.status_code == 200 and response.json()["status"] == "failed"
    assert client.get(url).json()["corrected_text"] == "人工补录"


def test_video_cancel_retry_and_timeline(client, db_engine, monkeypatch):
    import_sample(db_engine)
    running = Event()
    attempts = 0

    def transcribe(url, check, progress):
        nonlocal attempts
        attempts += 1
        progress(55)
        if attempts == 1:
            running.set()
            deadline = monotonic() + 3
            while monotonic() < deadline:
                check()
                sleep(0.025)
        if attempts == 2:
            raise extractor.RecognitionError("TASK_TIMEOUT", "读取视频地址超时，请重试。")
        return [RecognitionSegment(start_time=12, end_time=16, text="二叉树的遍历", confidence=0.52)]

    monkeypatch.setattr(extractor, "transcribe_video", transcribe)
    created = client.post(MEDIA_LINKS_URL, json={
        "kind": "video", "url": "https://example.com/lecture.m3u8", "title": "录播",
    })
    link = created.json()
    start = f"/api/media-links/{link['id']}/transcribe"
    status = f"/api/media-links/{link['id']}/transcript"
    assert client.get(status).json()["code"] == "TRANSCRIPT_NOT_STARTED"
    initial = client.post(start)
    assert initial.status_code == 202
    assert running.wait(5)
    assert client.post(start).json()["task_id"] == initial.json()["task_id"]
    cancelled = client.delete(start).json()
    assert cancelled["error"]["code"] == "TASK_CANCELLED"
    assert client.post(start).json()["retry_count"] == 1
    timed_out = wait_for_recognition(client, status, "failed")
    assert timed_out["needs_review"] and timed_out["error"]["code"] == "TASK_TIMEOUT"
    assert client.post(start).json()["retry_count"] == 2
    result = wait_for_recognition(client, status, "completed")
    assert result["progress"] == 100 and result["needs_review"]
    segment, = result["segments"]
    assert segment["start_time"] == 12 and segment["end_time"] == 16
    assert client.post(start).json()["segments"] == [segment]
    assert client.delete(start).status_code == 409
    items = client.get(TIMELINE_URL).json()["timeline_items"]
    item = next(item for item in items if item.get("media_link_id") == link["id"])
    assert item["video_url"] == link["url"] and item["needs_review"]
    clues = client.get(LIST_URL).json()
    clue = next(clue for clue in clues if clue["id"].startswith("recognition-"))
    evidence, = client.get(f"/api/review-clues/{clue['id']}").json()["evidence"]
    assert evidence["video_url"] == link["url"] and evidence["confidence"] == 0.52


def test_hls_download_localizes_playlist(tmp_path, monkeypatch):
    payloads = {
        "https://example.com/lecture.m3u8": b'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=20000\nvideo/track.m3u8\n',
        "https://example.com/video/track.m3u8": (
            b'#EXTM3U\n#EXT-X-TARGETDURATION:5\n#EXTINF:5,\nlecture.ts\n#EXT-X-ENDLIST\n'
        ),
        "https://example.com/video/lecture.ts": b"segment",
    }

    def fetch(self, url, destination, limit):
        destination.write_bytes(payloads[url])
        return url, ""

    monkeypatch.setattr(video_source.VideoDownload, "fetch", fetch)
    path, demuxer = video_source.download_video(
        "https://example.com/lecture.m3u8", tmp_path, monotonic() + 1, lambda: None,
    )
    playlist = path.read_text(encoding="utf-8")
    assert demuxer == "hls"
    assert "http" not in playlist and "lecture.ts" not in playlist
    part, = tmp_path.glob("part-*.ts")
    assert part.name in playlist and part.read_bytes() == b"segment"


def test_transcription_blocks_nonpublic_media(tmp_path):
    download = video_source.VideoDownload(monotonic() + 1, lambda: None)
    with pytest.raises(extractor.RecognitionError) as error:
        download.fetch("http://127.0.0.1/lesson.mp4", tmp_path / "source.mp4", 100)
    assert error.value.code == "MEDIA_URL_BLOCKED"


@pytest.mark.parametrize(
    "filename,header,demuxer",
    [("lecture.mp4", b"\x00\x00\x00\x18ftypisom", "mov"), ("lecture.webm", b"\x1a\x45\xdf\xa3", "matroska")],
)
def test_direct_media_formats(tmp_path, monkeypatch, filename, header, demuxer):
    def fetch(self, url, destination, limit):
        destination.write_bytes(header)
        return url, ""

    monkeypatch.setattr(video_source.VideoDownload, "fetch", fetch)
    path, detected = video_source.download_video(
        f"https://example.com/{filename}", tmp_path, monotonic() + 1, lambda: None,
    )
    assert detected == demuxer and path.read_bytes() == header


@pytest.mark.parametrize(
    "fields,files,status,code",
    [
        ({"type": "note"}, {"file": ("note.txt", b"")}, 400, "INVALID_FILE"),
        ({"type": "note"}, {"file": ("note.txt", b"\xff")}, 415, "UNSUPPORTED_FILE_TYPE"),
        ({"type": "note"}, {"file": ("note.exe", b"hello")}, 415, "UNSUPPORTED_FILE_TYPE"),
        ({"type": "slide"}, {"file": ("slide.pdf", b"%PDF-1.4\nbroken")}, 400, "INVALID_FILE"),
        ({"type": "note"}, {}, 422, "VALIDATION_ERROR"),
        ({"type": "video"}, {"file": ("note.txt", b"hello")}, 422, "VALIDATION_ERROR"),
        ({"type": ["note", "note"]}, {"file": ("note.txt", b"hello")}, 422, "VALIDATION_ERROR"),
        ({"type": "note", "extra": "value"}, {"file": ("note.txt", b"hello")}, 422, "VALIDATION_ERROR"),
        ({"type": "note"}, [("file", ("a.txt", b"a")), ("file", ("b.txt", b"b"))], 422, "VALIDATION_ERROR"),
    ],
)
def test_upload_rejects_invalid_files_and_forms(client, db_engine, upload_dir, fields, files, status, code):
    import_sample(db_engine)
    before = client.get(MATERIALS_URL).json()
    response = client.post(MATERIALS_URL, data=fields, files=files)
    assert response.status_code == status
    assert set(response.json()) == {"detail", "code"}
    assert response.json()["code"] == code
    assert client.get(MATERIALS_URL).json() == before
    assert not upload_dir.exists()


def test_upload_size_limit_and_retry(client, db_engine, monkeypatch):
    import_sample(db_engine)
    before = client.get(MATERIALS_URL).json()
    monkeypatch.setattr(material_service, "MAX_FILE_SIZE", 4)
    failed = client.post(MATERIALS_URL, data={"type": "note"}, files={"file": ("note.txt", b"hello")})
    assert failed.status_code == 413
    assert failed.json()["code"] == "FILE_TOO_LARGE"
    assert client.get(MATERIALS_URL).json() == before

    retried = client.post(MATERIALS_URL, data={"type": "note"}, files={"file": ("note.txt", b"test")})
    assert retried.status_code == 201
    assert client.get(f"/files/{retried.json()['material_id']}").content == b"test"


def test_failed_upload_commit_removes_file_and_rolls_back(db_engine, upload_dir, monkeypatch):
    import_sample(db_engine)
    with TestClient(create_app(db_engine), raise_server_exceptions=False) as test_client:
        before = test_client.get(MATERIALS_URL).json()

        def fail_commit(db):
            db.flush()
            raise RuntimeError("simulated write failure")

        with monkeypatch.context() as patch:
            patch.setattr(Session, "commit", fail_commit)
            failed = test_client.post(
                MATERIALS_URL,
                data={"type": "note", "caption": "笔记摘要"},
                files={"file": ("note.png", b"\x89PNG\r\n\x1a\n")},
            )
        assert failed.status_code == 500
        assert failed.json() == {"detail": "服务端处理失败", "code": "INTERNAL_ERROR"}
        assert list(upload_dir.iterdir()) == []
        assert test_client.get(MATERIALS_URL).json() == before


@pytest.mark.parametrize("url", ["https://", "https:///lesson.mp4", "https://bad host/lesson", "https://example.com:99999"])
def test_invalid_video_links(client, db_engine, url):
    import_sample(db_engine)
    response = client.post(MEDIA_LINKS_URL, json={"kind": "video", "title": "录播", "url": url})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert client.get(MEDIA_LINKS_URL).json() == []


@pytest.mark.parametrize("date_value", [0, "2026-02-29", "2026-12-18T00:00:00", "20261218"])
def test_invalid_session_date(client, db_engine, date_value):
    import_sample(db_engine)
    url = f"/api/courses/{COURSE_ID}/sessions"
    response = client.post(url, json={"title": "课次", "date": date_value})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert len(client.get(url).json()) == 1


def test_concurrent_course_code_conflict(client):
    def create_course(name):
        return client.post("/api/courses", json={"name": name, "course_code": "CS-SAME"})

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(create_course, ["课程一", "课程二"]))
    assert sorted(response.status_code for response in responses) == [201, 409]
    assert next(response for response in responses if response.status_code == 409).json()["code"] == "COURSE_CODE_EXISTS"
    assert len(client.get("/api/courses").json()) == 1


def make_single_page_text_pdf(text: str) -> bytes:
    from io import BytesIO
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref}),
    })
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(content)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_upload_pdf_parses_page_text(client, db_engine):
    import_sample(db_engine)
    content = make_single_page_text_pdf("Operating Systems Process Scheduling")
    response = client.post(
        MATERIALS_URL,
        data={"type": "slide"},
        files={"file": ("scheduling.pdf", content, "application/pdf")},
    )
    assert response.status_code == 201
    material = response.json()
    assert material["status"] == "completed"

    with Session(db_engine) as db:
        slides = db.exec(select(Slide).where(Slide.material_id == material["material_id"])).all()
        assert len(slides) == 1
        assert slides[0].text == "Operating Systems Process Scheduling"
        slide_id = slides[0].id

    items = client.get(TIMELINE_URL).json()["timeline_items"]
    item = next(row for row in items if row["slide_id"] == slide_id)
    assert item["slide_text"] == "Operating Systems Process Scheduling"


def test_text_note_upload_creates_missing_knowledge_point_clue(client, db_engine):
    from backend.models import KnowledgePoint, Note

    import_sample(db_engine)
    with Session(db_engine) as db:
        db.add(KnowledgePoint(id="kp-test-postorder", course_id=COURSE_ID, name="后序遍历"))
        db.commit()

    note_text = "先序遍历先访问根结点。"
    response = client.post(
        MATERIALS_URL,
        data={"type": "note"},
        files={"file": ("my-notes.txt", note_text.encode("utf-8"), "text/plain")},
    )
    assert response.status_code == 201
    material = response.json()
    assert material["status"] == "completed"

    with Session(db_engine) as db:
        notes = db.exec(select(Note).where(Note.material_id == material["material_id"])).all()
        assert [note.text for note in notes] == [note_text]

    clues = client.get(LIST_URL).json()
    gap = next(item for item in clues if item["id"].startswith("gap-"))
    assert "后序遍历" in gap["clue"]
    assert "没有找到相关内容" in gap["reason"]
    detail = client.get(f"/api/review-clues/{gap['id']}").json()
    assert detail["evidence"][0]["type"] == "transcript"
    assert "后序遍历" in detail["evidence"][0]["text"]


def test_delete_text_note_removes_file_and_material_but_keeps_gap_clue(client, db_engine, upload_dir):
    from backend.models import KnowledgePoint, Note

    import_sample(db_engine)
    with Session(db_engine) as db:
        db.add(KnowledgePoint(id="kp-test-delete", course_id=COURSE_ID, name="后序遍历"))
        db.commit()
    upload = client.post(
        MATERIALS_URL,
        data={"type": "note"},
        files={"file": ("to-delete.txt", "先序遍历先访问根结点。".encode("utf-8"), "text/plain")},
    )
    material_id = upload.json()["material_id"]
    clue = next(item for item in client.get(LIST_URL).json() if item["id"].startswith("gap-"))
    assert (upload_dir / f"{material_id}.txt").exists()

    response = client.delete(f"{MATERIALS_URL}/{material_id}")
    assert response.status_code == 204
    assert response.content == b""
    assert all(row["material_id"] != material_id for row in client.get(MATERIALS_URL).json())
    assert not (upload_dir / f"{material_id}.txt").exists()
    with Session(db_engine) as db:
        assert db.exec(select(Note).where(Note.material_id == material_id)).first() is None
    assert any(row["id"] == clue["id"] for row in client.get(LIST_URL).json())


def test_delete_ocr_note_removes_recognition_clue_and_file(db_engine, upload_dir, monkeypatch):
    image = b"\x89PNG\r\n\x1a\n" + b"test-image"
    monkeypatch.setattr(extractor, "recognize_image", lambda path, check: ("二叉树的遍历 初稿", 0.41))
    with TestClient(create_app(db_engine)) as test_client:
        import_sample(db_engine)
        upload = test_client.post(
            MATERIALS_URL,
            data={"type": "note"},
            files={"file": ("recognize-me.png", image, "image/png")},
        )
        material_id = upload.json()["material_id"]
        wait_for_recognition(test_client, f"/api/materials/{material_id}/ocr", "completed")
        recognition_ids = {
            item["id"] for item in test_client.get(LIST_URL).json()
            if item["id"].startswith("recognition-")
        }
        assert recognition_ids
        assert (upload_dir / f"{material_id}.png").exists()

        response = test_client.delete(f"{MATERIALS_URL}/{material_id}")
        assert response.status_code == 204
        assert not (upload_dir / f"{material_id}.png").exists()
        remaining_ids = {item["id"] for item in test_client.get(LIST_URL).json()}
        assert not (recognition_ids & remaining_ids)


def test_delete_pdf_removes_slide_and_timeline(client, db_engine, upload_dir):
    import_sample(db_engine)
    upload = client.post(
        MATERIALS_URL,
        data={"type": "slide"},
        files={"file": ("to-delete.pdf", make_single_page_text_pdf("Operating Systems"), "application/pdf")},
    )
    material_id = upload.json()["material_id"]
    with Session(db_engine) as db:
        slide = db.exec(select(Slide).where(Slide.material_id == material_id)).one()
    assert any(row["slide_id"] == slide.id for row in client.get(TIMELINE_URL).json()["timeline_items"])
    assert (upload_dir / f"{material_id}.pdf").exists()

    assert client.delete(f"{MATERIALS_URL}/{material_id}").status_code == 204
    assert not (upload_dir / f"{material_id}.pdf").exists()
    with Session(db_engine) as db:
        assert db.exec(select(Slide).where(Slide.material_id == material_id)).all() == []
    assert all(
        row["slide_id"] != slide.id for row in client.get(TIMELINE_URL).json()["timeline_items"]
    )


def test_delete_video_link_removes_transcript_material_and_clues(client, db_engine, monkeypatch):
    import_sample(db_engine)
    monkeypatch.setattr(
        extractor, "transcribe_video",
        lambda url, check, progress: [
            RecognitionSegment(start_time=12, end_time=16, text="二叉树的遍历", confidence=0.9),
        ],
    )
    link = client.post(MEDIA_LINKS_URL, json={
        "kind": "video", "url": "https://example.com/lecture.mp4", "title": "录播",
    }).json()
    status = f"/api/media-links/{link['id']}/transcript"
    assert client.post(f"/api/media-links/{link['id']}/transcribe").status_code == 202
    result = wait_for_recognition(client, status, "completed")
    transcript_material_id = result["segments"][0]["material_id"]
    recognition_ids = {
        item["id"] for item in client.get(LIST_URL).json()
        if item["id"].startswith("recognition-")
    }
    assert recognition_ids

    response = client.delete(f"/api/media-links/{link['id']}")
    assert response.status_code == 204
    assert client.get(MEDIA_LINKS_URL).json() == []
    assert client.get(status).json()["code"] == "MEDIA_LINK_NOT_FOUND"
    assert client.get(f"/files/{transcript_material_id}").status_code == 404
    assert all(
        item.get("media_link_id") != link["id"]
        for item in client.get(TIMELINE_URL).json()["timeline_items"]
    )
    assert not (
        recognition_ids & {item["id"] for item in client.get(LIST_URL).json()}
    )


def test_reanalyze_rebuilds_generated_clues_and_reparses_stored_files(client, db_engine):
    from backend.models import KnowledgePoint

    import_sample(db_engine)
    with Session(db_engine) as db:
        db.add(KnowledgePoint(id="kp-test-reanalyze", course_id=COURSE_ID, name="后序遍历"))
        db.commit()
    note = client.post(
        MATERIALS_URL,
        data={"type": "note"},
        files={"file": ("notes.txt", "先序遍历先访问根结点。".encode("utf-8"), "text/plain")},
    )
    assert note.status_code == 201
    pdf = client.post(
        MATERIALS_URL,
        data={"type": "slide"},
        files={"file": ("lesson.pdf", make_single_page_text_pdf("Operating Systems"), "application/pdf")},
    )
    assert pdf.status_code == 201
    with Session(db_engine) as db:
        slide = db.exec(select(Slide).where(Slide.material_id == pdf.json()["material_id"])).one()
        slide_id = slide.id
        slide.text = "stale"
        db.commit()
    gap = next(item for item in client.get(LIST_URL).json() if item["id"].startswith("gap-"))

    response = client.post(f"/api/sessions/{SESSION_ID}/reanalyze")
    assert response.status_code == 200
    result = response.json()
    assert result["reparsed_materials"] == 2
    assert result["slides"] == 1
    assert result["notes"] >= 1
    assert result["clues_removed"] == 1
    assert result["clues_created"] == 1
    with Session(db_engine) as db:
        assert db.get(Slide, slide_id).text == "Operating Systems"
    clue_ids = {item["id"] for item in client.get(LIST_URL).json()}
    assert gap["id"] in clue_ids
    assert {"clue-ds-traversal", "clue-ds-recursion"} <= clue_ids


def test_knowledge_graph_returns_connected_nodes_and_slide_source(client, db_engine):
    import_sample(db_engine)
    response = client.get(f"/api/sessions/{SESSION_ID}/knowledge-graph")
    assert response.status_code == 200
    graph = response.json()
    assert graph["slide_count"] >= 1
    assert graph["source_name"] == "binary-tree.pdf"
    labels = {node["label"] for node in graph["nodes"]}
    assert {"数据结构", "二叉树的遍历"} <= labels
    node_ids = {node["id"] for node in graph["nodes"]}
    assert graph["edges"]
    assert all(edge["source"] in node_ids and edge["target"] in node_ids for edge in graph["edges"])
