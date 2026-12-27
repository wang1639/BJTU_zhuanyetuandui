from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlmodel import Session
from starlette.types import Message, Receive, Scope, Send

from ..database import get_session
from ..models import Material
from ..models.schemas import ErrorResponse, ResourceId
from ..services.materials import material_file_url, material_path

router = APIRouter(tags=["文件"])
DatabaseSession = Annotated[Session, Depends(get_session)]


class MaterialFileResponse(FileResponse):
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_file(message: Message) -> None:
            if message["type"] == "http.response.start":
                if message["status"] == 400:
                    raise HTTPException(400, detail={"detail": "字节范围格式无效", "code": "INVALID_RANGE"})
                if message["status"] == 416:
                    headers = {key.decode("latin-1"): value.decode("latin-1") for key, value in message["headers"]}
                    raise HTTPException(
                        416,
                        detail={"detail": "请求的字节范围超出文件", "code": "RANGE_NOT_SATISFIABLE"},
                        headers={"Content-Range": headers["content-range"]},
                    )
            await send(message)

        await super().__call__(scope, receive, send_file)


@router.get(
    "/files/{material_id}",
    response_class=MaterialFileResponse,
    responses={
        200: {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}},
        206: {"description": "返回请求的字节范围"},
        **{code: {"model": ErrorResponse} for code in (400, 404, 416)},
    },
)
def get_material_file(material_id: ResourceId, db: DatabaseSession) -> FileResponse:
    material = db.get(Material, material_id)
    if material is None or material_file_url(material) is None:
        raise HTTPException(404, detail={"detail": "材料文件不存在", "code": "FILE_NOT_FOUND"})
    return MaterialFileResponse(material_path(material))
