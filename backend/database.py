from collections.abc import Iterator
from pathlib import Path
from sqlite3 import Connection

from sqlalchemy import Engine, URL, event, inspect, text
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from . import models  # 导入所有 ORM 表并注册到 SQLModel.metadata。

DATABASE_PATH = Path(__file__).resolve().parents[1] / "data" / "review.sqlite3"


def create_db_engine(database_path: Path | None = DATABASE_PATH) -> Engine:
    """创建文件数据库引擎。测试可传入 None 使用共享的内存数据库。"""
    database = str(database_path.resolve()) if database_path is not None else ":memory:"
    url = URL.create("sqlite+pysqlite", database=database)
    connect_args = {"check_same_thread": False}

    if database_path is None:
        db_engine = create_engine(url, connect_args=connect_args, poolclass=StaticPool)
    else:
        db_engine = create_engine(url, connect_args=connect_args)

    @event.listens_for(db_engine, "connect")
    def enable_foreign_keys(connection: Connection, _connection_record: object) -> None:
        cursor = connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
        finally:
            cursor.close()

    return db_engine


engine = create_db_engine()


def init_db(db_engine: Engine = engine) -> None:
    """创建 SQLite 文件目录及缺失的表。"""
    database = db_engine.url.database
    if database not in (None, ":memory:"):
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    SQLModel.metadata.create_all(db_engine)
    inspector = inspect(db_engine)
    if "slide" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("slide")}
        if "text" not in columns:
            with db_engine.begin() as connection:
                connection.execute(text("ALTER TABLE slide ADD COLUMN text TEXT"))


def get_session() -> Iterator[Session]:
    """为当前请求提供会话，写操作由调用方提交事务。"""
    with Session(engine) as session:
        yield session
