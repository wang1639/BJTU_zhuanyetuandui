import logging
from asyncio import to_thread
from collections.abc import AsyncIterator, Iterator, Mapping
from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlmodel import Session
from starlette.exceptions import HTTPException

from .api import courses, files, knowledge_points, media_links, recognition, review_clues, sessions
from .api.openapi import json_example
from .database import engine, get_session, init_db
from .models.schemas import ErrorResponse
from .services.recognition import worker_loop

logger = logging.getLogger(__name__)


def error_response(
    status_code: int,
    detail: str,
    code: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(detail=detail, code=code)
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers=headers)


async def handle_http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict):
        detail, code = exc.detail.get("detail"), exc.detail.get("code")
        if isinstance(detail, str) and detail.strip() and isinstance(code, str) and code.strip():
            return error_response(exc.status_code, detail, code, exc.headers)
    if exc.status_code == 400:
        return error_response(422, "请求数据格式无效", "VALIDATION_ERROR", exc.headers)
    if exc.status_code == 404:
        return error_response(404, "请求路径不存在", "NOT_FOUND", exc.headers)
    if exc.status_code == 405:
        return error_response(405, "该路径不支持此请求方法", "METHOD_NOT_ALLOWED", exc.headers)
    return error_response(exc.status_code, str(exc.detail), "HTTP_ERROR", exc.headers)


async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    location = ".".join(str(part) for part in exc.errors()[0]["loc"])
    return error_response(422, f"请求数据校验失败（{location}）", "VALIDATION_ERROR")


async def handle_internal_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("请求处理失败 method=%s error=%s", request.method, type(exc).__name__)
    return error_response(500, "服务端处理失败", "INTERNAL_ERROR")


def create_app(db_engine: Engine = engine) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        init_db(db_engine)
        stop = Event()
        worker = Thread(target=worker_loop, args=(db_engine, stop), name="recognition", daemon=True)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            await to_thread(worker.join, 10)
            db_engine.dispose()

    app = FastAPI(
        title="计算机基础课程复习系统",
        docs_url="/docs",
        lifespan=lifespan,
        responses={
            422: {
                "model": ErrorResponse,
                **json_example({"detail": "请求数据校验失败（query.status）", "code": "VALIDATION_ERROR"}),
            },
            500: {
                "model": ErrorResponse,
                **json_example({"detail": "服务端处理失败", "code": "INTERNAL_ERROR"}),
            },
        },
    )
    if db_engine is not engine:
        def get_app_session() -> Iterator[Session]:
            with Session(db_engine) as session:
                yield session

        app.dependency_overrides[get_session] = get_app_session

    app.add_exception_handler(HTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_internal_error)
    for module in (courses, sessions, review_clues, knowledge_points, media_links, recognition):
        app.include_router(module.router, prefix="/api")
    app.include_router(files.router)
    return app


app = create_app()
